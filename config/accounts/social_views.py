import secrets

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import redirect
from django.middleware.csrf import get_token
from django.urls import reverse
from django.utils.html import escape
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.http import HttpResponse
from django.views import View

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .views import create_account_audit_log


SOCIAL_LOGIN_CODE_PREFIX = "worksphere:social-login:"

class GoogleSocialAuthStartView(View):
    """Bridge a browser GET into social-auth's CSRF-protected POST begin view."""

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        begin_url = reverse(
            f"{settings.SOCIAL_AUTH_URL_NAMESPACE}:begin",
            args=("google-oauth2",),
        )
        csrf_token = get_token(request)
        html = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Connecting to Google</title></head>
<body>
    <p>Connecting securely to Google...</p>
    <form id="google-social-auth-form" method="post" action="{escape(begin_url)}">
        <input type="hidden" name="csrfmiddlewaretoken" value="{escape(csrf_token)}">
        <noscript><button type="submit">Continue with Google</button></noscript>
    </form>
    <script>document.getElementById("google-social-auth-form").submit();</script>
</body>
</html>"""
        return HttpResponse(html)



class SocialLoginCompleteView(View):
    """Issue a short-lived, one-time code after the OAuth callback."""

    def get(self, request):
        if not request.user.is_authenticated or not request.user.is_active:
            return redirect(
                f"{settings.FRONTEND_URL.rstrip('/')}/login?google_error=1"
            )

        code = secrets.token_urlsafe(32)
        cache.set(
            f"{SOCIAL_LOGIN_CODE_PREFIX}{code}",
            request.user.pk,
            timeout=90,
        )

        create_account_audit_log(
            request=request,
            action="LOGIN",
            instance=request.user,
            description=f"User '{request.user.username}' logged in with Google.",
            actor=request.user,
        )

        return redirect(
            f"{settings.FRONTEND_URL.rstrip('/')}/auth/callback?code={code}"
        )


class SocialLoginExchangeView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "google_login"

    def post(self, request):
        code = request.data.get("code")
        if not isinstance(code, str) or not code.strip():
            return Response(
                {"detail": "Social login code is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cache_key = f"{SOCIAL_LOGIN_CODE_PREFIX}{code}"
        user_id = cache.get(cache_key)
        if user_id is None:
            return Response(
                {"detail": "This Google login code is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cache.delete(cache_key)

        try:
            user = User.objects.get(pk=user_id, is_active=True)
        except User.DoesNotExist:
            return Response(
                {"detail": "This WorkSphere account is unavailable."},
                status=status.HTTP_403_FORBIDDEN,
            )

        refresh = RefreshToken.for_user(user)
        return Response(
            {"access": str(refresh.access_token), "refresh": str(refresh)},
            status=status.HTTP_200_OK,
        )
