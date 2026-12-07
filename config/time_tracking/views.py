from django.utils import timezone
from django.db import IntegrityError, transaction
from django.db.models import F

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import TimeEntry
from .serializers import TimeEntrySerializer

from tasks.models import Task


class StartTimerView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        task_id = request.data.get('task')

        if not task_id:
            return Response(
                {'error': 'Task ID is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            task = Task.objects.select_related(
                'project',
                'assigned_to'
            ).get(id=task_id)

        except (Task.DoesNotExist, ValueError, TypeError):
            return Response(
                {'error': 'Task not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        user = request.user

        # Role-based permission check
        if user.role == 'ADMIN':
            pass

        elif user.role == 'PROJECT_MANAGER':

            if task.project.project_manager_id != user.id:
                return Response(
                    {
                        'error': (
                            'You do not have permission '
                            'for this task.'
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        elif user.role == 'EMPLOYEE':

            if task.assigned_to_id != user.id:
                return Response(
                    {
                        'error': (
                            'You do not have permission '
                            'for this task.'
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        else:
            return Response(
                {
                    'error': (
                        'You do not have permission '
                        'to track time.'
                    )
                },
                status=status.HTTP_403_FORBIDDEN
            )

        # Completed task validation
        if task.status == 'COMPLETED':
            return Response(
                {
                    'error': (
                        'You cannot track time '
                        'for a completed task.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check existing running timer
        running_timer = TimeEntry.objects.filter(
            user=user,
            end_time__isnull=True
        ).exists()

        if running_timer:
            return Response(
                {
                    'error': (
                        'You already have a running timer.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        description = request.data.get('description', '')

        if not isinstance(description, str):
            return Response(
                {
                    'error': 'Description must be a string.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with transaction.atomic():

                time_entry = TimeEntry.objects.create(
                    task=task,
                    user=user,
                    description=description.strip(),
                    start_time=timezone.now()
                )

        except IntegrityError:
            return Response(
                {
                    'error': (
                        'You already have a running timer.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = TimeEntrySerializer(time_entry)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED
        )


class StopTimerView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        time_entry_id = request.data.get('time_entry')

        if not time_entry_id:
            return Response(
                {
                    'error': 'Time entry ID is required.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with transaction.atomic():

                time_entry = TimeEntry.objects.select_for_update().get(
                    id=time_entry_id,
                    user=request.user,
                    end_time__isnull=True
                )

                end_time = timezone.now()

                time_entry.end_time = end_time

                time_entry.duration = (
                    end_time - time_entry.start_time
                )

                time_entry.save(
                    update_fields=[
                        'end_time',
                        'duration',
                        'updated_at'
                    ]
                )

        except (TimeEntry.DoesNotExist, ValueError, TypeError):
            return Response(
                {
                    'error': 'Running timer not found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = TimeEntrySerializer(time_entry)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )


class TimeHistoryView(generics.ListAPIView):

    serializer_class = TimeEntrySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        user = self.request.user

        queryset = TimeEntry.objects.select_related(
            'user',
            'task',
            'task__project'
        )

        if user.role == 'ADMIN':

            return queryset.order_by('-start_time')

        elif user.role == 'PROJECT_MANAGER':

            return queryset.filter(
                task__project__project_manager=user
            ).order_by('-start_time')

        elif user.role == 'EMPLOYEE':

            return queryset.filter(
                user=user
            ).order_by('-start_time')

        return queryset.none()
