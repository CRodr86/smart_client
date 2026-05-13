import uuid
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    """User model representing a wallet owner."""

    __tablename__ = "users"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(3), nullable=False)  # ARG, BRA, COL

    # Phone (E.164 format: +CC NNNNN...)
    phone = db.Column(db.String(20), nullable=False)

    # Address
    address_1 = db.Column(db.String(255), nullable=False)
    address_2 = db.Column(db.String(255), nullable=True)
    number = db.Column(db.String(20), nullable=False)
    neighborhood = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(255), nullable=False)
    state = db.Column(db.String(255), nullable=False)
    postal_code = db.Column(db.String(20), nullable=False)
    country_code = db.Column(db.String(3), nullable=False)  # ARG, BRA, COL

    # Document
    document_type = db.Column(db.String(20), nullable=False)
    document_number = db.Column(db.String(50), unique=True, nullable=False)

    # Timestamps
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    wallets = db.relationship("Wallet", back_populates="user", lazy="dynamic")
    transactions = db.relationship("Transaction", back_populates="user", lazy="dynamic")

    def set_password(self, password: str) -> None:
        """Hash and store the user's password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plain-text password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        """Serialize user data (excluding sensitive fields)."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "country": self.country,
            "phone": self.phone,
            "address": {
                "address_1": self.address_1,
                "address_2": self.address_2,
                "number": self.number,
                "neighborhood": self.neighborhood,
                "city": self.city,
                "state": self.state,
                "postal_code": self.postal_code,
                "country_code": self.country_code,
            },
            "document": {
                "type": self.document_type,
                "number": self.document_number,
            },
            "created_at": self.created_at.isoformat(),
        }
