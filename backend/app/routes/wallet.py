"""
Wallet routes: retrieve balances and transaction history.
"""

import logging
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import Transaction, DIRECTION_PAYIN, STATUS_PAID
from app.services.smartfastpay import get_transaction_status

logger = logging.getLogger(__name__)

wallet_bp = Blueprint("wallet", __name__, url_prefix="/api/wallet")


COUNTRY_CURRENCY = {"BRA": "BRL", "ARG": "ARS", "COL": "COP"}


@wallet_bp.get("/balances")
@jwt_required()
def get_balances():
    """Return the wallet balance for the authenticated user's country currency only."""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    allowed_currency = COUNTRY_CURRENCY.get(user.country) if user else None
    wallets = Wallet.query.filter_by(user_id=user_id).all()
    # Only expose the wallet matching the user's registered country
    if allowed_currency:
        wallets = [w for w in wallets if w.currency == allowed_currency]
    return jsonify({"balances": [w.to_dict() for w in wallets]}), 200


@wallet_bp.get("/transactions")
@jwt_required()
def get_transactions():
    """Return the transaction history for the authenticated user."""
    user_id = get_jwt_identity()
    transactions = (
        Transaction.query
        .filter_by(user_id=user_id)
        .order_by(Transaction.created_at.desc())
        .all()
    )
    return jsonify({"transactions": [t.to_dict() for t in transactions]}), 200


@wallet_bp.get("/me")
@jwt_required()
def get_profile():
    """Return the authenticated user's profile."""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": user.to_dict()}), 200


@wallet_bp.post("/transactions/<string:tx_id>/sync")
@jwt_required()
def sync_transaction(tx_id: str):
    """
    Manually sync a transaction's status from Smartfastpay.

    Useful when the webhook callback was not received (e.g. before a public
    URL was configured). The SFP GET /v2/transaction/{id} endpoint is called
    and the local status + wallet balance are updated accordingly.
    """
    user_id = get_jwt_identity()
    tx = Transaction.query.filter_by(id=tx_id, user_id=user_id).first()
    if not tx:
        return jsonify({"error": "Transaction not found"}), 404

    if not tx.external_id:
        return jsonify({"error": "Transaction has no external ID, cannot sync"}), 400

    try:
        sfp_data = get_transaction_status(tx.external_id)
    except Exception as exc:
        logger.warning("SFP sync failed for tx=%s: %s", tx_id, exc)
        sfp_data = None

    if sfp_data is None:
        # SFP GET endpoint not available; return current local status
        return jsonify({"transaction": tx.to_dict(), "synced": False}), 200

    # SFP response may have status at top level or inside data
    inner = sfp_data.get("data", sfp_data)
    if isinstance(inner, list):
        inner = inner[0] if inner else {}
    new_status = (inner.get("status") or "").lower()

    if new_status and new_status != tx.status:
        old_status = tx.status
        tx.status = new_status

        # Credit wallet when pay-in becomes paid
        if tx.direction == DIRECTION_PAYIN and new_status == STATUS_PAID:
            wallet = Wallet.query.filter_by(
                user_id=tx.user_id, currency=tx.currency
            ).first()
            if wallet:
                wallet.balance += tx.amount
                logger.info(
                    "Wallet credited via manual sync: user=%s currency=%s amount=%s",
                    tx.user_id, tx.currency, tx.amount,
                )

        db.session.commit()
        logger.info("Transaction %s synced: %s -> %s", tx_id, old_status, new_status)

    return jsonify({"transaction": tx.to_dict(), "synced": True}), 200
