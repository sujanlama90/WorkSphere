import os

from datetime import timedelta

from django.utils import timezone

from rest_framework import serializers
from django.urls import reverse

from accounts.models import User
from accounts.serailizer import ProfilePictureURLField

from .models import (
    Ticket,
    TicketComment,
    TicketAttachment,
    TicketPrioritySetting,
)


class TicketSerializer(serializers.ModelSerializer):

    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role__in=[
                User.Role.EMPLOYEE,
                User.Role.PROJECT_MANAGER,
            ],
            is_active=True,
        ),
        required=False,
        allow_null=True,
    )

    created_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Ticket

        fields = [
            'id',
            'project',
            'title',
            'description',
            'created_by',
            'assigned_to',
            'status',
            'priority',
            'deadline_at',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_by',
            'deadline_at',
            'created_at',
            'updated_at',
        ]

    def validate(self, attrs):

        request = self.context.get('request')

        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                'Authentication is required.'
            )

        user = request.user

        # Existing ticket project cannot be changed.
        if self.instance and 'project' in attrs:

            if attrs['project'] != self.instance.project:
                raise serializers.ValidationError({
                    'project': (
                        'You cannot change the project '
                        'of an existing ticket.'
                    )
                })

        project = attrs.get(
            'project',
            self.instance.project if self.instance else None,
        )

        assigned_to = attrs.get(
            'assigned_to',
            self.instance.assigned_to if self.instance else None,
        )

        if project is None:
            raise serializers.ValidationError({
                'project': 'Project is required.'
            })

        if project.is_archived:
            raise serializers.ValidationError({
                'project': 'Tickets cannot be created or modified for an archived project.'
            })

        # New tickets are allowed only for active project statuses.
        if self.instance is None:

            allowed_statuses = [
                'IN_PROGRESS',
                'COMPLETED',
            ]

            if project.status not in allowed_statuses:
                raise serializers.ValidationError({
                    'project': (
                        'Tickets can only be created for projects '
                        'that are IN_PROGRESS or COMPLETED.'
                    )
                })

        # Client can create tickets only for own projects.
        if user.role == User.Role.CLIENT:

            if project.client_user != user:
                raise serializers.ValidationError({
                    'project': (
                        'You can only create tickets '
                        'for your own projects.'
                    )
                })

            # Client cannot assign tickets.
            if assigned_to is not None:
                raise serializers.ValidationError({
                    'assigned_to': (
                        'Only Admin or Project Manager '
                        'can assign tickets.'
                    )
                })

            # Client-created tickets must always start as OPEN.
            if self.instance is None:
                attrs['status'] = Ticket.Status.OPEN

            elif 'status' in attrs:
                raise serializers.ValidationError({
                    'status': (
                        'Clients cannot change ticket status.'
                    )
                })

            if 'assigned_to' in attrs and attrs['assigned_to'] is None:
                attrs.pop('assigned_to')

        # Project Manager can manage own project tickets only.
        if user.role == User.Role.PROJECT_MANAGER:

            if project.project_manager != user:
                raise serializers.ValidationError({
                    'project': (
                        'You can only manage tickets '
                        'for your own projects.'
                    )
                })

        # Employee can only start OPEN tickets.
        if user.role == User.Role.EMPLOYEE and 'status' in attrs:

            if not self.instance:
                raise serializers.ValidationError({
                    'status': 'Employees cannot create tickets.'
                })

            if self.instance.status != Ticket.Status.OPEN:
                raise serializers.ValidationError({
                    'status': (
                        'Employees can only start tickets '
                        'that are currently OPEN.'
                    )
                })

            if attrs['status'] != Ticket.Status.IN_PROGRESS:
                raise serializers.ValidationError({
                    'status': (
                        'Employees can only change ticket status '
                        'to IN_PROGRESS.'
                    )
                })

        # Validate assigned user against project membership.
        if assigned_to:

            if assigned_to.role == User.Role.EMPLOYEE:

                if not project.employees.filter(
                    id=assigned_to.id
                ).exists():
                    raise serializers.ValidationError({
                        'assigned_to': (
                            'This employee is not assigned '
                            'to this project.'
                        )
                    })

            elif assigned_to.role == User.Role.PROJECT_MANAGER:

                if project.project_manager != assigned_to:
                    raise serializers.ValidationError({
                        'assigned_to': (
                            'This Project Manager does not '
                            'manage this project.'
                        )
                    })

        return attrs

    def create(self, validated_data):

        priority = validated_data.get(
            'priority',
            Ticket.Priority.MEDIUM,
        )

        priority_setting = TicketPrioritySetting.objects.filter(
            priority=priority
        ).first()

        if priority_setting is None:
            raise serializers.ValidationError({
                'priority': (
                    'Deadline setting for this priority '
                    'is not configured. Please contact Admin.'
                )
            })

        deadline = timezone.now() + timedelta(
            hours=priority_setting.deadline_hours
        )

        validated_data['deadline_at'] = deadline

        return super().create(validated_data)


