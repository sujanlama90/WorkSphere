from decimal import Decimal

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

from clients.models import Client
from accounts.models import User
from .storage import private_deliverable_storage


class ProjectType(models.TextChoices):
    WEB = 'WEB', 'Website'
    MOBILE = 'MOBILE', 'Mobile Application'
    API = 'API', 'REST API'
    GAME = 'GAME', 'Game Development'
    DESKTOP = 'DESKTOP', 'Desktop Application'
    OTHER = 'OTHER', 'Other'


class Project(models.Model):

    class Status(models.TextChoices):
        PLANNING = 'PLANNING', 'Planning'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        ON_HOLD = 'ON_HOLD', 'On Hold'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class Priority(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        URGENT = 'URGENT', 'Urgent'

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    project_type = models.CharField(
        max_length=20,
        choices=ProjectType.choices,
        default=ProjectType.OTHER
    )

    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name='projects'
    )

    client_user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='client_projects',
        limit_choices_to={'role': 'CLIENT'}
    )

    project_manager = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='managed_projects',
        limit_choices_to={'role': 'PROJECT_MANAGER'}
    )

    employees = models.ManyToManyField(
        User,
        blank=True,
        related_name='assigned_projects',
        limit_choices_to={'role': 'EMPLOYEE'}
    )

    start_date = models.DateField()
    deadline = models.DateField()

    # Project Payment Details

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[
            MinValueValidator(Decimal('0.00'))
        ]
    )

    advance_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('30.00'),
        validators=[
            MinValueValidator(Decimal('0.00')),
            MaxValueValidator(Decimal('100.00'))
        ]
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNING
    )

    priority = models.CharField(
        max_length=10,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )

    # Archived projects remain in the database so financial and delivery
    # history is preserved. Only Admins can archive or restore projects.
    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='archived_projects'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class ProjectRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        NEEDS_INFORMATION = 'NEEDS_INFORMATION', 'Needs Information'
        CANCELLED = 'CANCELLED', 'Cancelled'

    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name='project_requests'
    )

    requested_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='submitted_project_requests',
        limit_choices_to={'role': 'CLIENT'}
    )

    name = models.CharField(max_length=255)
    description = models.TextField()
    requirements = models.TextField(blank=True)

    project_type = models.CharField(
        max_length=20,
        choices=ProjectType.choices,
        default=ProjectType.OTHER
    )

    expected_start_date = models.DateField()
    expected_deadline = models.DateField()

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING
    )

    admin_feedback = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_project_requests'
    )

    project = models.OneToOneField(
        Project,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='source_request'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.client.name}"

class ProjectDeliverable(models.Model):

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name='deliverables'
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    file = models.FileField(
        storage=private_deliverable_storage,
        upload_to='project_deliverables/'
    )

    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='uploaded_project_deliverables'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.project.name}"
