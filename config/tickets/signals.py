
from django.db import transaction
from django.db.models.signals import post_delete, post_migrate
from django.dispatch import receiver

from .models import (
    TicketPrioritySetting,
    TicketAttachment,
)


@receiver(post_migrate)
def create_default_ticket_priority_settings(sender, **kwargs):

    if sender.name != 'tickets':
        return

    default_settings = [
        ('LOW', 72),
        ('MEDIUM', 48),
        ('HIGH', 24),
        ('URGENT', 4),
    ]

    for priority, hours in default_settings:

        TicketPrioritySetting.objects.get_or_create(
            priority=priority,
            defaults={
                'deadline_hours': hours,
            },
        )


@receiver(post_delete, sender=TicketAttachment)
def delete_ticket_attachment_file(sender, instance, **kwargs):
    """
    Delete the physical attachment file after its database
    record has been deleted and the transaction commits.
    """

    if not instance.file:
        return

    file_storage = instance.file.storage
    file_name = instance.file.name

    transaction.on_commit(
        lambda: file_storage.delete(file_name)
    )
