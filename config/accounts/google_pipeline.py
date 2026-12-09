from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils.text import slugify


User = get_user_model()


class GoogleLoginConfigurationError(Exception):
    pass


def verify_google_credential(credential):
    """
    Verify a Google ID token and return its trusted claims.
    The Google library validates the signature, issuer, expiry and audience.
    """
    if not settings.GOOGLE_CLIENT_ID:
        raise GoogleLoginConfigurationError(
            "Google login is not configured on the server."
        )

    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    try:
        payload = id_token.verify_oauth2_token(
            credential,
            Request(),
            settings.GOOGLE_CLIENT_ID
        )
    except (ValueError, GoogleAuthError) as error:
        raise ValueError("Invalid Google credential.") from error

    if payload.get("email_verified") is not True:
        raise ValueError("Your Google email address is not verified.")

    email = (payload.get("email") or "").strip().lower()
    if not email or "@" not in email:
        raise ValueError("Google did not provide a valid email address.")

    payload["email"] = email
    return payload


def get_or_create_google_user(payload):
    """
    Reuse an existing WorkSphere account by email.
    New Google accounts use the existing User model and CLIENT role.
    """
    email = (payload.get("email") or "").strip().lower()

    if payload.get("email_verified") is not True:
        raise ValueError("Your Google email address is not verified.")

    if not email or "@" not in email:
        raise ValueError("Google did not provide a valid email address.")

    existing_user = User.objects.filter(email__iexact=email).first()
    if existing_user:
        return existing_user, False

    base_username = slugify(email.split("@", 1)[0]) or "googleuser"
    base_username = base_username[:140]
    first_name = (payload.get("given_name") or "")[:150]
    last_name = (payload.get("family_name") or "")[:150]

    # Retry username collisions safely. If another request creates the same
    # email concurrently, return that account instead of making a duplicate.
    for suffix in range(1000):
        suffix_text = f"_{suffix + 1}" if suffix else ""
        username = f"{base_username[:150 - len(suffix_text)]}{suffix_text}"

        try:
            with transaction.atomic():
                user = User(
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=User.Role.CLIENT,
                    client=None,
                )
                user.set_unusable_password()
                user.save(force_insert=True)
                return user, True
        except IntegrityError:
            existing_user = User.objects.filter(email__iexact=email).first()
            if existing_user:
                return existing_user, False

    raise ValueError("Unable to create a unique WorkSphere username.")
