"""
Wallet routes: retrieve balances and transaction history.
"""

import json
import queue
import logging
from flask import Blueprint, jsonify, request, Response, stream_with_context
from flask_jwt_extended import jwt_required, get_jwt_identity, decode_token
from app.extensions import db
from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import (
    Transaction,
    DIRECTION_PAYIN,
    STATUS_CANCELLED,
    STATUS_FAILED,
    STATUS_EXPIRED,
    STATUS_DENIED,
    STATUS_CHARGEBACK,
    STATUS_REFUNDED,
)
from app.services.smartfastpay import fetch_all_transactions
from app.utils.sse import subscribe, unsubscribe

logger = logging.getLogger(__name__)

wallet_bp = Blueprint("wallet", __name__, url_prefix="/api/wallet")

COUNTRY_CURRENCY = {"BRA": "BRL", "ARG": "ARS", "COL": "COP"}

# Same sets used in the webhook handler
PAYIN_CREDIT_STATUSES = {"paid", "success", "authorized"}
PAYOUT_REVERSAL_STATUSES = {STATUS_CANCELLED, "canceled", STATUS_FAILED, STATUS_EXPIRED, STATUS_DENIED, STATUS_CHARGEBACK, STATUS_REFUNDED}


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


@wallet_bp.get("/events")
def sse_events():
    """
    Server-Sent Events stream for real-time wallet updates.

    EventSource cannot send custom headers, so the JWT is passed as the
    ``token`` query parameter instead of the Authorization header.
    """
    token = request.args.get("token", "")
    try:
        decoded = decode_token(token)
        user_id = decoded["sub"]
    except Exception:
        return jsonify({"error": "Unauthorized"}), 401

    def generate():
        q = subscribe(user_id)
        try:
            yield "data: connected\n\n"
            while True:
                try:
                    payload = q.get(timeout=25)
                    yield f"data: {payload}\n\n"
                except queue.Empty:
                    yield ": heartbeat\n\n"  # keep the connection alive
        finally:
            unsubscribe(user_id, q)

    return Response(
        stream_with_context(generate()),
        content_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # disable nginx proxy buffering
        },
    )


@wallet_bp.post("/sync")
@jwt_required()
def sync_transactions():
    """
    Sync pending transaction statuses against the Smartfastpay API.

    Fetches all transactions from SFP, matches them against local records by
    ``external_id``, and applies the same credit/debit rules used by the
    webhook handler so the wallet balance stays consistent.

    Returns the full, up-to-date transaction list and balances.
    """
    user_id = get_jwt_identity()

    try:
        sfp_list = fetch_all_transactions()
    except Exception as exc:
        logger.error("sync_transactions: SFP fetch failed: %s", exc)
        return jsonify({"error": "Could not reach payment provider"}), 502

    # Build external_id → SFP record map.
    # SFP's `id` field corresponds to our local `external_id`.
    # SFP's `transaction_id` field corresponds to our local `id` — do not confuse them.
    sfp_map = {
        item["id"]: item
        for item in sfp_list
        if item.get("id")
    }

    # Only consider local transactions that have been submitted to SFP
    local_txs = (
        Transaction.query
        .filter_by(user_id=user_id)
        .filter(Transaction.external_id.isnot(None))
        .all()
    )

    synced = 0
    for tx in local_txs:
        sfp = sfp_map.get(tx.external_id)
        if not sfp:
            continue

        # SFP uses payment_status for pay-ins and payout_status for pay-outs.
        # Do NOT fall back to the generic `status` field — it reflects the
        # transaction lifecycle, not the payment outcome, and can differ.
        if tx.direction == DIRECTION_PAYIN:
            new_status = (sfp.get("payment_status") or "").lower()
        else:
            new_status = (sfp.get("payout_status") or "").lower()

        if not new_status or new_status == tx.status:
            continue

        old_status = tx.status
        tx.status = new_status

        # Update payment method if not yet recorded
        method = (sfp.get("payment_method") or sfp.get("method") or "").lower() or None
        if method and not tx.payment_method:
            tx.payment_method = method

        # Credit wallet on first successful pay-in
        if (
            tx.direction == DIRECTION_PAYIN
            and new_status in PAYIN_CREDIT_STATUSES
            and old_status not in PAYIN_CREDIT_STATUSES
        ):
            wallet = Wallet.query.filter_by(user_id=tx.user_id, currency=tx.currency).first()
            if wallet:
                wallet.balance += tx.amount
                logger.info("sync: wallet credited user=%s amount=%s", tx.user_id, tx.amount)

        # Chargeback / refund: debit wallet if a previously credited pay-in is reversed.
        # Chargeback = bank-initiated dispute; refunded = merchant/SFP-initiated refund.
        # Both have identical wallet impact.
        if (
            tx.direction == DIRECTION_PAYIN
            and new_status in {STATUS_CHARGEBACK, STATUS_REFUNDED}
            and old_status in PAYIN_CREDIT_STATUSES
        ):
            wallet = Wallet.query.filter_by(user_id=tx.user_id, currency=tx.currency).first()
            if wallet:
                wallet.balance -= tx.amount
                logger.info("sync: chargeback debit user=%s amount=%s", tx.user_id, tx.amount)

        # Reverse payout on first transition to a reversal status
        if (
            tx.direction != DIRECTION_PAYIN
            and new_status in PAYOUT_REVERSAL_STATUSES
            and old_status not in PAYOUT_REVERSAL_STATUSES
        ):
            wallet = Wallet.query.filter_by(user_id=tx.user_id, currency=tx.currency).first()
            if wallet:
                wallet.balance += tx.amount
                logger.info("sync: payout reversed user=%s amount=%s", tx.user_id, tx.amount)

        synced += 1
        logger.info("sync: tx %s status %s → %s", tx.external_id, old_status, new_status)

    db.session.commit()

    # Return the full, refreshed snapshot
    all_txs = (
        Transaction.query
        .filter_by(user_id=user_id)
        .order_by(Transaction.created_at.desc())
        .all()
    )
    user = User.query.get(user_id)
    allowed_currency = COUNTRY_CURRENCY.get(user.country) if user else None
    wallets = Wallet.query.filter_by(user_id=user_id).all()
    if allowed_currency:
        wallets = [w for w in wallets if w.currency == allowed_currency]

    return jsonify({
        "synced": synced,
        "transactions": [t.to_dict() for t in all_txs],
        "balances": [w.to_dict() for w in wallets],
    }), 200
