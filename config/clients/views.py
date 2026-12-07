
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import Client, ClientJoinRequest
from .serializers import (
    ClientSerializer,
    ClientListSerializer,
    ClientJoinRequestSerializer,
)
from .permissions import IsAdminOrProjectManager

from accounts.permissions import IsAdminUser
from notifications.models import Notification

from core.email_service import send_work_sphere_email


class ClientViewSet(ModelViewSet):

    serializer_class = ClientSerializer
    permission_classes = [IsAdminOrProjectManager]

    filterset_fields = [
        'name',
        'is_active',
        'created_at',
    ]

    search_fields = [
        'name',
        'contact_person',
        'email',
        'phone',
        'address',
        'description',
    ]

    ordering_fields = [
        'name',
        'contact_person',
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        if user.role == 'CLIENT':
            return Client.objects.filter(
                is_active=True
            ).order_by('-created_at')

        return Client.objects.all().order_by('-created_at')

    def get_serializer_class(self):

        if self.request.user.role == 'CLIENT':
            return ClientListSerializer

        return ClientSerializer

    def get_permissions(self):

        if self.action == 'destroy':
            return [IsAdminUser()]

        return super().get_permissions()


class ClientJoinRequestViewSet(ModelViewSet):

    serializer_class = ClientJoinRequestSerializer
    permission_classes = [IsAuthenticated]

    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):

        user = self.request.user

        if user.role == 'ADMIN':
            return ClientJoinRequest.objects.select_related(
                'user',
                'client',
                'reviewed_by'
            ).all().order_by('-created_at')

        if user.role == 'CLIENT':
            return ClientJoinRequest.objects.select_related(
                'user',
                'client',
                'reviewed_by'
            ).filter(user=user).order_by('-created_at')

        return ClientJoinRequest.objects.none()

    def get_permissions(self):

        if self.action == 'review':
            return [IsAdminUser()]

        return super().get_permissions()

    def perform_create(self, serializer):

        if self.request.user.role != 'CLIENT':
            raise ValidationError(
                "Only Client users can submit join requests."
            )

        User = get_user_model()

        with transaction.atomic():

            user = User.objects.select_for_update().get(
                pk=self.request.user.pk
            )

            if user.client is not None:
                raise ValidationError(
                    "You are already assigned to a company."
                )

            existing_request = ClientJoinRequest.objects.filter(
                user=user,
                status=ClientJoinRequest.Status.PENDING
            ).exists()

            if existing_request:
                raise ValidationError(
                    "You already have a pending join request."
                )

            serializer.save(user=user)

    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):

        User = get_user_model()

        with transaction.atomic():

            join_request = get_object_or_404(
                ClientJoinRequest.objects.select_for_update(),
                pk=pk
            )

            if join_request.status != ClientJoinRequest.Status.PENDING:
                raise ValidationError(
                    "This join request has already been reviewed."
                )

            new_status = request.data.get('status')
            feedback = request.data.get('admin_feedback', '')

            if new_status not in [
                ClientJoinRequest.Status.APPROVED,
                ClientJoinRequest.Status.REJECTED
            ]:
                raise ValidationError({
                    'status': 'Status must be APPROVED or REJECTED.'
                })

            if not isinstance(feedback, str):
                raise ValidationError({
                    'admin_feedback': 'Feedback must be a valid string.'
                })

            user = User.objects.select_for_update().get(
                pk=join_request.user_id
            )

            if new_status == ClientJoinRequest.Status.APPROVED:

                if user.client is not None:
                    raise ValidationError(
                        "This user is already assigned to a company."
                    )

                if not join_request.client.is_active:
                    raise ValidationError(
                        "Cannot approve a request for an inactive company."
                    )

                user.client = join_request.client
                user.save(update_fields=['client'])

                title = "Company Join Request Approved"

                message = (
                    f"Your request to join "
                    f"{join_request.client.name} has been approved."
                )

                email_subject = "Your Company Join Request is Approved"
                email_title = "Company Join Request Approved"

                email_message = (
                    f"Congratulations! Your request to join "
                    f"{join_request.client.name} has been approved. "
                    "You can now access your company-related projects "
                    "and activities on WorkSphere."
                )

            else:

                title = "Company Join Request Rejected"

                message = (
                    f"Your request to join "
                    f"{join_request.client.name} has been rejected."
                )

                if feedback:
                    message += f" Admin feedback: {feedback}"

                email_subject = "Your Company Join Request was Rejected"
                email_title = "Company Join Request Rejected"

                email_message = (
                    f"Your request to join {join_request.client.name} "
                    "has been rejected."
                )

                if feedback:
                    email_message += f" Admin feedback: {feedback}"

            join_request.status = new_status
            join_request.admin_feedback = feedback
            join_request.reviewed_by = request.user
            join_request.reviewed_at = timezone.now()

            join_request.save()

            # Existing in-app notification
            Notification.objects.create(
                recipient=user,
                actor=request.user,
                title=title,
                message=message,
                notification_type=Notification.NotificationType.JOIN_REQUEST
            )

        # Send email after database transaction succeeds
        send_work_sphere_email(
            subject=email_subject,
            title=email_title,
            message=email_message,
            recipient_email=user.email,
            name=user.first_name or user.username,
        )

        serializer = self.get_serializer(join_request)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )
