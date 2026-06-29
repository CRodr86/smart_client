"""
Pay-out routes: request a withdrawal via Smartfastpay.

Supported methods per country:
  BRA: pix, bank_transfer
  COL: transfiya, breb, bank_transfer
  ARG: bank_transfer
"""

import uuid
import re
import logging
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import Transaction, DIRECTION_PAYOUT, STATUS_PENDING
from app.services.smartfastpay import create_payout

payout_bp = Blueprint("payout", __name__, url_prefix="/api/payout")

logger = logging.getLogger(__name__)

CURRENCY_COUNTRY = {"BRL": "BRA", "ARS": "ARG", "COP": "COL"}

VALID_METHODS = {
    "BRA": ["pix", "bank_transfer"],
    "ARG": ["bank_transfer"],
    "COL": ["transfiya", "breb", "bank_transfer"],
}


def _build_payout_payload(
    user: User,
    transaction_id: str,
    currency: str,
    amount: float,
    payment_method: str,
    method_data: dict,
    notification_url: str,
) -> dict:
    """
    Build the complete Smartfastpay payout request payload.
    method_data contains the payment-method-specific fields (e.g. bank_transfer, transfer).
    """
    country = CURRENCY_COUNTRY[currency]

    digits_only = lambda s: re.sub(r"[.\-\s/]", "", s or "")

    customer = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "document": {
            "type": user.document_type,
            "number": digits_only(user.document_number),
        },
    }

    # Colombia methods require customer phone
    if country == "COL":
        customer["phone"] = user.phone

    payload: dict = {
        "customer": customer,
        "country": country,
        "payment_method": payment_method,
        "notification_url": notification_url,
        "transaction": {
            "id": transaction_id,
            "currency": currency,
            "amount": float(amount),
        },
    }

    # Merge method-specific data (bank_transfer object, transfer object, etc.)
    payload.update(method_data)
    return payload


@payout_bp.post("/")
@jwt_required()
def request_payout():
    """
    Request a payout (withdrawal) for the authenticated user.

    Expected JSON body:
    {
        "currency": "BRL",
        "amount": 50.00,
        "payment_method": "pix",
        "method_data": {
            "transfer": { "value": "11912345678" }      // for PIX / transfiya / breb
            // OR
            "bank_transfer": { ... }                     // for bank_transfer
        }
    }
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    currency = data.get("currency", "").upper()
    payment_method = data.get("payment_method", "").lower()
    method_data = data.get("method_data", {})

    try:
        from decimal import Decimal, InvalidOperation
        amount = Decimal(str(data.get("amount")))
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError, InvalidOperation):
        return jsonify({"error": "amount must be a positive number"}), 400

    if currency not in CURRENCY_COUNTRY:
        return jsonify({"error": "currency must be BRL, ARS or COP"}), 400

    # Users can only operate in the currency of their registered country
    allowed_currency = {"BRA": "BRL", "ARG": "ARS", "COL": "COP"}.get(user.country)
    if currency != allowed_currency:
        return jsonify({
            "error": f"Your account is registered in {user.country} and can only operate in {allowed_currency}."
        }), 403

    country = CURRENCY_COUNTRY[currency]
    if payment_method not in VALID_METHODS[country]:
        return jsonify({
            "error": f"payment_method '{payment_method}' is not valid for {country}. "
                     f"Valid: {VALID_METHODS[country]}"
        }), 400

    # Check wallet balance
    wallet = Wallet.query.filter_by(user_id=user_id, currency=currency).first()
    if not wallet or wallet.balance < amount:
        return jsonify({"error": "Insufficient balance"}), 422

    transaction_id = str(uuid.uuid4())
    local_tx = Transaction(
        id=transaction_id,
        user_id=user_id,
        direction=DIRECTION_PAYOUT,
        payment_method=payment_method,
        currency=currency,
        amount=amount,
        status=STATUS_PENDING,
    )
    db.session.add(local_tx)

    # Deduct from wallet immediately (will reverse on failure)
    wallet.balance -= amount
    db.session.flush()

    public_url = current_app.config["PUBLIC_BASE_URL"]

    try:
        sfp_response = create_payout(
            payload=_build_payout_payload(
                user=user,
                transaction_id=transaction_id,
                currency=currency,
                amount=amount,
                payment_method=payment_method,
                method_data=method_data,
                notification_url=f"{public_url}/api/webhook/notification",
            )
        )
    except Exception as exc:
        db.session.rollback()
        logger.error("Smartfastpay payout error: %s", exc)
        return jsonify({"error": "Payment provider error", "detail": str(exc)}), 502

    sfp_data = sfp_response.get("data", {})
    local_tx.external_id = sfp_data.get("id")
    local_tx.sfp_response = sfp_response

    db.session.commit()

    return jsonify({
        "transaction_id": transaction_id,
        "status": local_tx.status,
        "message": "Payout request submitted successfully",
    }), 201
