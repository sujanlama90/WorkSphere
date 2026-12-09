from decimal import Decimal

from rest_framework import serializers
from django.utils import timezone

from .models import Project, ProjectRequest
from accounts.models import User


# ======================================================
# PROJECT SERIALIZER
# ======================================================

class ProjectSerializer(serializers.ModelSerializer):

    employees = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.filter(
            role=User.Role.EMPLOYEE,
            is_active=True
        ),
        required=False
    )

    client_user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.CLIENT,
            is_active=True
        ),
        required=False
    )

    client_name = serializers.SerializerMethodField()
    project_manager_name = serializers.SerializerMethodField()
    client_user_name = serializers.SerializerMethodField()
    has_payment_records = serializers.SerializerMethodField()
    has_deliverables = serializers.SerializerMethodField()

    class Meta:
        model = Project

        fields = [
            'id',
            'name',
            'description',
            'project_type',
            'client',
            'client_name',
            'client_user',
            'client_user_name',
            'project_manager',
            'project_manager_name',
            'employees',
            'total_amount',
            'advance_percentage',
            'start_date',
            'deadline',
            'status',
            'priority',
            'is_archived',
            'archived_at',
            'archived_by',
            'has_payment_records',
            'has_deliverables',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'is_archived',
            'archived_at',
            'archived_by',
            'client_user_name',
            'created_at',
            'updated_at',
            'client_name',
            'project_manager_name',
        ]

    # --------------------------------------------------
    # FINANCIAL FIELD PERMISSIONS
    # --------------------------------------------------

    def get_fields(self):

        fields = super().get_fields()

        request = self.context.get('request')

        # Only Admin can modify financial details.
        if (
            not request
            or not request.user.is_authenticated
            or request.user.role != User.Role.ADMIN
        ):
            fields['total_amount'].read_only = True
            fields['advance_percentage'].read_only = True

        return fields

    # --------------------------------------------------
    # FINANCIAL VALIDATION
    # --------------------------------------------------

    def validate_total_amount(self, value):

        if value < 0:
            raise serializers.ValidationError(
                "Project amount cannot be negative."
            )

        return value

    def validate_advance_percentage(self, value):

        if value <= 0 or value > 100:
            raise serializers.ValidationError(
                "Advance percentage must be greater than 0 and at most 100."
            )

        return value

    # --------------------------------------------------
    # DISPLAY METHODS
    # --------------------------------------------------

    def get_has_payment_records(self, obj):
        return obj.payments.exists()

    def get_has_deliverables(self, obj):
        return obj.deliverables.exists()

    def get_client_name(self, obj):

        if obj.client:
            return obj.client.name

        return None

    def get_project_manager_name(self, obj):

        manager = obj.project_manager

        if not manager:
            return None

        full_name = (
            f"{manager.first_name} {manager.last_name}"
        ).strip()

        return full_name or manager.username

    def get_client_user_name(self, obj):

        client_user = obj.client_user

        if not client_user:
            return None

        return client_user.username

    # --------------------------------------------------
    # CLIENT VALIDATION
    # --------------------------------------------------

    def validate_client(self, value):

        if not value.is_active:
            raise serializers.ValidationError(
                "Cannot create a project for an inactive client."
            )

        request = self.context.get('request')

        # Project Manager cannot change Client Company.
        if (
            self.instance
            and request
            and request.user.is_authenticated
            and request.user.role == User.Role.PROJECT_MANAGER
            and value != self.instance.client
        ):
            raise serializers.ValidationError(
                "Project Manager cannot change the Client Company."
            )

        return value

    # --------------------------------------------------
    # PROJECT MANAGER VALIDATION
    # --------------------------------------------------

    def validate_project_manager(self, value):

        if value.role != User.Role.PROJECT_MANAGER:
            raise serializers.ValidationError(
                "Selected user must be a Project Manager."
            )

        if not value.is_active:
            raise serializers.ValidationError(
                "Inactive Project Manager cannot be assigned."
            )

        request = self.context.get('request')

        if (
            request
            and request.user.is_authenticated
            and request.user.role == User.Role.PROJECT_MANAGER
            and value != request.user
        ):
            raise serializers.ValidationError(
                "You can only assign projects to yourself."
            )

        return value

    # --------------------------------------------------
    # DATE VALIDATION
    # --------------------------------------------------

    def validate(self, attrs):

        client = attrs.get(
            'client',
            getattr(self.instance, 'client', None)
        )
        client_user = attrs.get(
            'client_user',
            getattr(self.instance, 'client_user', None)
        )

        # Every manually created project must belong to a specific
        # active Client user. This keeps client-side privacy consistent.
        if self.instance is None and client_user is None:
            raise serializers.ValidationError({
                'client_user': (
                    'Select the Client user who owns this project.'
                )
            })

        if client_user and client and client_user.client_id != client.id:
            raise serializers.ValidationError({
                'client_user': (
                    'Selected Client user must belong to the selected Client company.'
                )
            })

        start_date = attrs.get(
            'start_date',
            getattr(self.instance, 'start_date', None)
        )

        deadline = attrs.get(
            'deadline',
            getattr(self.instance, 'deadline', None)
        )

        if start_date and deadline and deadline < start_date:
            raise serializers.ValidationError({
                'deadline':
                    'Deadline cannot be earlier than start date.'
            })

        return attrs


