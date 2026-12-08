import csv
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from django.db.models import Count, Q
from accounts.models import User

from projects.models import Project
from tasks.models import Task

from audit_logs.utils import create_audit_log


class ProjectReportExportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if user.role == 'ADMIN':

            projects = Project.objects.select_related(
                'client',
                'project_manager'
            ).all()

        elif user.role == 'PROJECT_MANAGER':

            projects = Project.objects.filter(
                project_manager=user,
                is_archived=False
            ).select_related(
                'client',
                'project_manager'
            )

        else:
            raise PermissionDenied(
                "You do not have permission to export projects."
            )

        response = HttpResponse(
            content_type='text/csv'
        )

        response['Content-Disposition'] = (
            'attachment; filename="projects_report.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'ID',
            'Project Name',
            'Client',
            'Project Manager',
            'Status',
            'Priority',
            'Start Date',
            'Deadline',
        ])

        exported_count = 0

        for project in projects.iterator():

            writer.writerow([
                project.id,
                project.name,
                project.client.name if project.client else '',
                (
                    project.project_manager.username
                    if project.project_manager else ''
                ),
                project.status,
                project.priority,
                project.start_date or '',
                project.deadline or '',
            ])

            exported_count += 1

        # Audit Log after successful CSV generation.
        create_audit_log(
            request=request,
            action='EXPORT',
            instance=projects.first() if exported_count else user,
            description=(
                f"Exported {exported_count} project records "
                f"to CSV by '{user.username}'."
            )
        )

        return response


class TaskReportExportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if user.role == 'ADMIN':

            tasks = Task.objects.select_related(
                'project',
                'assigned_to',
                'created_by'
            ).all()

        elif user.role == 'PROJECT_MANAGER':

            tasks = Task.objects.filter(
                project__project_manager=user,
                project__is_archived=False
            ).select_related(
                'project',
                'assigned_to',
                'created_by'
            )

        else:
            raise PermissionDenied(
                "You do not have permission to export tasks."
            )

        response = HttpResponse(
            content_type='text/csv'
        )

        response['Content-Disposition'] = (
            'attachment; filename="tasks_report.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'ID',
            'Task Title',
            'Project',
            'Assigned To',
            'Created By',
            'Status',
            'Priority',
            'Due Date',
        ])

        exported_count = 0

        for task in tasks.iterator():

            writer.writerow([
                task.id,
                task.title,
                task.project.name if task.project else '',
                (
                    task.assigned_to.username
                    if task.assigned_to else ''
                ),
                (
                    task.created_by.username
                    if task.created_by else ''
                ),
                task.status,
                task.priority,
                task.due_date or '',
            ])

            exported_count += 1

        # Audit Log after successful CSV generation.
        create_audit_log(
            request=request,
            action='EXPORT',
            instance=tasks.first() if exported_count else user,
            description=(
                f"Exported {exported_count} task records "
                f"to CSV by '{user.username}'."
            )
        )

        return response


class EmployeePerformanceReportExportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        employees = User.objects.filter(
            role=User.Role.EMPLOYEE
        )

        task_filter = Q()

        if user.role == User.Role.PROJECT_MANAGER:

            employees = employees.filter(
                Q(assigned_projects__project_manager=user) |
                Q(assigned_tasks__project__project_manager=user)
            ).distinct()

            task_filter = Q(
                assigned_tasks__project__project_manager=user
            )

        elif user.role != User.Role.ADMIN:

            raise PermissionDenied(
                "You do not have permission to export employee performance."
            )

        employees = employees.annotate(
            total_tasks=Count(
                'assigned_tasks',
                filter=task_filter,
                distinct=True
            ),
            completed_tasks=Count(
                'assigned_tasks',
                filter=task_filter & Q(
                    assigned_tasks__status=Task.Status.COMPLETED
                ),
                distinct=True
            ),
            in_progress_tasks=Count(
                'assigned_tasks',
                filter=task_filter & Q(
                    assigned_tasks__status=Task.Status.IN_PROGRESS
                ),
                distinct=True
            ),
            in_review_tasks=Count(
                'assigned_tasks',
                filter=task_filter & Q(
                    assigned_tasks__status=Task.Status.IN_REVIEW
                ),
                distinct=True
            ),
            todo_tasks=Count(
                'assigned_tasks',
                filter=task_filter & Q(
                    assigned_tasks__status=Task.Status.TODO
                ),
                distinct=True
            )
        ).order_by('username')

        response = HttpResponse(content_type='text/csv')

        response['Content-Disposition'] = (
            'attachment; filename="employee_performance_report.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'Employee ID',
            'Username',
            'Email',
            'Total Tasks',
            'Completed',
            'In Progress',
            'In Review',
            'To Do',
            'Completion Percentage'
        ])

        exported_count = 0

        for employee in employees.iterator():

            total = employee.total_tasks
            completed = employee.completed_tasks

            completion_percentage = (
                round((completed / total) * 100, 2)
                if total else 0
            )

            writer.writerow([
                employee.id,
                employee.username,
                employee.email,
                total,
                completed,
                employee.in_progress_tasks,
                employee.in_review_tasks,
                employee.todo_tasks,
                completion_percentage
            ])

            exported_count += 1

        create_audit_log(
            request=request,
            action='EXPORT',
            instance=employees.first() if exported_count else user,
            description=(
                f"Exported employee performance report containing "
                f"{exported_count} employees by '{user.username}'."
            )
        )

        return response
