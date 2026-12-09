from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .google_pipeline import (
    GoogleLoginConfigurationError,
    get_or_create_google_user,
    verify_google_credential,
)
from .views import create_account_audit_log


class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "google_login"

    def post(self, request):
        credential = request.data.get("credential")

        if not isinstance(credential, str) or not credential.strip():
            return Response(
                {"detail": "Google credential is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            google_payload = verify_google_credential(credential)
            user, created = get_or_create_google_user(google_payload)
        except GoogleLoginConfigurationError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ValueError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not user.is_active:
            return Response(
                {"detail": "This account is inactive. Please contact an administrator."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if created:
            create_account_audit_log(
                request=request,
                action="CREATE",
                instance=user,
                description=f"New Google account created for '{user.username}'.",
                actor=user,
            )

        create_account_audit_log(
            request=request,
            action="LOGIN",
            instance=user,
            description=f"User '{user.username}' logged in with Google.",
            actor=user,
        )

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            },
            status=status.HTTP_200_OK,
        )
