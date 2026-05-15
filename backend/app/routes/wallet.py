"""
Wallet routes: retrieve balances and transaction history.
"""

import logging
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import (
    Transaction, DIRECTION_PAYIN, STATUS_PAID, STATUS_PENDING,
    STATUS_FAILED, STATUS_CANCELLED,
)
from app.services.smartfastpay import get_transaction_status

logger = logging.getLogger(__name__)

wallet_bp = Blueprint("wallet", __name__, url_prefix="/api/wallet")

COUNTRY_CURRENCY = {"BRA": "BRL", "ARG": "ARS", "COL": "COP"}

# Statuses that should trigger a wallet credit reversal (for payouts)
PAYOUT_REVERSAL_STATUSES = {"cancelled", "failed", "expired"}

# Normalise raw SFP status strings to our canonical set
# Note: 'open' is kept as-is — it means the checkout is awaiting payment
_SFP_STATUS_NORM = {
    "success":    STATUS_PAID,
    "authorized": STATUS_PAID,
    "denied":     STATUS_FAILED,
    "canceled":   STATUS_CANCELLED,   # SFP uses both spellings
}


def _apply_sfp_status(tx: Transaction, sfp_data: dict) -> bool:
    """
    Parse the SFP GET /v2/transaction/{id} response and update the local
    transaction + wallet balance if the status changed.

    Returns True if the status was updated, False otherwise.
    """
    inner = sfp_data.get("data", sfp_data)
    if isinstance(inner, list):
        inner = inner[0] if inner else {}

    # SFP returns both a top-level 'status' and a 'payment_status' / 'payout_status'.
    # We prefer the more specific sub-status when available.
    raw_status = (
        inner.get("payment_status")
        or inner.get("payout_status")
        or inner.get("status")
        or ""
    ).lower()

    # Normalise SFP-specific labels to our canonical statuses
    new_status = _SFP_STATUS_NORM.get(raw_status, raw_status)

    # Persist payment_method for pay-ins (not sent at creation time)
    if not tx.payment_method:
        pm = inner.get("payment_method")
        if pm:
            tx.payment_method = pm.lower()

    if not new_status or new_status == tx.status:
        return False

    old_status = tx.status
    tx.status = new_status

    # Credit wallet when a pay-in transitions to paid
    if tx.direction == DIRECTION_PAYIN and new_status == STATUS_PAID:
        wallet = Wallet.query.filter_by(
            user_id=tx.user_id, currency=tx.currency
        ).first()
        if wallet:
            wallet.balance += tx.amount
            logger.info(
                "Wallet credited via sync: user=%s currency=%s amount=%s",
                tx.user_id, tx.currency, tx.amount,
            )

    # Reverse wallet deduction if a payout failed / was cancelled
    if tx.direction != DIRECTION_PAYIN and new_status in PAYOUT_REVERSAL_STATUSES:
        wallet = Wallet.query.filter_by(
            user_id=tx.user_id, currency=tx.currency
        ).first()
        if wallet:
            wallet.balance += tx.amount
            logger.info(
                "Wallet reversed via sync: user=%s currency=%s amount=%s status=%s",
                tx.user_id, tx.currency, tx.amount, new_status,
            )

    logger.info("Transaction %s synced: %s -> %s", tx.id, old_status, new_status)
    return True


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
    """Sync a single transaction's status from Smartfastpay."""
    user_id = get_jwt_identity()
    tx = Transaction.query.filter_by(id=tx_id, user_id=user_id).first()
    if not tx:
        return jsonify({"error": "Transaction not found"}), 404
    if not tx.external_id:
        return jsonify({"error": "Transaction has no external ID"}), 400

    try:
        sfp_data = get_transaction_status(tx.external_id)
    except Exception as exc:
        logger.warning("SFP sync failed for tx=%s: %s", tx_id, exc)
        return jsonify({"transaction": tx.to_dict(), "synced": False}), 200

    if sfp_data is None:
        return jsonify({"transaction": tx.to_dict(), "synced": False}), 200

    updated = _apply_sfp_status(tx, sfp_data)
    if updated:
        db.session.commit()

    return jsonify({"transaction": tx.to_dict(), "synced": updated}), 200


@wallet_bp.post("/sync-pending")
@jwt_required()
def sync_pending():
    """
    Sync all pending transactions for the authenticated user against the
    Smartfastpay API.  Calls GET /v2/transaction/{id} for each pending tx
    and updates the local status + wallet balance.

    Returns a summary: { updated: N, unchanged: N, errors: N }
    """
    user_id = get_jwt_identity()
    pending_txs = (
        Transaction.query
        .filter_by(user_id=user_id, status=STATUS_PENDING)
        .all()
    )

    updated_count = unchanged_count = error_count = 0

    for tx in pending_txs:
        if not tx.external_id:
            unchanged_count += 1
            continue
        try:
            sfp_data = get_transaction_status(tx.external_id)
        except Exception as exc:
            logger.warning("SFP sync error tx=%s: %s", tx.id, exc)
            error_count += 1
            continue

        if sfp_data is None:
            error_count += 1
            continue

        if _apply_sfp_status(tx, sfp_data):
            updated_count += 1
        else:
            unchanged_count += 1

    if updated_count:
        db.session.commit()

    return jsonify({
        "updated": updated_count,
        "unchanged": unchanged_count,
        "errors": error_count,
    }), 200
