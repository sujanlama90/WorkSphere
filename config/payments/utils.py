
import base64
import hashlib
import hmac

from decimal import Decimal, InvalidOperation
from django.conf import settings


def generate_esewa_signature(data):
    """
    Generate HMAC-SHA256 signature using the exact
    signed_field_names order provided in the data.
    """

    signed_field_names = data.get("signed_field_names")

    if not isinstance(signed_field_names, str):
        raise ValueError("Invalid signed_field_names.")

    fields = signed_field_names.split(",")

    if not fields or len(fields) != len(set(fields)):
        raise ValueError("Invalid or duplicate signed fields.")

    message_parts = []

    for field in fields:
        if not field or field not in data:
            raise ValueError(f"Missing signed field: {field}")

        message_parts.append(f"{field}={data[field]}")

    message = ",".join(message_parts)

    secret_key = settings.ESEWA_SECRET_KEY.encode("utf-8")

    digest = hmac.new(
        secret_key,
        message.encode("utf-8"),
        hashlib.sha256
    ).digest()

    return base64.b64encode(digest).decode("utf-8")


def verify_esewa_signature(data, received_signature):
    if not isinstance(received_signature, str) or not received_signature:
        return False

    try:
        expected_signature = generate_esewa_signature(data)

        return hmac.compare_digest(
            expected_signature,
            received_signature
        )

    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def normalize_esewa_amount(value):
    """
    Safely normalize eSewa amounts such as '1,000.0'
    into Decimal with two decimal places.
    """

    try:
        if isinstance(value, bool) or value is None:
            return None

        normalized = str(value).replace(",", "").strip()
        amount = Decimal(normalized)

        if not amount.is_finite() or amount <= 0:
            return None

        return amount.quantize(Decimal("0.01"))

    except (InvalidOperation, ValueError, TypeError):
        return None
