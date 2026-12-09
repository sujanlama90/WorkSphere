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


def social_user_by_verified_email(
    strategy, backend, uid, details, *args, **kwargs
):
    """
    Resolve an existing Google identity without trusting the browser's
    currently authenticated Django session user.

    A stale association whose WorkSphere email differs from Google's verified
    email is removed; the WorkSphere user itself is never deleted or modified.
    """
    if backend.name != "google-oauth2":
        return {}

    email = (details.get("email") or "").strip().lower()
    if not email:
        raise AuthForbidden(backend)

    social = strategy.storage.user.get_social_auth(backend.name, uid)

    if social:
        linked_user = social.user
        linked_email = (linked_user.email or "").strip().lower()

        if linked_email == email:
            if not linked_user.is_active:
                raise AuthForbidden(backend)
            return {
                "social": social,
                "user": linked_user,
                "is_new": False,
                "new_association": False,
            }

        # Repair only the incorrect Google-to-WorkSphere association.
        # Never delete or modify the linked WorkSphere user.
        social.delete()

    # Ignore any user authenticated in the pre-existing Django session.
    # Email association is handled by associate_by_email below.
    return {
        "social": None,
        "user": None,
        "is_new": True,
        "new_association": True,
    }


def associate_by_email(strategy, details, backend, uid, user=None, *args, **kwargs):
    """Reuse only the WorkSphere account whose email matches Google exactly."""
    if backend.name != "google-oauth2":
        return {}

    email = (details.get("email") or "").strip().lower()
    if not email:
        raise AuthForbidden(backend)

    # A user returned by the verified-identity resolver must also match email.
    if user and (user.email or "").strip().lower() == email:
        if not user.is_active:
            raise AuthForbidden(backend)
        return {"user": user}

    # Never trust a pre-existing Django session user for a different Google email.
    existing_user = User.objects.filter(email__iexact=email).first()
    if existing_user:
        if not existing_user.is_active:
            raise AuthForbidden(backend)
        return {"user": existing_user}

    return {"user": None}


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
