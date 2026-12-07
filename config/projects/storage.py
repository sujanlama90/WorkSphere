from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateDeliverableStorage(FileSystemStorage):

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            'location',
            settings.PRIVATE_DELIVERABLE_ROOT
        )
        kwargs.setdefault('base_url', None)

        super().__init__(*args, **kwargs)

    def url(self, name):
        raise ValueError(
            "Private deliverables cannot be accessed through public URLs."
        )


private_deliverable_storage = PrivateDeliverableStorage()
