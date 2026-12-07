from rest_framework.generics import (
    CreateAPIView,
    GenericAPIView,
    RetrieveUpdateAPIView
)
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser
)
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.throttling import ScopedRateThrottle

from django.conf import settings
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator

from .serailizer import (
    RegisterSerializer,
    LoginSerializer,
    UserProfileSerializer,
    ChangePasswordSerializer,
    UserManagementSerializer,
    EmployeeDirectorySerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer
)

from .models import User
from .permissions import IsAdminUser as IsRoleAdminUser

from audit_logs.models import AuditLog
from audit_logs.utils import create_audit_log

from core.email_service import send_work_sphere_email


def create_account_audit_log(
    request,
    action,
    instance,
    description,
    actor=None
):
    """
    Create an audit log for account-related activities.

    actor is used for login because request.user is anonymous
    before authentication.
    """

    if actor is None and request and request.user.is_authenticated:
        actor = request.user

    ip_address = None

    if request:
        ip_address = request.META.get('REMOTE_ADDR')

    return AuditLog.objects.create(
        user=actor,
        action=action,
        model_name=instance.__class__.__name__,
        object_id=str(instance.pk) if instance.pk else None,
        description=description,
        ip_address=ip_address
    )


# =====================================================
# REGISTER API
# =====================================================

class RegisterView(CreateAPIView):

    serializer_class = RegisterSerializer

    # API Rate Limiting
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser
    ]

    def perform_create(self, serializer):

        user = serializer.save()

        # Create Audit Log.
        create_account_audit_log(
            request=self.request,
            action='CREATE',
            instance=user,
            description=(
                f"New user account registered: "
                f"'{user.username}'."
            ),
            actor=user
        )

        # Send Welcome Email.
        send_work_sphere_email(
            subject="Welcome to WorkSphere!",
            title="Welcome to WorkSphere!",
            message=(
                "Your account has been successfully created. "
                "We are excited to have you on WorkSphere."
            ),
            recipient_email=user.email,
            name=user.first_name or user.username,
            action_url=None,
        )


# =====================================================
# LOGIN API
# =====================================================

class LoginView(TokenObtainPairView):

    serializer_class = LoginSerializer

    # API Rate Limiting
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):

        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        authenticated_user = serializer.user

        # Create Login Audit Log.
        create_account_audit_log(
            request=request,
            action='LOGIN',
            instance=authenticated_user,
            description=(
                f"User '{authenticated_user.username}' "
                f"logged in successfully."
            ),
            actor=authenticated_user
        )

        return Response(
            serializer.validated_data,
            status=status.HTTP_200_OK
        )


# =====================================================
# LOGOUT API
# =====================================================