class TicketCommentSerializer(serializers.ModelSerializer):

    user = serializers.StringRelatedField(read_only=True)
    user_profile_picture_url = ProfilePictureURLField(
        source='user.profile_picture',
        read_only=True
    )

    class Meta:
        model = TicketComment

        fields = [
            'id',
            'ticket',
            'user',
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

        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                'Comment cannot be empty.'
            )

        return value

    def validate(self, attrs):

        request = self.context.get('request')

        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                'Authentication is required.'
            )

        user = request.user

        ticket = attrs.get(
            'ticket',
            self.instance.ticket if self.instance else None,
        )

        if ticket is None:
            raise serializers.ValidationError({
                'ticket': 'Ticket is required.'
            })

        # Existing comment ticket cannot be changed.
        if self.instance and ticket != self.instance.ticket:
            raise serializers.ValidationError({
                'ticket': (
                    'You cannot change the ticket '
                    'of an existing comment.'
                )
            })

        if ticket.project.is_archived:
            raise serializers.ValidationError({
                'ticket': 'Comments cannot be added or changed on archived projects.'
            })

        # Admin can comment on all tickets.
        if user.role == User.Role.ADMIN:
            return attrs

        # Project Manager can comment on own project tickets.
        if user.role == User.Role.PROJECT_MANAGER:

            allowed = ticket.project.project_manager == user

        # Employee can comment on assigned tickets.
        elif user.role == User.Role.EMPLOYEE:

            allowed = ticket.assigned_to == user

        # Client can comment on own project tickets.
        elif user.role == User.Role.CLIENT:

            allowed = ticket.project.client_user == user

        else:
            allowed = False

        if not allowed:
            raise serializers.ValidationError({
                'ticket': (
                    'You do not have permission '
                    'to comment on this ticket.'
                )
            })

        return attrs


class TicketAttachmentSerializer(serializers.ModelSerializer):

    uploaded_by = serializers.StringRelatedField(read_only=True)
    file = serializers.FileField(write_only=True)
    file_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TicketAttachment

        fields = [
            'id',
            'ticket',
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
        url = reverse('ticket-attachments-download', kwargs={'pk': obj.pk})
        return request.build_absolute_uri(url) if request else url

    def validate(self, attrs):

        request = self.context.get('request')

        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                'Authentication is required.'
            )

        user = request.user

        ticket = attrs.get(
            'ticket',
            self.instance.ticket if self.instance else None,
        )

        if ticket is None:
            raise serializers.ValidationError({
                'ticket': 'Ticket is required.'
            })

        if ticket.project.is_archived:
            raise serializers.ValidationError({
                'ticket': 'Attachments cannot be added or changed on archived projects.'
            })

        # Existing attachment ticket cannot be changed.
        if self.instance and ticket != self.instance.ticket:
            raise serializers.ValidationError({
                'ticket': (
                    'You cannot change the ticket '
                    'of an existing attachment.'
                )
            })

        if user.role == User.Role.ADMIN:
            return attrs

        if user.role == User.Role.PROJECT_MANAGER:

            allowed = ticket.project.project_manager == user

        elif user.role == User.Role.EMPLOYEE:

            allowed = ticket.assigned_to == user

        elif user.role == User.Role.CLIENT:

            allowed = ticket.project.client_user == user

        else:
            allowed = False

        if not allowed:
            raise serializers.ValidationError({
                'ticket': (
                    'You do not have permission '
                    'to upload files to this ticket.'
                )
            })

        return attrs


class TicketPrioritySettingSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketPrioritySetting

        fields = [
            'id',
            'priority',
            'deadline_hours',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'priority',
            'created_at',
            'updated_at',
        ]
