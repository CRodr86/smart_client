from datetime import datetime, timezone
from app.extensions import db

# Supported currencies and their corresponding countries
CURRENCY_COUNTRY_MAP = {
    "BRL": "BRA",
    "ARS": "ARG",
    "COP": "COL",
}


class Wallet(db.Model):
    """Wallet model — one entry per user per currency."""

    __tablename__ = "wallets"
    __table_args__ = (
        db.UniqueConstraint("user_id", "currency", name="uq_wallet_user_currency"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    currency = db.Column(db.String(3), nullable=False)  # BRL, ARS, COP
    balance = db.Column(db.Numeric(18, 2), nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = db.relationship("User", back_populates="wallets")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "currency": self.currency,
            "balance": float(self.balance),
            "updated_at": self.updated_at.isoformat(),
        }
