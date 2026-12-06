from django.db import transaction

from rest_framework.viewsets import ModelViewSet
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend

from .models import Task, Comment, TaskAttachment, TaskActivity
from .serializers import (
    TaskSerializer,
    CommentSerializer,
    TaskAttachmentSerializer,
    TaskActivitySerializer
)

from .permissions import (
    TaskPermission,
    CommentPermission,
    TaskAttachmentPermission,
    TaskActivityPermission
)

from notifications.models import Notification
from accounts.models import User
from audit_logs.utils import create_audit_log
from core.email_service import send_work_sphere_email


def create_notifications(recipients, actor, title, message, notification_type):
    """
    Create notifications for active users.
    Avoid duplicate notifications and exclude the actor.
    """

    unique_recipients = {
        user.id: user
        for user in recipients
        if user and user.is_active and user != actor
    }

    for recipient in unique_recipients.values():
        Notification.objects.create(
            recipient=recipient,
            actor=actor,
            title=title,
            message=message,
            notification_type=notification_type
        )


def get_task_participants(task):
    """
    Get users related to a task.
    """

    recipients = []

    admins = User.objects.filter(
        role=User.Role.ADMIN,
        is_active=True
    )

    recipients.extend(admins)

    recipients.append(task.project.project_manager)
    recipients.append(task.created_by)
    recipients.append(task.assigned_to)
    recipients.append(task.project.client_user)

    return recipients


def send_task_assigned_email(task, employee):
    """
    Send email when a task is assigned to an employee.
    """

    if not employee or not employee.email or not employee.is_active:
        return False

    return send_work_sphere_email(
        subject=f"New Task Assigned: {task.title}",
        title="New Task Assigned!",
        message=(
            f"A new task '{task.title}' has been assigned to you "
            f"for the project '{task.project.name}'. "
            f"Please log in to WorkSphere to view the task details."
        ),
        recipient_email=employee.email,
        name=employee.first_name or employee.username,
        action_url=None,
        action_text="View Task",
    )


class TaskViewSet(ModelViewSet):

    serializer_class = TaskSerializer
    permission_classes = [TaskPermission]

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    filterset_fields = [
        'project',
        'assigned_to',
        'status',
        'priority',
        'due_date',
    ]

    search_fields = [
        'title',
        'description',
    ]

    ordering_fields = [
        'title',
        'status',
        'priority',
        'due_date',
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        queryset = Task.objects.select_related(
            'project',
            'project__client',
            'project__client_user',
            'project__project_manager',
            'assigned_to',
            'created_by'
        ).order_by('-created_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                project__project_manager=user
            )

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                assigned_to=user
            )

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                project__client_user=user
            )

        return queryset.none()

    def perform_create(self, serializer):

        task = serializer.save(
            created_by=self.request.user
        )

        # Create Task Activity
        TaskActivity.objects.create(
            task=task,
            user=self.request.user,
            action='TASK_CREATED',
            description=f'Task "{task.title}" was created.'
        )

        # Notify and email assigned Employee
        if task.assigned_to:

            Notification.objects.create(
                recipient=task.assigned_to,
                actor=self.request.user,
                title="New Task Assigned",
                message=(
                    f"A new task '{task.title}' "
                    f"has been assigned to you."
                ),
                notification_type=Notification.NotificationType.TASK
            )

            # Send email after database transaction commits
            transaction.on_commit(
                lambda: send_task_assigned_email(
                    task,
                    task.assigned_to
                )
            )

        # Create Audit Log
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=task,
            description=f"Created task '{task.title}'."
        )

    def perform_update(self, serializer):

        task = self.get_object()

        old_values = {
            'status': task.status,
            'priority': task.priority,
            'assigned_to': task.assigned_to,
            'due_date': task.due_date,
        }

        task = serializer.save()

        new_values = {
            'status': task.status,
            'priority': task.priority,
            'assigned_to': task.assigned_to,
            'due_date': task.due_date,
        }

        # Create Task Activity History
        for field in old_values:

            if old_values[field] != new_values[field]:

                TaskActivity.objects.create(
                    task=task,
                    user=self.request.user,
                    action=f'{field.upper()}_CHANGED',
                    description=(
                        f'{field.replace("_", " ").title()} '
                        f'changed from {old_values[field]} '
                        f'to {new_values[field]}.'
                    )
                )

        # Notify and email newly assigned Employee
        old_assigned_to = old_values['assigned_to']
        new_assigned_to = new_values['assigned_to']

        if (
            new_assigned_to
            and new_assigned_to != old_assigned_to
            and new_assigned_to.is_active
        ):

            Notification.objects.create(
                recipient=new_assigned_to,
                actor=self.request.user,
                title="New Task Assigned",
                message=(
                    f"A task '{task.title}' "
                    f"has been assigned to you."
                ),
                notification_type=Notification.NotificationType.TASK
            )

            transaction.on_commit(
                lambda: send_task_assigned_email(
                    task,
                    new_assigned_to
                )
            )

        # Notify when Task Status changes
        if old_values['status'] != new_values['status']:

            recipients = get_task_participants(task)

            create_notifications(
                recipients=recipients,
                actor=self.request.user,
                title="Task Status Updated",
                message=(
                    f"Task '{task.title}' status changed "
                    f"to {task.status}."
                ),
                notification_type=Notification.NotificationType.TASK
            )

        # Create Audit Log
        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=task,
            description=f"Updated task '{task.title}'."
        )

    def perform_destroy(self, instance):

        # Create Audit Log before deleting Task
        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=f"Deleted task '{instance.title}'."
        )

        super().perform_destroy(instance)


