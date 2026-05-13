import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Base configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")

    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@db:5432/smart_wallet",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "jwt-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)

    # Smartfastpay
    SFP_CLIENT_ID = os.getenv("SFP_CLIENT_ID", "")
    SFP_CLIENT_SECRET = os.getenv("SFP_CLIENT_SECRET", "")
    SFP_BASE_URL = os.getenv("SFP_BASE_URL", "https://sandbox.smartfastpay.com")
    SFP_BRANCH = os.getenv("SFP_BRANCH", "SmartWallet")

    # Public base URL (used for callback/notification URLs)
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:5000")

    # Frontend URL (used for redirect after checkout)
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
