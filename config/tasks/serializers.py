import os


from rest_framework import serializers
from django.urls import reverse
from django.utils import timezone

from .models import Task, Comment, TaskAttachment, TaskActivity
from accounts.models import User
from accounts.serailizer import ProfilePictureURLField


class TaskSerializer(serializers.ModelSerializer):

    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.EMPLOYEE,
            is_active=True
        ),
        required=False,
        allow_null=True
    )
    project_name = serializers.CharField(source='project.name', read_only=True)
    assigned_to_name = serializers.SerializerMethodField()

    def get_assigned_to_name(self, obj):
        if not obj.assigned_to:
            return None
        full_name = obj.assigned_to.get_full_name().strip()
        return full_name or obj.assigned_to.username

    class Meta:
        model = Task
        fields = [
            'id',
            'project',
            'project_name',
            'title',
            'description',
            'assigned_to',
            'assigned_to_name',
            'created_by',
            'status',
            'priority',
            'due_date',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_by',
            'created_at',
            'updated_at',
        ]

    def validate(self, attrs):

        request = self.context.get('request')
        user = request.user if request else None

        project = attrs.get(
            'project',
            self.instance.project if self.instance else None
        )

        assigned_to = attrs.get(
            'assigned_to',
            self.instance.assigned_to if self.instance else None
        )

        # Project cannot be changed after task creation
        if self.instance and 'project' in attrs:
            if attrs['project'] != self.instance.project:
                raise serializers.ValidationError({
                    'project': (
                        'You cannot change the project '
                        'of an existing task.'
                    )
                })

        # Archived projects are read-only; no new task or task changes.
        if project and project.is_archived:
            raise serializers.ValidationError({
                'project': 'Tasks cannot be created or modified for an archived project.'
            })

        # Project must belong to an active client
        if project and not project.client.is_active:
            raise serializers.ValidationError({
                'project': (
                    'Cannot create tasks for an inactive '
                    'client project.'
                )
            })

        # Project Manager can only manage own projects
        if (
            user
            and user.role == User.Role.PROJECT_MANAGER
            and project
            and project.project_manager != user
        ):
            raise serializers.ValidationError({
                'project': (
                    'You can only manage tasks '
                    'in your own projects.'
                )
            })

        # Assigned employee must belong to the project
        if assigned_to and project:
            if not project.employees.filter(
                id=assigned_to.id
            ).exists():
                raise serializers.ValidationError({
                    'assigned_to': (
                        'This employee is not assigned '
                        'to this project.'
                    )
                })

        # Due date validation for both create and update
        due_date = attrs.get(
            'due_date',
            self.instance.due_date if self.instance else None
        )

        if due_date and due_date < timezone.localdate():
            raise serializers.ValidationError({
                'due_date': 'Due date cannot be in the past.'
            })

        # Task status workflow
        if self.instance and 'status' in attrs:

            old_status = self.instance.status
            new_status = attrs['status']

            # Employee workflow
            if user and user.role == User.Role.EMPLOYEE:

                allowed_transitions = {
                    Task.Status.TODO: [
                        Task.Status.IN_PROGRESS
                    ],
                    Task.Status.IN_PROGRESS: [
                        Task.Status.IN_REVIEW
                    ],
                }

                allowed_statuses = allowed_transitions.get(
                    old_status, []
                )

                if new_status not in allowed_statuses:
                    raise serializers.ValidationError({
                        'status': (
                            'You can only move TODO to IN_PROGRESS '
                            'and IN_PROGRESS to IN_REVIEW.'
                        )
                    })

            # Project Manager workflow
            elif user and user.role == User.Role.PROJECT_MANAGER:

                allowed_transitions = {
                    Task.Status.TODO: [
                        Task.Status.IN_PROGRESS
                    ],
                    Task.Status.IN_PROGRESS: [
                        Task.Status.IN_REVIEW
                    ],
                    Task.Status.IN_REVIEW: [
                        Task.Status.COMPLETED,
                        Task.Status.IN_PROGRESS
                    ],
                    Task.Status.COMPLETED: [],
                }

                allowed_statuses = allowed_transitions.get(
                    old_status, []
                )

                if new_status not in allowed_statuses:
                    raise serializers.ValidationError({
                        'status': (
                            'Invalid task status transition. '
                            'A task must follow the approved '
                            'task workflow.'
                        )
                    })

        return attrs


