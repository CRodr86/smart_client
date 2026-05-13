"""
Validation helpers for user registration.
"""

import re
import phonenumbers

# Valid document types per country
VALID_DOCUMENTS: dict[str, list[dict]] = {
    "BRA": [
        {"abbreviation": "CPF", "regex": None},  # checksum validated separately
        {"abbreviation": "Passaporte", "regex": None},
    ],
    "COL": [
        {"abbreviation": "CC", "regex": r"^\d+$"},
        {"abbreviation": "CE", "regex": r"^\d{1,10}$"},
        {"abbreviation": "NIT", "regex": r"^\d{10}$"},
        {"abbreviation": "PA", "regex": None},
    ],
    "ARG": [
        {"abbreviation": "DNI", "regex": None},
        {"abbreviation": "PASS", "regex": None},
        {"abbreviation": "CUIT", "regex": None},
    ],
}

COUNTRY_PHONE_CODES = {
    "BRA": "BR",
    "COL": "CO",
    "ARG": "AR",
}


def validate_document(country: str, doc_type: str, doc_number: str) -> str | None:
    """
    Validate document type and number for the given country.

    Returns an error message string, or None if valid.
    """
    docs = VALID_DOCUMENTS.get(country)
    if not docs:
        return f"Country '{country}' is not supported."

    matched = next((d for d in docs if d["abbreviation"] == doc_type), None)
    if not matched:
        valid_types = [d["abbreviation"] for d in docs]
        return f"Document type '{doc_type}' is not valid for {country}. Valid: {valid_types}"

    if matched["regex"] and not re.match(matched["regex"], doc_number):
        return (
            f"Document number '{doc_number}' does not match the required format "
            f"for document type '{doc_type}'."
        )

    # CPF checksum validation
    if doc_type == "CPF":
        err = _validate_cpf(doc_number)
        if err:
            return err

    return None


def _validate_cpf(cpf: str) -> str | None:
    """Return an error string if CPF is invalid, None if valid."""
    digits = re.sub(r"\D", "", cpf)
    if len(digits) != 11 or len(set(digits)) == 1:
        return "CPF must have 11 digits and cannot be all the same digit."

    def _check(d: str, n: int) -> bool:
        total = sum(int(d[i]) * (n - i) for i in range(n - 1))
        remainder = (total * 10) % 11
        expected = 0 if remainder >= 10 else remainder
        return expected == int(d[n - 1])

    if not _check(digits, 10) or not _check(digits, 11):
        return "CPF number is invalid (checksum failed)."

    return None


def normalize_phone(raw_phone: str, country: str) -> tuple[str | None, str | None]:
    """
    Parse and normalize a phone number to E.164 format.

    Strips leading zeros from the national number part.
    Returns (e164_string, error_message). On success error_message is None.
    """
    region = COUNTRY_PHONE_CODES.get(country)
    if not region:
        return None, f"Unsupported country: {country}"

    try:
        parsed = phonenumbers.parse(raw_phone, region)
    except phonenumbers.NumberParseException as exc:
        return None, f"Invalid phone number: {exc}"

    if not phonenumbers.is_valid_number(parsed):
        return None, "Phone number is not valid."

    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    # E.164 already strips leading zeros from national number.
    # Enforce max 15 digits (including country code digits) per E.164 spec.
    digits_only = e164.lstrip("+")
    if len(digits_only) > 15:
        return None, "Phone number exceeds 15 digits."

    return e164, None
