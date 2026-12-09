from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from social_core.exceptions import AuthForbidden


User = get_user_model()


def require_verified_google_email(strategy, backend, response, details, *args, **kwargs):
    """Reject Google profiles that do not explicitly report a verified email."""
    if backend.name != "google-oauth2":
        return {}

    verified = (
        response.get("email_verified") is True
        or response.get("verified_email") is True
    )
    if not verified:
        raise AuthForbidden(backend)
    return {}


def associate_by_email(strategy, details, backend, uid, user=None, *args, **kwargs):
    """Reuse matching WorkSphere accounts without changing their account data."""
    if user:
        return {"user": user}
    if backend.name != "google-oauth2":
        return {}

    email = (details.get("email") or "").strip().lower()
    if not email:
        raise AuthForbidden(backend)

    existing_user = User.objects.filter(email__iexact=email).first()
    if existing_user:
        if not existing_user.is_active:
            raise AuthForbidden(backend)
        return {"user": existing_user}
    return {}


def create_worksphere_user(strategy, details, backend, user=None, username=None, *args, **kwargs):
    """Create new Google users in the existing User model as CLIENT."""
    if user:
        if not user.is_active:
            raise AuthForbidden(backend)
        return {"user": user}
    if backend.name != "google-oauth2":
        return {}

    email = (details.get("email") or "").strip().lower()
    if not email:
        raise AuthForbidden(backend)

    existing_user = User.objects.filter(email__iexact=email).first()
    if existing_user:
        if not existing_user.is_active:
            raise AuthForbidden(backend)
        return {"user": existing_user}

    base_username = (username or slugify(email.split("@", 1)[0]) or "client")[:140]
    candidate = base_username
    suffix = 1
    while User.objects.filter(username=candidate).exists():
        suffix_text = f"_{suffix}"
        candidate = f"{base_username[:150 - len(suffix_text)]}{suffix_text}"
        suffix += 1

    while True:
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=candidate,
                    email=email,
                    password=None,
                    first_name=(details.get("first_name") or "")[:150],
                    last_name=(details.get("last_name") or "")[:150],
                    role=User.Role.CLIENT,
                    client=None,
                )
            return {"user": user}
        except IntegrityError:
            # Another callback may have created this email at the same time.
            existing_user = User.objects.filter(email__iexact=email).first()
            if existing_user:
                if not existing_user.is_active:
                    raise AuthForbidden(backend)
                return {"user": existing_user}

            suffix_text = f"_{suffix}"
            candidate = f"{base_username[:150 - len(suffix_text)]}{suffix_text}"
            suffix += 1