class CommentSerializer(serializers.ModelSerializer):

    user = serializers.StringRelatedField(read_only=True)
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    user_profile_picture_url = ProfilePictureURLField(
        source='user.profile_picture',
        read_only=True
    )

    class Meta:
        model = Comment
        fields = [
            'id',
            'task',
            'user',
            'user_id',
            'user_profile_picture_url',
            'message',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'user',
            'created_at',
            'updated_at',
        ]

    def validate_message(self, value):

        if not value.strip():
            raise serializers.ValidationError(
                'Comment cannot be empty.'
            )

        return value

    def validate(self, attrs):

        request = self.context.get('request')

        task = attrs.get(
            'task',
            self.instance.task if self.instance else None
        )

        # Task cannot be changed after comment creation
        if self.instance and 'task' in attrs:
            if attrs['task'] != self.instance.task:
                raise serializers.ValidationError({
                    'task': (
                        'You cannot change the task '
                        'of an existing comment.'
                    )
                })

        if task and task.project.is_archived:
            raise serializers.ValidationError({
                'task': 'Comments cannot be added or changed on archived projects.'
            })

        if not request:
            return attrs

        user = request.user

        if user.role == User.Role.ADMIN:
            return attrs

        if user.role == User.Role.PROJECT_MANAGER:

            if task.project.project_manager != user:
                raise serializers.ValidationError({
                    'task': (
                        'You can only comment on '
                        'your own projects.'
                    )
                })

        elif user.role == User.Role.EMPLOYEE:

            if task.assigned_to != user:
                raise serializers.ValidationError({
                    'task': (
                        'You can only comment on '
                        'your assigned tasks.'
                    )
                })

        elif user.role == User.Role.CLIENT:

            if task.project.client_user != user:
                raise serializers.ValidationError({
                    'task': (
                        'You can only comment on '
                        'your own projects.'
                    )
                })

        else:
            raise serializers.ValidationError(
                'You do not have permission to comment.'
            )

        return attrs


class TaskAttachmentSerializer(serializers.ModelSerializer):

    uploaded_by = serializers.StringRelatedField(read_only=True)
    file = serializers.FileField(write_only=True)
    file_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskAttachment
        fields = [
            'id',
            'task',
            'uploaded_by',
            'file',
            'file_name',
            'download_url',
            'uploaded_at',
        ]

        read_only_fields = [
            'id',
            'uploaded_by',
            'file_name',
            'download_url',
            'uploaded_at',
        ]

    def get_file_name(self, obj):
        return os.path.basename(obj.file.name) if obj.file else None

    def get_download_url(self, obj):
        request = self.context.get('request')
        url = reverse('attachments-download', kwargs={'pk': obj.pk})
        return request.build_absolute_uri(url) if request else url

    def validate(self, attrs):

        request = self.context.get('request')

        task = attrs.get(
            'task',
            self.instance.task if self.instance else None
        )

        if task and task.project.is_archived:
            raise serializers.ValidationError({
                'task': 'Attachments cannot be added or changed on archived projects.'
            })

        # Task cannot be changed after attachment creation
        if self.instance and 'task' in attrs:
            if attrs['task'] != self.instance.task:
                raise serializers.ValidationError({
                    'task': (
                        'You cannot change the task '
                        'of an existing attachment.'
                    )
                })

        if not request:
            return attrs

        user = request.user

        # Client cannot upload Task Attachments
        if user.role == User.Role.CLIENT:
            raise serializers.ValidationError({
                'task': (
                    'Clients cannot upload task attachments.'
                )
            })

        if user.role == User.Role.ADMIN:
            return attrs

        if user.role == User.Role.PROJECT_MANAGER:
            allowed = task.project.project_manager == user

        elif user.role == User.Role.EMPLOYEE:
            allowed = task.assigned_to == user

        else:
            allowed = False

        if not allowed:
            raise serializers.ValidationError({
                'task': (
                    'You do not have permission to upload '
                    'an attachment to this task.'
                )
            })

        return attrs


class TaskActivitySerializer(serializers.ModelSerializer):

    user = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = TaskActivity
        fields = [
            'id',
            'task',
            'user',
            'action',
            'description',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'task',
            'user',
            'action',
            'description',
            'created_at',
        ]



class TaskWorkUpdateSerializer(serializers.ModelSerializer):

    employee = serializers.StringRelatedField(read_only=True)
    employee_id = serializers.IntegerField(source='employee.id', read_only=True)

    class Meta:
        from .models import TaskWorkUpdate
        model = TaskWorkUpdate
        fields = [
            'id',
            'task',
            'employee',
            'employee_id',
            'description',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'employee',
            'employee_id',
            'created_at',
        ]

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                'Work update cannot be empty.'
            )
        return value

    def validate(self, attrs):
        request = self.context.get('request')
        task = attrs.get('task')

        if not request or not task:
            return attrs

        user = request.user

        if task.project.is_archived:
            raise serializers.ValidationError({
                'task': 'Work updates cannot be added to archived projects.'
            })

        if user.role != User.Role.EMPLOYEE:
            raise serializers.ValidationError({
                'task': 'Only the assigned employee can post work updates.'
            })

        if task.assigned_to_id != user.id:
            raise serializers.ValidationError({
                'task': 'You can only post updates to your assigned tasks.'
            })

        if task.status != Task.Status.IN_PROGRESS:
            raise serializers.ValidationError({
                'task': 'Work updates can only be posted while the task is IN_PROGRESS.'
            })

        return attrs
