from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    TicketViewSet,
    TicketCommentViewSet,
    TicketAttachmentViewSet,
    TicketPrioritySettingListView,
    TicketPrioritySettingUpdateView,
)


router = DefaultRouter()

# Ticket comments
router.register(
    'comments',
    TicketCommentViewSet,
    basename='ticket-comments',
)

# Ticket attachments
router.register(
    'attachments',
    TicketAttachmentViewSet,
    basename='ticket-attachments',
)

# Main ticket endpoints
router.register(
    'tickets',
    TicketViewSet,
    basename='tickets',
)


urlpatterns = [
    path(
        'priority-settings/',
        TicketPrioritySettingListView.as_view(),
        name='ticket-priority-settings',
    ),
    path(
        'priority-settings/<int:pk>/',
        TicketPrioritySettingUpdateView.as_view(),
        name='ticket-priority-setting-update',
    ),
] + router.urls
