
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from rest_framework.viewsets import ModelViewSet
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError

from django_filters.rest_framework import DjangoFilterBackend

from .models import Project, ProjectRequest
from .serializers import (
    ProjectSerializer,
    ProjectRequestSerializer,
    ProjectRequestReviewSerializer,
)

from .permissions import ProjectPermission, ProjectRequestPermission

from accounts.models import User
from notifications.models import Notification
from audit_logs.utils import create_audit_log
from core.email_service import send_work_sphere_email

from payments.models import Payment


# --------------------------------------------------
# PROJECT VIEWSET
# --------------------------------------------------

class ProjectViewSet(ModelViewSet):

    serializer_class = ProjectSerializer
    permission_classes = [ProjectPermission]

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    filterset_fields = [
        'client',
        'client_user',
        'project_type',
        'project_manager',
        'employees',
        'status',
        'priority',
    ]

    search_fields = [
        'name',
        'description',
    ]

    ordering_fields = [
        'name',
        'status',
        'priority',
        'start_date',
        'deadline',
        'created_at',
        'updated_at',
    ]

    ordering = ['-created_at']

    # --------------------------------------------------
    # QUERYSET
    # --------------------------------------------------

    def get_queryset(self):

        user = self.request.user

        queryset = Project.objects.select_related(
            'client',
            'client_user',
            'project_manager',
        ).prefetch_related(
            'employees'
        ).order_by('-created_at')

        # Archived projects are available only through the Admin archive
        # endpoint and the Admin restore action. All normal project lists
        # expose active projects only.
        if self.action in ["archived", "restore"]:
            if user.role == User.Role.ADMIN:
                return queryset.filter(is_archived=True)
            return Project.objects.none()

        queryset = queryset.filter(is_archived=False)

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(project_manager=user)

        if user.role == User.Role.EMPLOYEE:
            return queryset.filter(employees=user)

        if user.role == User.Role.CLIENT:
            return queryset.filter(client_user=user)

        return Project.objects.none()

    # --------------------------------------------------
    # CREATE PROJECT
    # --------------------------------------------------

    def perform_create(self, serializer):

        project = serializer.save()

        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=project,
            description=f"Created project '{project.name}'."
        )

        recipients = [project.project_manager]

        employees = project.employees.filter(is_active=True)
        recipients.extend(employees)

        unique_recipients = {
            user.id: user
            for user in recipients
            if user.is_active and user != self.request.user
        }

        for recipient in unique_recipients.values():

            Notification.objects.create(
                recipient=recipient,
                actor=self.request.user,
                title="New Project Assigned",
                message=(
                    f"You have been assigned to project "
                    f"'{project.name}'."
                ),
                notification_type=Notification.NotificationType.PROJECT
            )

        # Email to Project Manager
        manager = project.project_manager

        if manager and manager.is_active and manager.email:

            transaction.on_commit(
                lambda: send_work_sphere_email(
                    subject="New Project Assigned - WorkSphere",
                    title="New Project Assigned",
                    message=(
                        f"You have been assigned as Project Manager "
                        f"for the project '{project.name}'."
                    ),
                    recipient_email=manager.email,
                    name=manager.first_name or manager.username,
                )
            )

        # Email to Client User
        client_user = project.client_user

        if client_user and client_user.is_active and client_user.email:

            transaction.on_commit(
                lambda: send_work_sphere_email(
                    subject="Your Project Has Been Assigned - WorkSphere",
                    title="Your Project Has Been Assigned",
                    message=(
                        f"Your project '{project.name}' has been created "
                        f"and assigned to a Project Manager."
                    ),
                    recipient_email=client_user.email,
                    name=client_user.first_name or client_user.username,
                )
            )

    # --------------------------------------------------
    # UPDATE PROJECT
    # --------------------------------------------------

    def perform_update(self, serializer):

        project = serializer.instance

        old_status = project.status

        # Get the requested new status.
        new_status = serializer.validated_data.get(
            'status',
            old_status
        )

        # --------------------------------------------------
        # PAYMENT VERIFICATION BEFORE PROJECT START
        # --------------------------------------------------

        if (
            old_status != Project.Status.IN_PROGRESS
            and new_status == Project.Status.IN_PROGRESS
        ):

            has_verified_payment = Payment.objects.filter(
                project=project,
                status=Payment.PaymentStatus.PAID,
                payment_type__in=[
                    Payment.PaymentType.ADVANCE,
                    Payment.PaymentType.FULL,
                ]
            ).exists()

            if not has_verified_payment:

                raise ValidationError({
                    "status": (
                        "Project cannot be started. "
                        "Client must complete and verify Advance "
                        "or Full Payment first."
                    )
                })

        # --------------------------------------------------
        # PAYMENT VERIFICATION BEFORE PROJECT COMPLETION
        # --------------------------------------------------

        if (
            old_status != Project.Status.COMPLETED
            and new_status == Project.Status.COMPLETED
        ):

            has_verified_payment = Payment.objects.filter(
                project=project,
                status=Payment.PaymentStatus.PAID,
                payment_type__in=[
                    Payment.PaymentType.ADVANCE,
                    Payment.PaymentType.FULL,
                ]
            ).exists()

            if not has_verified_payment:
                raise ValidationError({
                    "status": (
                        "Project cannot be completed because no "
                        "verified Advance or Full Payment has been "
                        "received from the client."
                    )
                })

        # Save employee IDs before updating the project.
        old_employee_ids = set(
            project.employees.values_list('id', flat=True)
        )

        project = serializer.save()

        create_audit_log(
            request=self.request,
            action='UPDATE',
            instance=project,
            description=f"Updated project '{project.name}'."
        )

        # Find employees who are newly assigned to this project.
        newly_assigned_employees = project.employees.filter(
            is_active=True
        ).exclude(
            id__in=old_employee_ids
        )

        # Notify newly assigned employees only.
        for employee in newly_assigned_employees:

            Notification.objects.create(
                recipient=employee,
                actor=self.request.user,
                title="New Project Assigned",
                message=(
                    f"You have been assigned to project "
                    f"'{project.name}'."
                ),
                notification_type=Notification.NotificationType.PROJECT
            )

            # Email to newly assigned Employee.
            if employee.email:

                employee_name = (
                    employee.first_name or employee.username
                )

                transaction.on_commit(
                    lambda email=employee.email,
                    name=employee_name,
                    project_name=project.name: send_work_sphere_email(
                        subject="New Project Assigned - WorkSphere",
                        title="New Project Assigned",
                        message=(
                            f"You have been assigned to project "
                            f"'{project_name}'. Please check your "
                            f"WorkSphere dashboard for project details."
                        ),
                        recipient_email=email,
                        name=name,
                    )
                )

        # --------------------------------------------------
        # PROJECT COMPLETION NOTIFICATION
        # --------------------------------------------------

        if (
            old_status != Project.Status.COMPLETED
            and project.status == Project.Status.COMPLETED
        ):

            client_user = project.client_user

            if client_user and client_user.is_active:

                Notification.objects.create(
                    recipient=client_user,
                    actor=self.request.user,
                    title="Project Completed",
                    message=(
                        f"Your project '{project.name}' "
                        f"has been completed successfully."
                    ),
                    notification_type=Notification.NotificationType.PROJECT
                )

                if client_user.email:

                    transaction.on_commit(
                        lambda: send_work_sphere_email(
                            subject="Project Completed - WorkSphere",
                            title="Your Project Has Been Completed!",
                            message=(
                                f"We are pleased to inform you that your "
                                f"project '{project.name}' has been "
                                f"completed successfully."
                            ),
                            recipient_email=client_user.email,
                            name=(
                                client_user.first_name
                                or client_user.username
                            ),
                        )
                    )

    # --------------------------------------------------
    # DELETE PROJECT
    # --------------------------------------------------

    @transaction.atomic
    def perform_destroy(self, instance):
        # Payment rows are financial records and must never be cascaded away.
        if Payment.objects.filter(project=instance).exists():
            raise ValidationError({
                "detail": (
                    "This project has payment records and cannot be permanently "
                    "deleted. Archive the project instead."
                )
            })

        locked_instance = Project.objects.select_for_update().get(
            pk=instance.pk
        )
        if Payment.objects.filter(project=locked_instance).exists():
            raise ValidationError({
                "detail": (
                    "This project has payment records and cannot be permanently "
                    "deleted. Archive the project instead."
                )
            })

        # Write the audit entry before deletion. The atomic transaction rolls
        # it back automatically if a protected related record blocks deletion.
        create_audit_log(
            request=self.request,
            action='DELETE',
            instance=locked_instance,
            description=f"Permanently deleted project '{locked_instance.name}'."
        )

        try:
            super().perform_destroy(locked_instance)
        except ProtectedError:
            raise ValidationError({
                "detail": (
                    "This project has protected delivery records and cannot be "
                    "permanently deleted. Archive it instead."
                )
            })

    # --------------------------------------------------
    # ARCHIVED PROJECTS (ADMIN ONLY)
    # --------------------------------------------------

    @action(detail=False, methods=['get'], url_path='archived')
    def archived(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='archive')
    @transaction.atomic
    def archive(self, request, pk=None):
        project = self.get_object()
        project = Project.objects.select_for_update().get(pk=project.pk)

        if (
            not Payment.objects.filter(project=project).exists()
            and not project.deliverables.exists()
        ):
            return Response(
                {
                    "detail": (
                        "This project has no payment or protected delivery records. "
                        "Use permanent Delete instead of Archive."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        project.is_archived = True
        project.archived_at = timezone.now()
        project.archived_by = request.user
        project.save(update_fields=[
            "is_archived", "archived_at", "archived_by", "updated_at"
        ])

        create_audit_log(
            request=request,
            action="UPDATE",
            instance=project,
            description=f"Archived project '{project.name}'."
        )

        recipients = [project.project_manager, project.client_user]
        recipients.extend(project.employees.filter(is_active=True))
        unique_recipients = {
            user.id: user for user in recipients
            if user and user.is_active and user != request.user
        }
        for recipient in unique_recipients.values():
            Notification.objects.create(
                recipient=recipient,
                actor=request.user,
                title="Project Archived",
                message=(
                    f"Project '{project.name}' has been archived by an Admin. "
                    "It is no longer available for active project work."
                ),
                notification_type=Notification.NotificationType.PROJECT
            )

        return Response({
            "detail": "Project archived successfully.",
            "project": self.get_serializer(project).data
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='restore')
    @transaction.atomic
    def restore(self, request, pk=None):
        project = self.get_object()
        project.is_archived = False
        project.archived_at = None
        project.archived_by = None
        project.save(update_fields=[
            "is_archived", "archived_at", "archived_by", "updated_at"
        ])

        create_audit_log(
            request=request,
            action="UPDATE",
            instance=project,
            description=f"Restored archived project '{project.name}'."
        )

        recipients = [project.project_manager, project.client_user]
        recipients.extend(project.employees.filter(is_active=True))
        unique_recipients = {
            user.id: user for user in recipients
            if user and user.is_active and user != request.user
        }
        for recipient in unique_recipients.values():
            Notification.objects.create(
                recipient=recipient,
                actor=request.user,
                title="Project Restored",
                message=(
                    f"Project '{project.name}' has been restored and is "
                    "available for active work again."
                ),
                notification_type=Notification.NotificationType.PROJECT
            )

        return Response({
            "detail": "Project restored successfully.",
            "project": self.get_serializer(project).data
        }, status=status.HTTP_200_OK)


# --------------------------------------------------
# PROJECT REQUEST VIEWSET
# --------------------------------------------------

class ProjectRequestViewSet(ModelViewSet):

    permission_classes = [ProjectRequestPermission]
    serializer_class = ProjectRequestSerializer

    http_method_names = ['get', 'post', 'head', 'options']

    def get_serializer_class(self):

        if self.action == 'review':
            return ProjectRequestReviewSerializer

        return ProjectRequestSerializer

    # --------------------------------------------------
    # QUERYSET
    # --------------------------------------------------

    def get_queryset(self):

        user = self.request.user

        queryset = ProjectRequest.objects.select_related(
            'client',
            'requested_by',
            'reviewed_by',
            'project',
        ).order_by('-created_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.CLIENT and user.client:
            return queryset.filter(requested_by=user)

        return ProjectRequest.objects.none()

    # --------------------------------------------------
    # CREATE PROJECT REQUEST
    # --------------------------------------------------

    def perform_create(self, serializer):

        project_request = serializer.save()

        create_audit_log(
            request=self.request,
            action='CREATE',
            instance=project_request,
            description=(
                f"Submitted project request "
                f"'{project_request.name}'."
            )
        )

    # --------------------------------------------------
    # ADMIN REVIEW PROJECT REQUEST
    # --------------------------------------------------

    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):

        project_request = self.get_object()

        # Already reviewed requests cannot be reviewed again.
        if project_request.status not in [
            ProjectRequest.Status.PENDING,
            ProjectRequest.Status.NEEDS_INFORMATION,
        ]:

            return Response(
                {"detail": "This request has already been reviewed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        review_serializer = ProjectRequestReviewSerializer(
            data=request.data
        )

        review_serializer.is_valid(raise_exception=True)

        validated_data = review_serializer.validated_data
        new_status = validated_data["status"]
        feedback = validated_data.get("admin_feedback", "").strip()

        manager = None
        manager_email_message = ""

        with transaction.atomic():

            # APPROVE REQUEST AND CREATE PROJECT
            if new_status == ProjectRequest.Status.APPROVED:

                manager = validated_data["project_manager"]

                # Project starts in PLANNING.
                # Pricing is set by Admin during approval.
                # No payment is required to create the project.
                project = Project.objects.create(
                    name=project_request.name,
                    description=project_request.description,
                    project_type=project_request.project_type,
                    client=project_request.client,
                    client_user=project_request.requested_by,
                    project_manager=manager,
                    start_date=project_request.expected_start_date,
                    deadline=project_request.expected_deadline,
                    total_amount=validated_data["total_amount"],
                    advance_percentage=validated_data["advance_percentage"],
                    status=Project.Status.PLANNING,
                )

                project_request.project = project

                # Notify assigned Project Manager.
                Notification.objects.create(
                    recipient=manager,
                    actor=request.user,
                    title="New Project Assigned",
                    message=(
                        f"You have been assigned to project "
                        f"'{project.name}'."
                    ),
                    notification_type=Notification.NotificationType.PROJECT
                )

                manager_email_message = (
                    f"You have been assigned as Project Manager "
                    f"for the project '{project.name}'."
                )

                create_audit_log(
                    request=request,
                    action='CREATE',
                    instance=project,
                    description=(
                        f"Created project '{project.name}' "
                        f"from request #{project_request.id}."
                    )
                )

            # SAVE REVIEW DECISION
            project_request.status = new_status
            project_request.admin_feedback = feedback
            project_request.reviewed_by = request.user

            project_request.save()

            create_audit_log(
                request=request,
                action='UPDATE',
                instance=project_request,
                description=(
                    f"Reviewed project request "
                    f"'{project_request.name}' "
                    f"with status '{new_status}'."
                )
            )

            # Notify the Client User who submitted the request.
            client_users = User.objects.filter(
                id=project_request.requested_by_id,
                role=User.Role.CLIENT,
                is_active=True
            )

            if new_status == ProjectRequest.Status.APPROVED:

                title = "Project Request Approved"

                message = (
                    f"Your project request '{project_request.name}' "
                    f"has been approved. Your project has been created."
                )

                email_subject = "Project Request Approved - WorkSphere"
                email_title = "Your Project Request Has Been Approved!"
                email_message = message

            elif new_status == ProjectRequest.Status.REJECTED:

                title = "Project Request Rejected"

                message = (
                    f"Your project request '{project_request.name}' "
                    f"was rejected. Admin feedback: {feedback}"
                )

                email_subject = "Project Request Rejected - WorkSphere"
                email_title = "Project Request Rejected"
                email_message = message

            else:

                title = "More Information Required"

                message = (
                    f"Admin needs more information about your project "
                    f"request '{project_request.name}'. "
                    f"Feedback: {feedback}"
                )

                email_subject = (
                    "Additional Information Required - WorkSphere"
                )

                email_title = "More Information Required"
                email_message = message

            for client_user in client_users:

                Notification.objects.create(
                    recipient=client_user,
                    actor=request.user,
                    title=title,
                    message=message,
                    notification_type=Notification.NotificationType.PROJECT
                )

        # Send emails after successful database transaction.
        client_user = project_request.requested_by

        if (
            client_user
            and client_user.is_active
            and client_user.email
        ):

            transaction.on_commit(
                lambda: send_work_sphere_email(
                    subject=email_subject,
                    title=email_title,
                    message=email_message,
                    recipient_email=client_user.email,
                    name=(
                        client_user.first_name
                        or client_user.username
                    ),
                )
            )

        # Project assignment email to Project Manager.
        if (
            new_status == ProjectRequest.Status.APPROVED
            and manager
            and manager.is_active
            and manager.email
        ):

            transaction.on_commit(
                lambda: send_work_sphere_email(
                    subject="New Project Assigned - WorkSphere",
                    title="New Project Assigned",
                    message=manager_email_message,
                    recipient_email=manager.email,
                    name=manager.first_name or manager.username,
                )
            )

        return Response(
            {
                "message": "Project request reviewed successfully.",
                "request": ProjectRequestSerializer(
                    project_request
                ).data,
            },
            status=status.HTTP_200_OK
        )

    # --------------------------------------------------
    # CLIENT CANCEL PROJECT REQUEST
    # --------------------------------------------------

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):

        if request.user.role != User.Role.CLIENT:
            return Response(
                {"detail": "Only clients can cancel their own project requests."},
                status=status.HTTP_403_FORBIDDEN
            )

        project_request = self.get_object()

        if project_request.status not in [
            ProjectRequest.Status.PENDING,
            ProjectRequest.Status.NEEDS_INFORMATION,
        ]:
            return Response(
                {
                    "detail": (
                        "Only pending or information-requested project "
                        "requests can be cancelled."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            project_request.status = ProjectRequest.Status.CANCELLED
            project_request.save(update_fields=["status", "updated_at"])

            create_audit_log(
                request=request,
                action='UPDATE',
                instance=project_request,
                description=(
                    f"Client cancelled project request "
                    f"'{project_request.name}'."
                )
            )

            # Notify all active Admin users about the cancellation.
            admins = User.objects.filter(
                role=User.Role.ADMIN,
                is_active=True
            )
            for admin in admins:
                Notification.objects.create(
                    recipient=admin,
                    actor=request.user,
                    title="Project Request Cancelled",
                    message=(
                        f"Client {request.user.username} cancelled "
                        f"project request '{project_request.name}'."
                    ),
                    notification_type=Notification.NotificationType.PROJECT
                )

            # Send an in-app confirmation to the client.
            if request.user.is_active:
                Notification.objects.create(
                    recipient=request.user,
                    actor=request.user,
                    title="Project Request Cancelled",
                    message=(
                        f"Your project request '{project_request.name}' "
                        f"has been cancelled successfully."
                    ),
                    notification_type=Notification.NotificationType.PROJECT
                )

        return Response(
            {
                "message": "Project request cancelled successfully.",
                "request": ProjectRequestSerializer(
                    project_request,
                    context=self.get_serializer_context()
                ).data,
            },
            status=status.HTTP_200_OK
        )

    # --------------------------------------------------
    # CLIENT RESUBMIT ADDITIONAL INFORMATION
    # --------------------------------------------------

    @action(detail=True, methods=['post'], url_path='resubmit')
    def resubmit(self, request, pk=None):

        if request.user.role != User.Role.CLIENT:

            return Response(
                {"detail": "Only clients can resubmit requests."},
                status=status.HTTP_403_FORBIDDEN
            )

        project_request = self.get_object()

        if project_request.status != ProjectRequest.Status.NEEDS_INFORMATION:

            return Response(
                {
                    "detail":
                    "Only requests requiring more information can be resubmitted."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        additional_information = request.data.get(
            'additional_information', ''
        ).strip()

        if not additional_information:

            return Response(
                {
                    "additional_information":
                    "Please provide the requested information."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            # Preserve previous requirements.
            project_request.requirements = (
                f"{project_request.requirements}\n\n"
                f"Additional Information:\n{additional_information}"
            ).strip()

            project_request.status = ProjectRequest.Status.PENDING
            project_request.admin_feedback = ""
            project_request.reviewed_by = None

            project_request.save()

            # Notify all active Admin users.
            admins = User.objects.filter(
                role=User.Role.ADMIN,
                is_active=True
            )

            for admin in admins:

                Notification.objects.create(
                    recipient=admin,
                    actor=request.user,
                    title="Project Request Updated",
                    message=(
                        f"Client has provided additional information "
                        f"for project request '{project_request.name}'."
                    ),
                    notification_type=Notification.NotificationType.PROJECT
                )

            create_audit_log(
                request=request,
                action='UPDATE',
                instance=project_request,
                description=(
                    f"Client resubmitted project request "
                    f"'{project_request.name}' with additional information."
                )
            )

        return Response(
            {
                "message": "Additional information submitted successfully.",
                "request": ProjectRequestSerializer(
                    project_request
                ).data
            },
            status=status.HTTP_200_OK
        )
