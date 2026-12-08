
from django.utils import timezone

from rest_framework import serializers

from .models import TimeEntry


class TimeEntrySerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source='task.title', read_only=True)


    class Meta:
        model = TimeEntry

        fields = [
            'id',
            'task',
            'task_title',
            'user',
            'description',
            'start_time',
            'end_time',
            'duration',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'user',
            'end_time',
            'duration',
            'created_at',
            'updated_at',
        ]

    def validate_description(self, value):
        return value.strip()

    def validate_start_time(self, value):

        if value > timezone.now():
            raise serializers.ValidationError(
                'Start time cannot be in the future.'
            )

        return value

    def validate_task(self, task):

        request = self.context.get('request')

        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                'Authentication is required.'
            )

        user = request.user

        if task.assigned_to != user:
            raise serializers.ValidationError(
                'You can only track time for tasks assigned to you.'
            )

        if task.status == 'COMPLETED':
            raise serializers.ValidationError(
                'You cannot track time for a completed task.'
            )

        if self.instance and task != self.instance.task:
            raise serializers.ValidationError(
                'You cannot change the task of an existing time entry.'
            )

        return task
