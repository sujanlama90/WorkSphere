
import os

from datetime import timedelta

from django.db import transaction
from django.http import FileResponse
from django.utils import timezone

from rest_framework.viewsets import ModelViewSet
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, NotFound
from rest_framework.decorators import action

from .models import (
    Ticket,
    TicketComment,
    TicketAttachment,
    TicketPrioritySetting,
)

from accounts.models import User

from .serializers import (
    TicketSerializer,
    TicketCommentSerializer,
    TicketAttachmentSerializer,
    TicketPrioritySettingSerializer,
)

from .permissions import (
    TicketPermission,
    TicketCommentPermission,
    TicketAttachmentPermission,
)

from notifications.models import Notification
from audit_logs.utils import create_audit_log
from core.email_service import send_work_sphere_email


def send_ticket_update_email(ticket, client_user):
    """
    Send ticket status update email to the actual project client.
    """

    if (
        not client_user
        or not client_user.is_active
        or not client_user.email
    ):
        return False

    return send_work_sphere_email(
        subject=f"Support Ticket Updated: {ticket.title}",
        title="Support Ticket Status Updated!",
        message=(
            f"Your support ticket '{ticket.title}' "
            f"for project '{ticket.project.name}' "
            f"has been updated. "
            f"Current status: {ticket.status}. "
            "Please log in to WorkSphere to view the latest details."
        ),
        recipient_email=client_user.email,
        name=client_user.first_name or client_user.username,
        action_url=None,
        action_text="View Ticket",
    )


def create_ticket_notifications(
    recipients,
    actor,
    title,
    message,
    notification_type=Notification.NotificationType.TICKET,
):
    """
    Create notifications without duplicate recipients.
    Excludes inactive users and the actor.
    """

    unique_recipients = {
        user.id: user
        for user in recipients
        if (
            user
            and user.is_active
            and user != actor
        )
    }

    notifications = [
        Notification(
            recipient=recipient,
            actor=actor,
            title=title,
            message=message,
            notification_type=notification_type,
        )
        for recipient in unique_recipients.values()
    ]

    if notifications:
        Notification.objects.bulk_create(notifications)


