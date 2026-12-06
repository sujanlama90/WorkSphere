
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from tasks.models import Task
from core.email_service import send_work_sphere_email


class Command(BaseCommand):
    help = "Send task due date reminder emails to assigned employees."

    def handle(self, *args, **options):

        tomorrow = timezone.localdate() + timedelta(days=1)

        tasks = Task.objects.filter(
            due_date=tomorrow,
            assigned_to__isnull=False,
            assigned_to__is_active=True,
            status__in=[
                Task.Status.TODO,
                Task.Status.IN_PROGRESS,
                Task.Status.IN_REVIEW,
            ],
        ).exclude(
            due_reminder_sent_for=tomorrow
        ).exclude(
            assigned_to__email=""
        ).select_related(
            "assigned_to",
            "project"
        )

        sent_count = 0
        failed_count = 0

        for task in tasks:

            employee = task.assigned_to

            success = send_work_sphere_email(
                subject=f"Task Due Tomorrow: {task.title}",
                title="Task Due Date Reminder!",
                message=(
                    f"Hello {employee.first_name or employee.username}, "
                    f"your task '{task.title}' for project "
                    f"'{task.project.name}' is due tomorrow "
                    f"({task.due_date}). "
                    "Please complete the task before the deadline."
                ),
                recipient_email=employee.email,
                name=employee.first_name or employee.username,
                action_url=None,
                action_text="View Task",
            )

            if success:
                task.due_reminder_sent_for = tomorrow
                task.save(
                    update_fields=[
                        "due_reminder_sent_for",
                        "updated_at"
                    ]
                )

                sent_count += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Reminder sent for task: {task.title}"
                    )
                )

            else:
                failed_count += 1

                self.stdout.write(
                    self.style.ERROR(
                        f"Failed to send reminder for task: {task.title}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Reminder process completed. "
                f"Sent: {sent_count}, Failed: {failed_count}"
            )
        )
