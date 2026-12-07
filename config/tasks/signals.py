
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import TaskAttachment


@receiver(post_delete, sender=TaskAttachment)
def delete_task_attachment_file(sender, instance, **kwargs):
    """
    Delete the actual uploaded file after the database
    transaction successfully commits.
    """

    if instance.file and instance.file.name:

        file_name = instance.file.name
        storage = instance.file.storage

        transaction.on_commit(
            lambda: storage.delete(file_name)
        )
