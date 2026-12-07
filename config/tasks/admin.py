
from django.contrib import admin

from .models import (
    Task,
    Comment,
    TaskAttachment,
    TaskActivity,
)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'title',
        'project',
        'assigned_to',
        'status',
        'priority',
        'due_date',
        'created_at',
    )

    list_filter = (
        'status',
        'priority',
        'due_date',
        'created_at',
    )

    search_fields = (
        'title',
        'description',
        'project__name',
        'assigned_to__username',
        'created_by__username',
    )

    ordering = ('-created_at',)

    readonly_fields = (
        'created_at',
        'updated_at',
    )


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'task',
        'user',
        'created_at',
    )

    search_fields = (
        'message',
        'task__title',
        'user__username',
    )

    list_filter = ('created_at',)

    readonly_fields = (
        'created_at',
        'updated_at',
    )


@admin.register(TaskAttachment)
class TaskAttachmentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'task',
        'uploaded_by',
        'file',
        'uploaded_at',
    )

    search_fields = (
        'task__title',
        'uploaded_by__username',
    )

    list_filter = ('uploaded_at',)

    readonly_fields = ('uploaded_at',)


@admin.register(TaskActivity)
class TaskActivityAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'task',
        'user',
        'action',
        'created_at',
    )

    search_fields = (
        'task__title',
        'user__username',
        'action',
        'description',
    )

    list_filter = (
        'action',
        'created_at',
    )

    readonly_fields = ('created_at',)
