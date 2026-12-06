from django.db import models
from django.db.models import Q


class Client(models.Model):

    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.TextField()
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class ClientJoinRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    user = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='client_join_requests'
    )

    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name='join_requests'
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    admin_feedback = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_client_join_requests'
    )

    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user'],
                condition=Q(status='PENDING'),
                name='unique_pending_client_join_request'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.client.name} ({self.status})"