# ======================================================
# CLIENT PROJECT REQUEST SERIALIZER
# ======================================================

class ProjectRequestSerializer(serializers.ModelSerializer):

    client_name = serializers.CharField(
        source='client.name',
        read_only=True
    )

    requested_by_name = serializers.CharField(
        source='requested_by.username',
        read_only=True
    )

    class Meta:
        model = ProjectRequest

        fields = [
            'id',
            'client',
            'client_name',
            'requested_by',
            'requested_by_name',
            'name',
            'description',
            'project_type',
            'requirements',
            'expected_start_date',
            'expected_deadline',
            'status',
            'admin_feedback',
            'reviewed_by',
            'project',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'client',
            'client_name',
            'requested_by',
            'requested_by_name',
            'status',
            'admin_feedback',
            'reviewed_by',
            'project',
            'created_at',
            'updated_at',
        ]

    def validate(self, attrs):

        start_date = attrs.get('expected_start_date')
        deadline = attrs.get('expected_deadline')

        if start_date and start_date < timezone.localdate():
            raise serializers.ValidationError({
                'expected_start_date':
                    'Expected start date cannot be in the past.'
            })

        if start_date and deadline and deadline < start_date:
            raise serializers.ValidationError({
                'expected_deadline':
                    'Expected deadline cannot be earlier than start date.'
            })

        return attrs

    def create(self, validated_data):

        request = self.context.get('request')
        user = request.user

        if user.role != User.Role.CLIENT:
            raise serializers.ValidationError(
                "Only Client users can submit project requests."
            )

        client = user.client

        if not client:
            raise serializers.ValidationError(
                "Your account is not associated with a client."
            )

        if not client.is_active:
            raise serializers.ValidationError(
                "Your client account is inactive."
            )

        return ProjectRequest.objects.create(
            client=client,
            requested_by=user,
            **validated_data
        )


# ======================================================
# ADMIN PROJECT REQUEST REVIEW SERIALIZER
# ======================================================

class ProjectRequestReviewSerializer(serializers.Serializer):

    status = serializers.ChoiceField(
        choices=ProjectRequest.Status.choices
    )

    admin_feedback = serializers.CharField(
        required=False,
        allow_blank=True
    )

    project_manager = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.PROJECT_MANAGER,
            is_active=True
        ),
        required=False
    )

    total_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False
    )

    advance_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.01"),
        max_value=Decimal("99.99"),
        required=False
    )

    def validate(self, attrs):

        review_status = attrs.get("status")
        feedback = attrs.get("admin_feedback", "").strip()

        allowed_statuses = [
            ProjectRequest.Status.APPROVED,
            ProjectRequest.Status.REJECTED,
            ProjectRequest.Status.NEEDS_INFORMATION,
        ]

        if review_status not in allowed_statuses:
            raise serializers.ValidationError({
                "status": "Invalid review status."
            })

        if review_status in [
            ProjectRequest.Status.REJECTED,
            ProjectRequest.Status.NEEDS_INFORMATION,
        ] and not feedback:
            raise serializers.ValidationError({
                "admin_feedback":
                    "Feedback is required for rejection or more information."
            })

        if review_status == ProjectRequest.Status.APPROVED:
            required_fields = [
                "project_manager",
                "total_amount",
                "advance_percentage",
            ]

            missing_fields = [
                field for field in required_fields
                if field not in attrs
            ]

            if missing_fields:
                raise serializers.ValidationError({
                    field: "This field is required when approving a project."
                    for field in missing_fields
                })

        return attrs
