from django.db.models import F, Q, Sum
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.viewsets import ModelViewSet

from accounts.models import User
from audit_logs.utils import create_audit_log
from notifications.models import Notification
from payments.models import Payment

from .models import Project, ProjectDeliverable


def project_is_fully_paid(project):
    paid_total = (
        Payment.objects.filter(
            project=project,
            status=Payment.PaymentStatus.PAID
        ).aggregate(total=Sum('amount'))['total']
        or 0
    )

    return (
        project.status == Project.Status.COMPLETED
        and project.total_amount > 0
        and paid_total >= project.total_amount
    )


class ProjectDeliverablePermission(BasePermission):

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.role == User.Role.ADMIN:
            return True

        if user.role == User.Role.PROJECT_MANAGER:
            return view.action in [
                'list',
                'retrieve',
                'create',
                'update',
                'partial_update',
                'destroy',
            ]

        if user.role == User.Role.CLIENT:
            return view.action in ['list', 'retrieve']

        return False

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == User.Role.ADMIN:
            return True

        if user.role == User.Role.PROJECT_MANAGER:
            return obj.project.project_manager_id == user.id

        if user.role == User.Role.CLIENT:
            return (
                request.method in SAFE_METHODS
                and obj.project.client_user_id == user.id
                and project_is_fully_paid(obj.project)
            )

        return False


class ProjectDeliverableSerializer(serializers.ModelSerializer):

    uploaded_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = ProjectDeliverable
        fields = [
            'id',
            'project',
            'title',
            'description',
            'file',
            'uploaded_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'uploaded_by',
            'created_at',
            'updated_at',
        ]

    def validate_project(self, value):
        if self.instance and value != self.instance.project:
            raise serializers.ValidationError(
                'You cannot move a deliverable to another project.'
            )

        return value

    def validate_title(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                'Deliverable title cannot be empty.'
            )

        return value


class ProjectDeliverableViewSet(ModelViewSet):

    serializer_class = ProjectDeliverableSerializer
    permission_classes = [ProjectDeliverablePermission]

    def get_queryset(self):

        user = self.request.user

        queryset = ProjectDeliverable.objects.select_related(
            'project',
            'project__client_user',
            'project__project_manager',
            'uploaded_by',
        ).annotate(
            paid_total=Sum(
                'project__payments__amount',
                filter=Q(
                    project__payments__status=Payment.PaymentStatus.PAID
                )
            )
        ).order_by('-created_at', '-pk')

        if user.role == User.Role.ADMIN:
            return queryset

        fully_paid = queryset.filter(
            project__status='COMPLETED',
            project__total_amount__gt=0,
            paid_total__gte=F('project__total_amount')
        )

        if user.role == User.Role.PROJECT_MANAGER:
            return fully_paid.filter(
                project__project_manager=user
            )

        if user.role == User.Role.CLIENT:
            return fully_paid.filter(
                project__client_user=user
            )

        return ProjectDeliverable.objects.none()

    def perform_create(self, serializer):

        project = serializer.validated_data['project']

        if (
            self.request.user.role == User.Role.PROJECT_MANAGER
            and project.project_manager_id != self.request.user.id
        ):
            raise PermissionDenied(
                'You can upload deliverables only to your own projects.'
            )

        if not project_is_fully_paid(project):
            raise ValidationError({
                'project': (
                    'Deliverables can be uploaded only after '
                    'the project is fully paid.'
                )
            })

        deliverable = serializer.save(
            uploaded_by=self.request.user
        )

        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=deliverable,
            description=(
                f"Uploaded deliverable '{deliverable.title}' "
                f"for project '{project.name}'."
            )
        )

        client_user = project.client_user

        if client_user and client_user.is_active:
            Notification.objects.create(
                recipient=client_user,
                actor=self.request.user,
                title='Project Deliverable Available',
                message=(
                    f"A new deliverable '{deliverable.title}' "
                    f"is available for your project '{project.name}'."
                ),
                notification_type=Notification.NotificationType.PROJECT
            )

    def perform_update(self, serializer):

        deliverable = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=deliverable,
            description=(
                f"Updated deliverable '{deliverable.title}'."
            )
        )

    def perform_destroy(self, instance):

        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=instance,
            description=(
                f"Deleted deliverable '{instance.title}'."
            )
        )

        super().perform_destroy(instance)
