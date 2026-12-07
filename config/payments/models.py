import uuid

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone


class Payment(models.Model):

    class PaymentType(models.TextChoices):
        FULL = 'FULL', 'Full Payment'
        ADVANCE = 'ADVANCE', 'Advance Payment'
        FINAL = 'FINAL', 'Final Payment'

    class PaymentStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Failed'

    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.PROTECT,
        related_name='payments'
    )

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='payments'
    )

    payment_type = models.CharField(
        max_length=20,
        choices=PaymentType.choices
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(0.01)
        ]
    )

    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING
    )

    transaction_uuid = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    transaction_code = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return (
            f"{self.project.name} - "
            f"{self.payment_type} - "
            f"{self.status}"
        )

    def mark_as_paid(self, transaction_code=None):
        self.status = self.PaymentStatus.PAID
        self.transaction_code = transaction_code
        self.paid_at = timezone.now()

        self.save(
            update_fields=[
                'status',
                'transaction_code',
                'paid_at',
                'updated_at'
            ]
        )