class TicketViewSet(ModelViewSet):

    serializer_class = TicketSerializer
    permission_classes = [TicketPermission]

    filterset_fields = [
        'project',
        'created_by',
        'assigned_to',
        'status',
        'priority',
    ]

    search_fields = [
        'title',
        'description',
    ]

    ordering_fields = [
        'title',
        'status',
        'priority',
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        queryset = Ticket.objects.select_related(
            'project',
            'project__project_manager',
            'project__client_user',
            'created_by',
            'assigned_to',
        ).filter(project__is_archived=False)

        if user.role == User.Role.ADMIN:
            return queryset.order_by('-created_at')

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                project__project_manager=user
            ).order_by('-created_at')

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                assigned_to=user
            ).order_by('-created_at')

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                project__client_user=user
            ).order_by('-created_at')

        return queryset.none()

    @transaction.atomic
    def perform_create(self, serializer):

        ticket = serializer.save(
            created_by=self.request.user
        )

        actor = self.request.user

        # Notify active Admins.
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True,
        ).exclude(
            id=actor.id
        )

        recipients = list(admins)

        # Notify Project Manager if available.
        project_manager = ticket.project.project_manager

        if project_manager:
            recipients.append(project_manager)

        create_ticket_notifications(
            recipients=recipients,
            actor=actor,
            title="New Support Ticket",
            message=(
                f"A new ticket '{ticket.title}' has been created."
            ),
        )

        # Create Audit Log.
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=ticket,
            description=(
                f"Created support ticket '{ticket.title}'."
            )
        )

    @transaction.atomic
    def perform_update(self, serializer):

        old_ticket = self.get_object()

        old_assigned_to = old_ticket.assigned_to
        old_status = old_ticket.status
        old_priority = old_ticket.priority

        new_priority = serializer.validated_data.get(
            'priority',
            old_priority,
        )

        # Recalculate deadline when priority changes.
        if new_priority != old_priority:

            priority_setting = TicketPrioritySetting.objects.filter(
                priority=new_priority
            ).first()

            if priority_setting is None:
                raise serializers.ValidationError({
                    'priority': (
                        'Deadline setting for this priority '
                        'is not configured.'
                    )
                })

            new_deadline = timezone.now() + timedelta(
                hours=priority_setting.deadline_hours
            )

            ticket = serializer.save(
                deadline_at=new_deadline
            )

        else:
            ticket = serializer.save()

        actor = self.request.user

        new_assigned_to = ticket.assigned_to
        new_status = ticket.status
        new_priority = ticket.priority

        # 1. Notify newly assigned employee.
        if (
            new_assigned_to
            and new_assigned_to != old_assigned_to
        ):
            create_ticket_notifications(
                recipients=[new_assigned_to],
                actor=actor,
                title="New Ticket Assigned",
                message=(
                    f"A ticket '{ticket.title}' "
                    "has been assigned to you."
                ),
            )

        # 2. Notify Client and Project Manager when status changes.
        if new_status != old_status:

            client_user = ticket.project.client_user
            project_manager = ticket.project.project_manager

            recipients = [
                client_user,
                project_manager,
            ]

            create_ticket_notifications(
                recipients=recipients,
                actor=actor,
                title="Ticket Status Updated",
                message=(
                    f"Ticket '{ticket.title}' "
                    f"status changed to {new_status}."
                ),
            )

            # Send email to actual project client after commit.
            if client_user and client_user.is_active:

                transaction.on_commit(
                    lambda: send_ticket_update_email(
                        ticket,
                        client_user,
                    )
                )

        # 3. Create Audit Log.
        changes = []

        if old_status != new_status:
            changes.append(
                f"status changed from '{old_status}' to '{new_status}'"
            )

        if old_priority != new_priority:
            changes.append(
                f"priority changed from '{old_priority}' "
                f"to '{new_priority}'"
            )

        if old_assigned_to != new_assigned_to:
            old_username = (
                old_assigned_to.username
                if old_assigned_to else "Unassigned"
            )
            new_username = (
                new_assigned_to.username
                if new_assigned_to else "Unassigned"
            )

            changes.append(
                f"assignment changed from '{old_username}' "
                f"to '{new_username}'"
            )

        description = (
            f"Updated support ticket '{ticket.title}'."
        )

        if changes:
            description += " Changes: " + "; ".join(changes) + "."

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=ticket,
            description=description
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted support ticket '{instance.title}'."
            )
        )

        super().perform_destroy(instance)


class TicketCommentViewSet(ModelViewSet):

    serializer_class = TicketCommentSerializer
    permission_classes = [TicketCommentPermission]

    filterset_fields = [
        'ticket',
        'user',
        'created_at',
    ]

    search_fields = [
        'message',
        'ticket__title',
        'user__username',
    ]

    ordering_fields = [
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        queryset = TicketComment.objects.select_related(
            'ticket',
            'ticket__project',
            'ticket__project__project_manager',
            'ticket__project__client_user',
            'ticket__assigned_to',
            'user',
        ).filter(ticket__project__is_archived=False)

        if user.role == User.Role.ADMIN:
            return queryset.order_by('-created_at')

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                ticket__project__project_manager=user
            ).order_by('-created_at')

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                ticket__assigned_to=user
            ).order_by('-created_at')

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                ticket__project__client_user=user
            ).order_by('-created_at')

        return queryset.none()

    @transaction.atomic
    def perform_create(self, serializer):

        comment = serializer.save(
            user=self.request.user
        )

        ticket = comment.ticket
        actor = self.request.user

        # Collect active Admins.
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True,
        )

        recipients = list(admins)

        # Project Manager.
        recipients.append(ticket.project.project_manager)

        # Actual Client User of the project.
        recipients.append(ticket.project.client_user)

        # Assigned Employee.
        recipients.append(ticket.assigned_to)

        create_ticket_notifications(
            recipients=recipients,
            actor=actor,
            title="New Ticket Comment",
            message=(
                f"A new comment was added "
                f"to ticket '{ticket.title}'."
            ),
            notification_type=Notification.NotificationType.COMMENT,
        )

        # Create Audit Log.
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=comment,
            description=(
                f"Added comment to support ticket '{ticket.title}'."
            )
        )

    def perform_update(self, serializer):

        comment = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=comment,
            description=(
                f"Updated comment on support ticket "
                f"'{comment.ticket.title}'."
            )
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted comment from support ticket "
                f"'{instance.ticket.title}'."
            )
        )

        super().perform_destroy(instance)


