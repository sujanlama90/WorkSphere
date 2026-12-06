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

from .serailizer import (
    RegisterSerializer,
    LoginSerializer,
    UserProfileSerializer,
    ChangePasswordSerializer,
    UserManagementSerializer,
    EmployeeDirectorySerializer
)

from .models import User
from .permissions import IsAdminUser as IsRoleAdminUser

from core.email_service import send_work_sphere_email


class RegisterView(CreateAPIView):
    serializer_class = RegisterSerializer
    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser
    ]

    def perform_create(self, serializer):
        user = serializer.save()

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


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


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


class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {"message": "Password changed successfully."},
            status=status.HTTP_200_OK
        )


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

    def perform_update(self, serializer):
        user = self.get_object()
        new_data = serializer.validated_data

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

        serializer.save()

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

        instance.delete()
