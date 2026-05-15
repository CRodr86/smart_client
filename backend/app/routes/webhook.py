"""
Webhook route: receives Smartfastpay status-change notifications.

When Smartfastpay calls this endpoint, it sends a JSON payload containing
the transaction ID and the new status. We update the local transaction and,
if the new status is 'paid', credit the user's wallet (pay-in).
For pay-outs that fail, we reverse the balance deduction.
"""

import logging
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models.transaction import (
    Transaction,
    DIRECTION_PAYIN,
    STATUS_PAID,
    STATUS_CANCELLED,
    STATUS_FAILED,
    STATUS_EXPIRED,
)
from app.models.wallet import Wallet

logger = logging.getLogger(__name__)

webhook_bp = Blueprint("webhook", __name__, url_prefix="/api/webhook")

# Statuses that indicate the payout money should be returned to the wallet
PAYOUT_REVERSAL_STATUSES = {STATUS_CANCELLED, STATUS_FAILED, STATUS_EXPIRED}


@webhook_bp.post("/notification")
def notification():
    """
    Handle Smartfastpay status-change notifications.

    Expected payload (may vary slightly by event type):
    {
        "transaction_id": "...",
        "status": "paid" | "cancelled" | "failed" | "expired" | ...
    }
    """
    data = request.get_json(silent=True) or {}

    logger.info("Webhook received: %s", data)

    # Smartfastpay wraps the event in data[] array:
    # { "callback": true, "data": [{ "transaction_id": "...", "status": "paid", ... }] }
    # It may also send a flat payload with top-level transaction_id/status.
    inner = data
    raw_data = data.get("data")
    if isinstance(raw_data, list) and raw_data:
        inner = raw_data[0]
    elif isinstance(raw_data, dict):
        inner = raw_data

    external_id = (
        inner.get("transaction_id")
        or inner.get("id")
    )
    raw_status = (inner.get("status") or inner.get("payment_status") or "").lower()
    _NORM = {
        "success": "paid", "authorized": "paid",
        "denied": "failed", "canceled": "cancelled",
    }
    new_status = _NORM.get(raw_status, raw_status)
    payment_method = (inner.get("payment_method") or "").lower() or None

    if not external_id or not new_status:
        logger.warning("Webhook: missing transaction_id or status. Payload: %s", data)
        return jsonify({"error": "Invalid payload"}), 400

    tx = Transaction.query.filter_by(external_id=external_id).first()
    if not tx:
        logger.warning("Webhook: transaction not found for external_id=%s", external_id)
        # Return 200 to avoid Smartfastpay retrying for unknown transactions
        return jsonify({"message": "Transaction not found, ignored"}), 200

    old_status = tx.status
    tx.status = new_status
    if payment_method and not tx.payment_method:
        tx.payment_method = payment_method

    # Credit wallet on successful pay-in
    if tx.direction == DIRECTION_PAYIN and new_status == STATUS_PAID:
        wallet = Wallet.query.filter_by(
            user_id=tx.user_id, currency=tx.currency
        ).first()
        if wallet:
            wallet.balance += tx.amount
            logger.info(
                "Wallet credited: user=%s currency=%s amount=%s",
                tx.user_id, tx.currency, tx.amount,
            )

    # Reverse payout deduction if the payout failed / was cancelled
    if tx.direction != DIRECTION_PAYIN and new_status in PAYOUT_REVERSAL_STATUSES:
        wallet = Wallet.query.filter_by(
            user_id=tx.user_id, currency=tx.currency
        ).first()
        if wallet:
            wallet.balance += tx.amount
            logger.info(
                "Payout reversed: user=%s currency=%s amount=%s status=%s",
                tx.user_id, tx.currency, tx.amount, new_status,
            )

    db.session.commit()
    logger.info(
        "Transaction %s status updated: %s -> %s",
        tx.id, old_status, new_status,
    )

    return jsonify({"message": "OK"}), 200
