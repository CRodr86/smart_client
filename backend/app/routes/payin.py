"""
Pay-in routes: create a checkout session via Smartfastpay.
"""

import uuid
import re
import logging
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.transaction import Transaction, DIRECTION_PAYIN, STATUS_PENDING
from app.services.smartfastpay import (
    create_checkout,
    create_payin as sfp_create_payin,
    create_credit_card_payin as sfp_create_credit_card_payin,
)

payin_bp = Blueprint("payin", __name__, url_prefix="/api/payin")

logger = logging.getLogger(__name__)

# Map country codes to currencies
COUNTRY_CURRENCY = {"BRA": "BRL", "ARG": "ARS", "COL": "COP"}


@payin_bp.post("/checkout")
@jwt_required()
def checkout():
    """
    Initiate a pay-in checkout session for the authenticated user.

    Expects JSON body: { "currency": "BRL", "amount": 100.00 }
    Returns the Smartfastpay checkout URL.
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    currency = data.get("currency", "").upper()
    amount = data.get("amount")

    if currency not in ("BRL", "ARS", "COP"):
        return jsonify({"error": "currency must be BRL, ARS or COP"}), 400

    # Users can only operate in the currency of their registered country
    allowed_currency = COUNTRY_CURRENCY.get(user.country)
    if currency != allowed_currency:
        return jsonify({
            "error": f"Your account is registered in {user.country} and can only operate in {allowed_currency}."
        }), 403

    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "amount must be a positive number"}), 400

    # Determine country from user's registered country
    country = user.country

    # Create local transaction record first
    transaction_id = str(uuid.uuid4())
    local_tx = Transaction(
        id=transaction_id,
        user_id=user_id,
        direction=DIRECTION_PAYIN,
        currency=currency,
        amount=amount,
        status=STATUS_PENDING,
    )
    db.session.add(local_tx)
    db.session.flush()  # get ID without committing

    public_url = current_app.config["PUBLIC_BASE_URL"]
    frontend_url = current_app.config["FRONTEND_URL"]

    # Strip formatting chars (dots, hyphens, spaces) from document and postal code
    # so the API receives only digits / alphanumeric values.
    digits_only = lambda s: re.sub(r"[.\-\s/]", "", s or "")

    customer_payload = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "document": {
            "type": user.document_type,
            "number": digits_only(user.document_number),
        },
        "phone": user.phone,
        "address": {
            "address_1": user.address_1,
            "address_2": user.address_2 or "",
            "number": user.number,
            "neighborhood": user.neighborhood,
            "city": user.city,
            "state": user.state,
            "postal_code": digits_only(user.postal_code),
            "country_code": user.country_code,
        },
    }

    try:
        sfp_response = create_checkout(
            customer=customer_payload,
            transaction_id=transaction_id,
            currency=currency,
            amount=amount,
            country=country,
            notification_url=f"{public_url}/api/webhook/notification",
            redirect_url=f"{frontend_url}/wallet?tx={transaction_id}",
        )
    except Exception as exc:
        db.session.rollback()
        # Log the full response body when available (HTTPError from requests)
        detail = str(exc)
        if hasattr(exc, "response") and exc.response is not None:
            detail = exc.response.text
        logger.error("Smartfastpay checkout error: %s | body: %s", exc, detail)
        return jsonify({"error": "Payment provider error", "detail": detail}), 502

    sfp_data = sfp_response.get("data", {})
    local_tx.external_id = sfp_data.get("transaction_id")
    local_tx.checkout_url = sfp_data.get("url")
    local_tx.sfp_response = sfp_response

    db.session.commit()

    return jsonify({
        "transaction_id": transaction_id,
        "checkout_url": local_tx.checkout_url,
    }), 201


# ---------------------------------------------------------------------------
# Methods available per country for direct payin
# ---------------------------------------------------------------------------
COUNTRY_METHODS = {
    "BRA": ["pix", "bank_transfer", "boleto", "picpay", "credit_card"],
    "ARG": ["bank_transfer", "wallet"],
    "COL": ["pse", "nequi", "nequi_v2", "bancolombia", "transfiya", "breb", "efecty"],
}


@payin_bp.post("/")
@jwt_required()
def direct_payin():
    """
    Initiate a direct pay-in for the authenticated user.

    Expects JSON body:
      { "currency": "BRL", "amount": 100.00,
        "payment_method": "pix",
        "extra": {"bank_code": "1007"}  # PSE only
      }
    Returns { "transaction_id", "payment", "expires_in" }.
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    currency = data.get("currency", "").upper()
    amount = data.get("amount")
    payment_method = data.get("payment_method", "").lower()
    extra = data.get("extra")  # optional dict, e.g. {"bank_code": "1007"} for PSE

    # Currency validation
    allowed_currency = COUNTRY_CURRENCY.get(user.country)
    if currency != allowed_currency:
        return jsonify({
            "error": f"Your account is registered in {user.country} and can only operate in {allowed_currency}."
        }), 403

    # Amount validation
    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "amount must be a positive number"}), 400

    # Payment method validation
    allowed_methods = COUNTRY_METHODS.get(user.country, [])
    if payment_method not in allowed_methods:
        return jsonify({
            "error": f"Payment method '{payment_method}' is not available for {user.country}."
        }), 400

    # Create local transaction record
    transaction_id = str(uuid.uuid4())
    local_tx = Transaction(
        id=transaction_id,
        user_id=user_id,
        direction=DIRECTION_PAYIN,
        currency=currency,
        amount=amount,
        status=STATUS_PENDING,
        payment_method=payment_method,
    )
    db.session.add(local_tx)
    db.session.flush()

    public_url = current_app.config["PUBLIC_BASE_URL"]
    frontend_url = current_app.config["FRONTEND_URL"]
    digits_only = lambda s: re.sub(r"[.\-\s/]", "", s or "")
    notification_url = f"{public_url}/api/webhook/notification"

    customer_payload = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "document": {
            "type": user.document_type,
            "number": digits_only(user.document_number),
        },
        "phone": user.phone,
    }

    # BRA methods require full address; PSE (COL) needs address as string
    if user.country == "BRA":
        customer_payload["address"] = {
            "address_1": user.address_1,
            "address_2": user.address_2 or "",
            "number": user.number,
            "neighborhood": user.neighborhood,
            "city": user.city,
            "state": user.state,
            "postal_code": digits_only(user.postal_code),
            "country_code": user.country_code,
        }
    elif payment_method == "pse":
        customer_payload["address"] = user.address_1 or ""

    try:
        if payment_method == "credit_card":
            sfp_response = sfp_create_credit_card_payin(
                customer_id=user.id,
                name=user.name,
                email=user.email,
                document=digits_only(user.document_number),
                amount=amount,
                currency=currency,
                transaction_id=transaction_id,
                notification_url=notification_url,
                redirect_url=f"{frontend_url}/wallet",
            )
        else:
            sfp_response = sfp_create_payin(
                customer=customer_payload,
                transaction_id=transaction_id,
                currency=currency,
                amount=amount,
                country=user.country,
                payment_method=payment_method,
                notification_url=notification_url,
                extra=extra,
            )
    except Exception as exc:
        db.session.rollback()
        detail = str(exc)
        if hasattr(exc, "response") and exc.response is not None:
            detail = exc.response.text
        logger.error("Smartfastpay direct payin error: %s | body: %s", exc, detail)
        return jsonify({"error": "Payment provider error", "detail": detail}), 502

    sfp_data = sfp_response.get("data", {})
    local_tx.external_id = sfp_data.get("id")
    local_tx.sfp_response = sfp_response

    # Normalize credit card response: lift credit_card.url into a payment dict
    payment = sfp_data.get("payment") or {}
    if payment_method == "credit_card" and not payment:
        cc = sfp_data.get("credit_card", {})
        payment = {"method": "credit_card", "url": cc.get("url")}

    db.session.commit()

    return jsonify({
        "transaction_id": transaction_id,
        "payment": payment,
        "expires_in": sfp_data.get("expires_in"),
    }), 201

