
from django.db import models
from django.conf import settings

from tasks.models import Task


class TimeEntry(models.Model):

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='time_entries'
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='time_entries'
    )

    description = models.TextField(blank=True)

    start_time = models.DateTimeField()

    end_time = models.DateTimeField(
        null=True,
        blank=True
    )

    duration = models.DurationField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:

        ordering = ['-start_time']

        constraints = [
            models.UniqueConstraint(
                fields=['user'],
                condition=models.Q(end_time__isnull=True),
                name='unique_running_timer_per_user'
            )
        ]

        indexes = [
            models.Index(
                fields=['user', '-start_time'],
                name='timeentry_user_start_idx'
            ),
            models.Index(
                fields=['task', '-start_time'],
                name='timeentry_task_start_idx'
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.task.title}"
