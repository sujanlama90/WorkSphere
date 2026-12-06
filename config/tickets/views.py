from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from rest_framework.viewsets import ModelViewSet
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from .models import (
    Ticket,
    TicketComment,
    TicketAttachment,
    TicketPrioritySetting
)

from accounts.models import User

from .serializers import (
    TicketSerializer,
    TicketCommentSerializer,
    TicketAttachmentSerializer,
    TicketPrioritySettingSerializer
)

from .permissions import (
    TicketPermission,
    TicketCommentPermission,
    TicketAttachmentPermission
)

from notifications.models import Notification
from core.email_service import send_work_sphere_email


def send_ticket_update_email(ticket, client_user):
    """
    Send ticket status update email to the ticket creator.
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

        # Admin can see all tickets
        if user.role == 'ADMIN':
            return Ticket.objects.all().order_by('-created_at')

        # Project Manager can see own project tickets
        if user.role == 'PROJECT_MANAGER':
            return Ticket.objects.filter(
                project__project_manager=user
            ).order_by('-created_at')

        # Employee can see assigned tickets
        if user.role == 'EMPLOYEE':
            return Ticket.objects.filter(
                assigned_to=user
            ).order_by('-created_at')

        # Client can see only their own project tickets
        if user.role == 'CLIENT':
            return Ticket.objects.filter(
                project__client_user=user
            ).order_by('-created_at')

        return Ticket.objects.none()

    def perform_create(self, serializer):

        ticket = serializer.save(
            created_by=self.request.user
        )

        # Notify all active Admins except the actor
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True
        ).exclude(
            id=self.request.user.id
        )

        for admin in admins:
            Notification.objects.create(
                recipient=admin,
                actor=self.request.user,
                title="New Support Ticket",
                message=f"A new ticket '{ticket.title}' has been created.",
                notification_type=Notification.NotificationType.TICKET
            )

        # Notify Project Manager except the actor
        project_manager = ticket.project.project_manager

        if (
            project_manager.is_active
            and project_manager != self.request.user
        ):
            Notification.objects.create(
                recipient=project_manager,
                actor=self.request.user,
                title="New Support Ticket",
                message=f"A new ticket '{ticket.title}' has been created.",
                notification_type=Notification.NotificationType.TICKET
            )

    def perform_update(self, serializer):

        old_ticket = self.get_object()

        old_assigned_to = old_ticket.assigned_to
        old_status = old_ticket.status
        old_priority = old_ticket.priority

        # Check whether priority has changed
        new_priority = serializer.validated_data.get(
            'priority',
            old_priority
        )

        # If priority changes, calculate a new deadline
        if new_priority != old_priority:

            try:
                priority_setting = TicketPrioritySetting.objects.get(
                    priority=new_priority
                )

            except TicketPrioritySetting.DoesNotExist:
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

        new_assigned_to = ticket.assigned_to
        new_status = ticket.status

        # 1. Notify Employee when a new ticket is assigned
        if (
            new_assigned_to
            and new_assigned_to != old_assigned_to
        ):
            Notification.objects.create(
                recipient=new_assigned_to,
                actor=self.request.user,
                title="New Ticket Assigned",
                message=f"A ticket '{ticket.title}' has been assigned to you.",
                notification_type=Notification.NotificationType.TICKET
            )

        # 2. Notify Client and Project Manager when status changes
        if new_status != old_status:

            client_user = ticket.created_by

            if client_user.is_active:
                Notification.objects.create(
                    recipient=client_user,
                    actor=self.request.user,
                    title="Ticket Status Updated",
                    message=(
                        f"Your ticket '{ticket.title}' "
                        f"status changed to {new_status}."
                    ),
                    notification_type=Notification.NotificationType.TICKET
                )

                # Send email to ticket creator after transaction commits
                transaction.on_commit(
                    lambda: send_ticket_update_email(
                        ticket,
                        client_user
                    )
                )

            project_manager = ticket.project.project_manager

            if (
                project_manager.is_active
                and project_manager != self.request.user
            ):
                Notification.objects.create(
                    recipient=project_manager,
                    actor=self.request.user,
                    title="Ticket Status Updated",
                    message=(
                        f"Ticket '{ticket.title}' "
                        f"status changed to {new_status}."
                    ),
                    notification_type=Notification.NotificationType.TICKET
                )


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

        # Admin can see all comments
        if user.role == 'ADMIN':
            return TicketComment.objects.all().order_by('-created_at')

        # Project Manager can see own project comments
        if user.role == 'PROJECT_MANAGER':
            return TicketComment.objects.filter(
                ticket__project__project_manager=user
            ).order_by('-created_at')

        # Employee can see assigned ticket comments
        if user.role == 'EMPLOYEE':
            return TicketComment.objects.filter(
                ticket__assigned_to=user
            ).order_by('-created_at')

        # Client can see only own project comments
        if user.role == 'CLIENT':
            return TicketComment.objects.filter(
                ticket__project__client_user=user
            ).order_by('-created_at')

        return TicketComment.objects.none()

    def perform_create(self, serializer):

        comment = serializer.save(
            user=self.request.user
        )

        ticket = comment.ticket

        # Collect all active Admins
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True
        )

        recipients = list(admins)

        # Add Project Manager
        project_manager = ticket.project.project_manager

        if project_manager.is_active:
            recipients.append(project_manager)

        # Add Ticket Creator
        client_user = ticket.created_by

        if client_user.is_active:
            recipients.append(client_user)

        # Add assigned Employee
        if (
            ticket.assigned_to
            and ticket.assigned_to.is_active
        ):
            recipients.append(ticket.assigned_to)

        # Remove duplicate users and exclude comment author
        unique_recipients = {
            user.id: user for user in recipients
            if user != self.request.user
        }

        # Create notifications
        for recipient in unique_recipients.values():

            Notification.objects.create(
                recipient=recipient,
                actor=self.request.user,
                title="New Ticket Comment",
                message=f"A new comment was added to ticket '{ticket.title}'.",
                notification_type=Notification.NotificationType.COMMENT
            )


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

        # Admin can see all attachments
        if user.role == 'ADMIN':
            return TicketAttachment.objects.all().order_by(
                '-uploaded_at'
            )

        # Project Manager can see own project attachments
        if user.role == 'PROJECT_MANAGER':
            return TicketAttachment.objects.filter(
                ticket__project__project_manager=user
            ).order_by('-uploaded_at')

        # Employee can see assigned ticket attachments
        if user.role == 'EMPLOYEE':
            return TicketAttachment.objects.filter(
                ticket__assigned_to=user
            ).order_by('-uploaded_at')

        # Client can see own project attachments
        if user.role == 'CLIENT':
            return TicketAttachment.objects.filter(
                ticket__project__client_user=user
            ).order_by('-uploaded_at')

        return TicketAttachment.objects.none()

    def perform_create(self, serializer):

        attachment = serializer.save(
            uploaded_by=self.request.user
        )

        ticket = attachment.ticket
        actor = self.request.user

        recipients = []

        # 1. Active Admins
        admins = User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True
        )
        recipients.extend(admins)

        # 2. Project Manager
        project_manager = ticket.project.project_manager

        if project_manager and project_manager.is_active:
            recipients.append(project_manager)

        # 3. Client
        client_user = ticket.project.client_user

        if client_user and client_user.is_active:
            recipients.append(client_user)

        # 4. Assigned Employee
        assigned_employee = ticket.assigned_to

        if assigned_employee and assigned_employee.is_active:
            recipients.append(assigned_employee)

        # 5. Remove duplicates and exclude uploader
        unique_recipients = {
            user.id: user
            for user in recipients
            if user != actor
        }

        # 6. Create notifications
        for recipient in unique_recipients.values():

            Notification.objects.create(
                recipient=recipient,
                actor=actor,
                title="New Ticket Attachment",
                message=(
                    f"A new attachment was uploaded "
                    f"to ticket '{ticket.title}'."
                ),
                notification_type=Notification.NotificationType.TICKET
            )


class TicketPrioritySettingListView(generics.ListAPIView):

    serializer_class = TicketPrioritySettingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        if self.request.user.role != 'ADMIN':
            raise PermissionDenied(
                "Only Admin can view priority settings."
            )

        return TicketPrioritySetting.objects.all()


class TicketPrioritySettingUpdateView(generics.UpdateAPIView):

    serializer_class = TicketPrioritySettingSerializer
    permission_classes = [IsAuthenticated]

    queryset = TicketPrioritySetting.objects.all()

    http_method_names = ['patch', 'put', 'head', 'options']

    def get_object(self):

        if self.request.user.role != 'ADMIN':
            raise PermissionDenied(
                "Only Admin can update priority settings."
            )

        return super().get_object()