class LogoutView(GenericAPIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {
                    'detail': 'Refresh token is required.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)

            # Ensure the refresh token belongs to the logged-in user.
            if str(token.get('user_id')) != str(request.user.pk):
                return Response(
                    {
                        'detail': 'This refresh token does not belong to the authenticated user.'
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

            # Blacklist the refresh token.
            token.blacklist()

            # Create Logout Audit Log.
            create_audit_log(
                request=request,
                action='LOGOUT',
                instance=request.user,
                description=(
                    f"User '{request.user.username}' "
                    f"logged out successfully."
                )
            )

            return Response(
                {
                    'detail': 'Logout successful.'
                },
                status=status.HTTP_200_OK
            )

        except (TokenError, KeyError, ValueError, TypeError):
            return Response(
                {
                    'detail': 'Invalid or expired refresh token.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )


# =====================================================
# USER PROFILE API
# =====================================================

class UserProfileView(RetrieveUpdateAPIView):

    serializer_class = UserProfileSerializer

    permission_classes = [IsAuthenticated]

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser
    ]

    def get_object(self):
        return self.request.user

    def perform_update(self, serializer):

        user = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=user,
            description=(
                f"User '{user.username}' updated their profile."
            )
        )


# =====================================================
# CHANGE PASSWORD API
# =====================================================

class ChangePasswordView(GenericAPIView):

    serializer_class = ChangePasswordSerializer

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        serializer.save()

        # Do not store old or new passwords in AuditLog.
        create_audit_log(
            request=request,
            action='UPDATE',
            instance=request.user,
            description=(
                f"User '{request.user.username}' "
                f"changed their password."
            )
        )

        return Response(
            {"message": "Password changed successfully."},
            status=status.HTTP_200_OK
        )


# =====================================================
# FORGOT PASSWORD API
# =====================================================

class ForgotPasswordView(GenericAPIView):

    serializer_class = ForgotPasswordSerializer

    permission_classes = []

    # API Rate Limiting
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'forgot_password'

    def post(self, request):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']

        user = User.objects.filter(
            email__iexact=email,
            is_active=True
        ).first()

        # Same response whether the email exists or not.
        if user and user.has_usable_password():

            uid = urlsafe_base64_encode(
                force_bytes(user.pk)
            )

            token = default_token_generator.make_token(user)

            frontend_url = getattr(
                settings,
                'FRONTEND_URL',
                'http://localhost:5173'
            )

            reset_url = (
                f"{frontend_url.rstrip('/')}"
                f"/reset-password/?uid={uid}&token={token}"
            )

            send_work_sphere_email(
                subject="Reset Your WorkSphere Password",
                title="Password Reset Request",
                message=(
                    "We received a request to reset your "
                    "WorkSphere account password. Click the "
                    "button below to set a new password. "
                    "If you did not request this, you can "
                    "safely ignore this email."
                ),
                recipient_email=user.email,
                name=user.first_name or user.username,
                action_url=reset_url,
                action_text="Reset Password"
            )

        return Response(
            {
                'message': (
                    "If an account with that email exists, "
                    "a password reset link has been sent."
                )
            },
            status=status.HTTP_200_OK
        )


# =====================================================
# RESET PASSWORD API
# =====================================================

class ResetPasswordView(GenericAPIView):

    serializer_class = ResetPasswordSerializer

    permission_classes = []

    # API Rate Limiting
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'reset_password'

    def post(self, request):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        create_account_audit_log(
            request=request,
            action='UPDATE',
            instance=user,
            description=(
                f"User '{user.username}' "
                f"reset their account password."
            ),
            actor=user
        )

        return Response(
            {
                'message': (
                    'Password has been reset successfully. '
                    'Please log in with your new password.'
                )
            },
            status=status.HTTP_200_OK
        )


# =====================================================
# USER MANAGEMENT API
# =====================================================

class UserViewSet(ModelViewSet):

    serializer_class = UserManagementSerializer

    def get_permissions(self):

        user = self.request.user

        if (
            user.is_authenticated
            and user.role == User.Role.PROJECT_MANAGER
            and self.action == 'list'
        ):
            return [IsAuthenticated()]

        return [IsRoleAdminUser()]

    def get_queryset(self):

        user = self.request.user

        if user.role == User.Role.ADMIN:
            return User.objects.all().order_by('-date_joined')

        if (
            user.role == User.Role.PROJECT_MANAGER
            and self.action == 'list'
        ):
            return User.objects.filter(
                role=User.Role.EMPLOYEE,
                is_active=True
            ).order_by('username')

        return User.objects.none()

    def get_serializer_class(self):

        if (
            self.request.user.role == User.Role.PROJECT_MANAGER
            and self.action == 'list'
        ):
            return EmployeeDirectorySerializer

        return UserManagementSerializer

    def perform_create(self, serializer):

        user = serializer.save()

        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=user,
            description=(
                f"Admin created user account '{user.username}'."
            )
        )

    def perform_update(self, serializer):

        user = self.get_object()

        # Capture old values before updating.
        old_role = user.role
        old_is_active = user.is_active

        new_data = serializer.validated_data

        # Prevent Admin from deactivating their own account.
        if user == self.request.user:

            if new_data.get('is_active') is False:
                raise ValidationError(
                    "You cannot deactivate your own account."
                )

            if (
                new_data.get('role')
                and new_data['role'] != User.Role.ADMIN
            ):
                raise ValidationError(
                    "You cannot change your own Admin role."
                )

        # Protect the last active Admin.
        if (
            user.role == User.Role.ADMIN
            and user.is_active
            and (
                new_data.get('is_active') is False
                or (
                    'role' in new_data
                    and new_data['role'] != User.Role.ADMIN
                )
            )
        ):

            active_admins = User.objects.filter(
                role=User.Role.ADMIN,
                is_active=True
            ).count()

            if active_admins <= 1:
                raise ValidationError(
                    "You cannot deactivate or change the role "
                    "of the last active Admin."
                )

        updated_user = serializer.save()

        # Prepare Audit Log description.
        changes = []

        if old_role != updated_user.role:
            changes.append(
                f"role changed from '{old_role}' "
                f"to '{updated_user.role}'"
            )

        if old_is_active != updated_user.is_active:
            changes.append(
                f"account active status changed from "
                f"'{old_is_active}' to '{updated_user.is_active}'"
            )

        description = (
            f"Admin updated user account '{updated_user.username}'."
        )

        if changes:
            description += " Changes: " + "; ".join(changes) + "."

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=updated_user,
            description=description
        )

    def perform_destroy(self, instance):

        if instance.is_superuser:
            raise ValidationError(
                "Superuser account cannot be deleted."
            )

        if instance.role == User.Role.ADMIN and instance.is_active:

            active_admins = User.objects.filter(
                role=User.Role.ADMIN,
                is_active=True
            ).count()

            if active_admins <= 1:
                raise ValidationError(
                    "You cannot delete the last active Admin."
                )

        # Create Audit Log before deleting the user.
        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Admin deleted user account '{instance.username}'."
            )
        )

        instance.delete()
