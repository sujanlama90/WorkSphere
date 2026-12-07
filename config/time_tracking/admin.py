
from django.contrib import admin

from .models import TimeEntry


@admin.register(TimeEntry)
class TimeEntryAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'user',
        'task',
        'start_time',
        'end_time',
        'duration',
        'created_at',
    )

    list_filter = (
        'start_time',
        'end_time',
        'created_at',
    )

    search_fields = (
        'user__username',
        'task__title',
        'description',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = ('-start_time',)

    date_hierarchy = 'start_time'

    list_per_page = 25
