
from django.contrib import admin

from .models import (
    Ticket,
    TicketComment,
    TicketAttachment,
    TicketPrioritySetting,
)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'title',
        'project',
        'created_by',
        'assigned_to',
        'status',
        'priority',
        'deadline_at',
        'created_at',
    )

    list_filter = (
        'status',
        'priority',
        'created_at',
        'deadline_at',
    )

    search_fields = (
        'title',
        'description',
        'project__name',
        'created_by__username',
        'assigned_to__username',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = ('-created_at',)

    date_hierarchy = 'created_at'

    list_per_page = 25


@admin.register(TicketComment)
class TicketCommentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'ticket',
        'user',
        'created_at',
    )

    list_filter = ('created_at',)

    search_fields = (
        'message',
        'ticket__title',
        'user__username',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = ('-created_at',)

    date_hierarchy = 'created_at'

    list_per_page = 25


@admin.register(TicketAttachment)
class TicketAttachmentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'ticket',
        'uploaded_by',
        'file',
        'uploaded_at',
    )

    list_filter = ('uploaded_at',)

    search_fields = (
        'ticket__title',
        'uploaded_by__username',
    )

    readonly_fields = ('uploaded_at',)

    ordering = ('-uploaded_at',)

    date_hierarchy = 'uploaded_at'

    list_per_page = 25


@admin.register(TicketPrioritySetting)
class TicketPrioritySettingAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'priority',
        'deadline_hours',
        'created_at',
        'updated_at',
    )

    list_filter = ('priority',)

    search_fields = ('priority',)

    readonly_fields = (
        'priority',
        'created_at',
        'updated_at',
    )

    ordering = ('deadline_hours',)

    list_per_page = 25
