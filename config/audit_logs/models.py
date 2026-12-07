
from django.db import models
from django.conf import settings


class AuditLog(models.Model):
    
    class ActionType(models.TextChoices):
        CREATE = 'CREATE', 'Create'
        UPDATE = 'UPDATE', 'Update'
        DELETE = 'DELETE', 'Delete'
        LOGIN = 'LOGIN', 'Login'
        LOGOUT = 'LOGOUT', 'Logout'
        EXPORT = 'EXPORT', 'Export'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )

    action = models.CharField(
        max_length=20,
        choices=ActionType.choices
    )

    model_name = models.CharField(
        max_length=100
    )

    object_id = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    description = models.TextField()

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-created_at']

        indexes = [
            models.Index(
                fields=['user', '-created_at'],
                name='audit_user_created_idx'
            ),
            models.Index(
                fields=['action', '-created_at'],
                name='audit_action_created_idx'
            ),
            models.Index(
                fields=['model_name', '-created_at'],
                name='audit_model_created_idx'
            ),
        ]

    def __str__(self):
        return (
            f"{self.user} - "
            f"{self.action} - "
            f"{self.model_name}"
        )
