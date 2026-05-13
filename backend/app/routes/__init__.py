from app.routes.auth import auth_bp
from app.routes.wallet import wallet_bp
from app.routes.payin import payin_bp
from app.routes.payout import payout_bp
from app.routes.webhook import webhook_bp

__all__ = ["auth_bp", "wallet_bp", "payin_bp", "payout_bp", "webhook_bp"]