class TicketAttachmentViewSet(ModelViewSet):

    serializer_class = TicketAttachmentSerializer
    permission_classes = [TicketAttachmentPermission]

    filterset_fields = [
        'ticket',
        'uploaded_by',
        'uploaded_at',
    ]

    search_fields = [
        'ticket__title',
        'uploaded_by__username',
        'file',
    ]

    ordering_fields = [
        'uploaded_at',
    ]

    ordering = ['-uploaded_at']

    def get_queryset(self):

        user = self.request.user

        queryset = TicketAttachment.objects.select_related(
            'ticket',
            'ticket__project',
            'ticket__project__project_manager',
            'ticket__project__client_user',
            'ticket__assigned_to',
            'uploaded_by',
        ).filter(ticket__project__is_archived=False)

        if user.role == User.Role.ADMIN:
            return queryset.order_by('-uploaded_at')

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                ticket__project__project_manager=user
            ).order_by('-uploaded_at')

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                ticket__assigned_to=user
            ).order_by('-uploaded_at')

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                ticket__project__client_user=user
            ).order_by('-uploaded_at')

        return queryset.none()

    @action(detail=True, methods=['get'], url_path='download')
    def download(self, request, pk=None):
        attachment = self.get_object()

        if not attachment.file:
            raise NotFound('Ticket attachment file not found.')

        try:
            file_handle = attachment.file.open('rb')
        except (FileNotFoundError, OSError, ValueError):
            raise NotFound('Ticket attachment file is unavailable.')

        filename = os.path.basename(attachment.file.name)
        response = FileResponse(
            file_handle,
            as_attachment=True,
            filename=filename,
        )
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    @transaction.atomic
    def perform_create(self, serializer):

        attachment = serializer.save(
            uploaded_by=self.request.user
        )

        ticket = attachment.ticket
        actor = self.request.user

        # Active Admins.
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True,
        )

        recipients = list(admins)

        # Project Manager.
        recipients.append(ticket.project.project_manager)

        # Actual Client User.
        recipients.append(ticket.project.client_user)

        # Assigned Employee.
        recipients.append(ticket.assigned_to)

        create_ticket_notifications(
            recipients=recipients,
            actor=actor,
            title="New Ticket Attachment",
            message=(
                f"A new attachment was uploaded "
                f"to ticket '{ticket.title}'."
            ),
            notification_type=Notification.NotificationType.TICKET,
        )

        # Create Audit Log.
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=attachment,
            description=(
                f"Uploaded attachment to support ticket "
                f"'{ticket.title}'."
            )
        )

    def perform_update(self, serializer):

        attachment = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=attachment,
            description=(
                f"Updated attachment on support ticket "
                f"'{attachment.ticket.title}'."
            )
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted attachment from support ticket "
                f"'{instance.ticket.title}'."
            )
        )

        super().perform_destroy(instance)


class TicketPrioritySettingListView(generics.ListAPIView):

    serializer_class = TicketPrioritySettingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        if self.request.user.role != User.Role.ADMIN:
            raise PermissionDenied(
                "Only Admin can view priority settings."
            )

        return TicketPrioritySetting.objects.all()


class TicketPrioritySettingUpdateView(generics.UpdateAPIView):

    serializer_class = TicketPrioritySettingSerializer
    permission_classes = [IsAuthenticated]

    queryset = TicketPrioritySetting.objects.all()

    http_method_names = [
        'patch',
        'put',
        'head',
        'options',
    ]

    def get_object(self):

        if self.request.user.role != User.Role.ADMIN:
            raise PermissionDenied(
                "Only Admin can update priority settings."
            )

        return super().get_object()

    def perform_update(self, serializer):

        setting = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=setting,
            description=(
                f"Updated ticket priority setting "
                f"for '{setting.priority}'."
            )
        )