class CommentViewSet(ModelViewSet):

    serializer_class = CommentSerializer
    permission_classes = [CommentPermission]

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    filterset_fields = [
        'task',
        'user',
        'created_at',
    ]

    search_fields = [
        'message',
        'task__title',
        'user__username',
    ]

    ordering_fields = [
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        queryset = Comment.objects.select_related(
            'task',
            'task__project',
            'task__project__client_user',
            'task__project__project_manager',
            'task__assigned_to',
            'user'
        ).order_by('-created_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                task__project__project_manager=user
            )

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                task__assigned_to=user
            )

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                task__project__client_user=user
            )

        return queryset.none()

    def perform_create(self, serializer):

        comment = serializer.save(
            user=self.request.user
        )

        task = comment.task

        recipients = get_task_participants(task)

        create_notifications(
            recipients=recipients,
            actor=self.request.user,
            title="New Task Comment",
            message=(
                f"A new comment was added "
                f"to task '{task.title}'."
            ),
            notification_type=Notification.NotificationType.COMMENT
        )

        # Create Audit Log
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=comment,
            description=f"Added comment to task '{task.title}'."
        )

    def perform_update(self, serializer):

        comment = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=comment,
            description=(
                f"Updated comment on task '{comment.task.title}'."
            )
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted comment from task '{instance.task.title}'."
            )
        )

        super().perform_destroy(instance)


class TaskAttachmentViewSet(ModelViewSet):

    serializer_class = TaskAttachmentSerializer
    permission_classes = [TaskAttachmentPermission]

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    filterset_fields = [
        'task',
        'uploaded_by',
        'uploaded_at',
    ]

    search_fields = [
        'task__title',
        'uploaded_by__username',
        'file',
    ]

    ordering_fields = [
        'uploaded_at',
    ]

    ordering = ['-uploaded_at']

    def get_queryset(self):

        user = self.request.user

        queryset = TaskAttachment.objects.select_related(
            'task',
            'task__project',
            'task__project__client_user',
            'task__project__project_manager',
            'task__assigned_to',
            'uploaded_by'
        ).order_by('-uploaded_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                task__project__project_manager=user
            )

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                task__assigned_to=user
            )

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                task__project__client_user=user
            )

        return queryset.none()

    def perform_create(self, serializer):

        attachment = serializer.save(
            uploaded_by=self.request.user
        )

        task = attachment.task

        recipients = get_task_participants(task)

        create_notifications(
            recipients=recipients,
            actor=self.request.user,
            title="New Task Attachment",
            message=(
                f"A new file was uploaded "
                f"to task '{task.title}'."
            ),
            notification_type=Notification.NotificationType.TASK
        )

        # Create Audit Log
        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=attachment,
            description=(
                f"Uploaded attachment to task '{task.title}'."
            )
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted attachment from task '{instance.task.title}'."
            )
        )

        super().perform_destroy(instance)


class TaskActivityViewSet(ModelViewSet):

    serializer_class = TaskActivitySerializer
    permission_classes = [TaskActivityPermission]

    http_method_names = ['get', 'head', 'options']

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    filterset_fields = [
        'task',
        'user',
        'action',
        'created_at',
    ]

    search_fields = [
        'action',
        'description',
        'task__title',
        'user__username',
    ]

    ordering_fields = [
        'created_at',
    ]

    ordering = ['-created_at']

    def get_queryset(self):

        user = self.request.user

        queryset = TaskActivity.objects.select_related(
            'task',
            'task__project',
            'task__project__client_user',
            'task__project__project_manager',
            'task__assigned_to',
            'user'
        ).order_by('-created_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                task__project__project_manager=user
            )

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(
                task__assigned_to=user
            )

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                task__project__client_user=user
            )

        return queryset.none()
