"""
Smartfastpay API service.

Handles authentication (OAuth2 client credentials) and all API calls
to the Smartfastpay sandbox/live endpoints.
"""

import base64
import logging
import requests
import hmac, hashlib
from datetime import datetime, timedelta, timezone
from flask import current_app

logger = logging.getLogger(__name__)

_token_cache: dict = {"access_token": None, "expires_at": None}


def _get_access_token() -> str:
    """
    Retrieve a valid OAuth2 access token from Smartfastpay.

    Tokens are cached in memory until 60 seconds before expiry.
    """
    now = datetime.now(timezone.utc)

    if _token_cache["access_token"] and _token_cache["expires_at"]:
        if now < _token_cache["expires_at"] - timedelta(seconds=60):
            return _token_cache["access_token"]

    client_id = current_app.config["SFP_CLIENT_ID"]
    client_secret = current_app.config["SFP_CLIENT_SECRET"]
    base_url = current_app.config["SFP_BASE_URL"]

    credentials = base64.b64encode(
        f"{client_id}:{client_secret}".encode()
    ).decode()

    response = requests.post(
        f"{base_url}/oauth2/token",
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={"grant_type": "client_credentials"},
        timeout=15,
    )

    response.raise_for_status()
    body = response.json()
    # Token is nested under the "data" key: {"requestId": ..., "data": {"access_token": ...}}
    data = body.get("data", body)

    _token_cache["access_token"] = data["access_token"]
    expires_in = data.get("expires_in", 3600)
    _token_cache["expires_at"] = now + timedelta(seconds=expires_in)

    logger.info("Smartfastpay access token refreshed")
    return _token_cache["access_token"]


def _headers() -> dict:
    """Build the Authorization header with a valid bearer token."""
    return {
        "Authorization": f"Bearer {_get_access_token()}",
        "Content-Type": "application/json",
    }


def create_checkout(
    *,
    customer: dict,
    transaction_id: str,
    currency: str,
    amount: float,
    country: str,
    notification_url: str,
    redirect_url: str,
) -> dict:
    """
    Create a pay-in checkout session.

    Returns the Smartfastpay response dict with 'url' and 'transaction_id'.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    payload = {
        "customer": customer,
        "transaction": {
            "id": transaction_id,
            "currency": currency,
            "amount": amount,
        },
        "country": country,
        "notification_url": notification_url,
        "redirect_url": redirect_url,
    }

    response = requests.post(
        f"{base_url}/v2/transaction/checkout",
        json=payload,
        headers=_headers(),
        timeout=20,
    )

    response.raise_for_status()
    return response.json()


def create_payout(*, payload: dict) -> dict:
    """
    Create a pay-out request.

    The caller is responsible for building the full payload according to the
    payment method and country.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    response = requests.post(
        f"{base_url}/v2/payout",
        json=payload,
        headers=_headers(),
        timeout=20,
    )

    response.raise_for_status()
    return response.json()


def fetch_all_transactions() -> list:
    """
    Fetch all transactions from Smartfastpay.

    Returns the list contained in the ``data`` key of the response.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    response = requests.get(
        f"{base_url}/v2/transactions",
        headers=_headers(),
        timeout=20,
    )

    response.raise_for_status()
    body = response.json()
    return body.get("data", [])


def create_payin(
    *,
    customer: dict,
    transaction_id: str,
    currency: str,
    amount: float,
    country: str,
    payment_method: str,
    notification_url: str,
    extra: dict | None = None,
) -> dict:
    """
    Call POST /v2/payin for direct (non-checkout) payment methods.

    Returns the full Smartfastpay response dict.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    payload = {
        "customer": customer,
        "transaction": {
            "id": transaction_id,
            "currency": currency,
            "amount": amount,
        },
        "country": country,
        "payment_method": payment_method,
        "notification_url": notification_url,
    }
    if extra:
        payload["extra"] = extra

    response = requests.post(
        f"{base_url}/v2/payin",
        json=payload,
        headers=_headers(),
        timeout=20,
    )

    response.raise_for_status()
    return response.json()


def create_credit_card_payin(
    *,
    customer_id: str,
    name: str,
    email: str,
    document: str,
    amount: float,
    currency: str,
    transaction_id: str,
    notification_url: str,
    redirect_url: str,
) -> dict:
    """
    Call POST /credit_card for credit card payments.

    Returns the full Smartfastpay response dict.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    payload = {
        "customer_id": customer_id,
        "name": name,
        "email": email,
        "document": document,
        "amount": amount,
        "currency": currency,
        "callback": notification_url,
        "transaction": {
            "id": transaction_id,
            "redirect": {"url": redirect_url},
        },
    }

    response = requests.post(
        f"{base_url}/credit_card",
        json=payload,
        headers=_headers(),
        timeout=20,
    )

    response.raise_for_status()
    return response.json()


def get_transaction_status(external_id: str) -> dict | None:
    """
    Query the current status of a transaction from Smartfastpay.

    Returns the response dict, or None if the endpoint returns 404.
    Raises for other HTTP errors.
    """
    base_url = current_app.config["SFP_BASE_URL"]

    response = requests.get(
        f"{base_url}/v2/transaction/{external_id}",
        headers=_headers(),
        timeout=15,
    )

    if response.status_code == 404:
        return None

    response.raise_for_status()
    return response.json()


def verify_signature(raw_body: bytes, signature_header: str) -> bool:
    """
    Verify the signature of a Smartfastpay webhook request.

    Returns True if the signature is valid, False otherwise.
    """
    secret = current_app.config["SFP_WEBHOOK_SECRET"]
    timestamp, receved_sig = None, None
    for part in signature_header.split(","):
        key, _, value = part.partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            receved_sig = value
    if not timestamp or not receved_sig:
        logger.warning("Missing timestamp or signature in header")
        return False
    signed = f"{timestamp}.{raw_body.decode()}"
    expected_sig = hmac.new(secret.encode(), signed.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_sig, receved_sig)