"""
Authentication routes: registration and login.
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models.user import User
from app.models.wallet import Wallet, CURRENCY_COUNTRY_MAP
from app.utils.validators import validate_document, normalize_phone

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

REQUIRED_FIELDS = [
    "name", "email", "password", "country",
    "phone", "address_1", "number", "neighborhood",
    "city", "state", "postal_code", "country_code",
    "document_type", "document_number",
]


@auth_bp.post("/register")
def register():
    """Register a new user and create empty wallets for all supported currencies."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    # Validate required fields
    missing = [f for f in REQUIRED_FIELDS if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing required fields: {missing}"}), 400

    country = data["country"].upper()
    if country not in ("ARG", "BRA", "COL"):
        return jsonify({"error": "country must be ARG, BRA or COL"}), 400

    # Validate document
    doc_error = validate_document(
        country, data["document_type"], data["document_number"]
    )
    if doc_error:
        return jsonify({"error": doc_error}), 400

    # Normalize phone
    phone_e164, phone_error = normalize_phone(data["phone"], country)
    if phone_error:
        return jsonify({"error": phone_error}), 400

    # Check uniqueness
    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "Email already in use"}), 409

    if User.query.filter_by(document_number=data["document_number"]).first():
        return jsonify({"error": "Document number already registered"}), 409

    user = User(
        name=data["name"],
        email=data["email"],
        country=country,
        phone=phone_e164,
        address_1=data["address_1"],
        address_2=data.get("address_2"),
        number=data["number"],
        neighborhood=data["neighborhood"],
        city=data["city"],
        state=data["state"],
        postal_code=data["postal_code"],
        country_code=data["country_code"].upper(),
        document_type=data["document_type"],
        document_number=data["document_number"],
    )
    user.set_password(data["password"])

    db.session.add(user)

    # Create wallets for all three currencies
    for currency in CURRENCY_COUNTRY_MAP.keys():
        wallet = Wallet(user=user, currency=currency, balance=0)
        db.session.add(wallet)

    db.session.commit()

    access_token = create_access_token(identity=user.id)
    return jsonify({"user": user.to_dict(), "access_token": access_token}), 201


@auth_bp.post("/login")
def login():
    """Authenticate a user and return a JWT access token."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid credentials"}), 401

    access_token = create_access_token(identity=user.id)
    return jsonify({"user": user.to_dict(), "access_token": access_token}), 200
