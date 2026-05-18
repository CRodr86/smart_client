import uuid
from datetime import datetime, timezone
from app.extensions import db

# Transaction direction
DIRECTION_PAYIN = "payin"
DIRECTION_PAYOUT = "payout"

# Transaction statuses (mirrors Smartfastpay statuses)
STATUS_PENDING = "pending"
STATUS_PAID = "paid"
STATUS_CANCELLED = "cancelled"
STATUS_FAILED = "failed"
STATUS_EXPIRED = "expired"
STATUS_DENIED = "denied"        # Rejected by bank / processor
STATUS_CHARGEBACK = "chargeback"    # Customer dispute — bank reversed the charge
STATUS_REFUNDING = "refunding"   # Refund in progress (transitional)
STATUS_REFUNDED = "refunded"     # Refund completed — merchant/SFP returned the money


class Transaction(db.Model):
    """Transaction model — records every pay-in and pay-out attempt."""

    __tablename__ = "transactions"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # The external ID returned by Smartfastpay after creating the transaction
    external_id = db.Column(db.String(36), nullable=True, unique=True, index=True)

    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    direction = db.Column(db.String(10), nullable=False)  # payin | payout
    payment_method = db.Column(db.String(30), nullable=True)  # pix, bank_transfer, etc.
    currency = db.Column(db.String(3), nullable=False)
    amount = db.Column(db.Numeric(18, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default=STATUS_PENDING)

    # Checkout URL returned by Smartfastpay (pay-in only)
    checkout_url = db.Column(db.Text, nullable=True)

    # Raw payload sent/received (for debugging)
    sfp_response = db.Column(db.JSON, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = db.relationship("User", back_populates="transactions")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "external_id": self.external_id,
            "direction": self.direction,
            "payment_method": self.payment_method,
            "currency": self.currency,
            "amount": float(self.amount),
            "status": self.status,
            "checkout_url": self.checkout_url,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
