"""
Wallet routes: retrieve balances and transaction history.
"""

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import Transaction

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
