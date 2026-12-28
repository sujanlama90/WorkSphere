
from rest_framework.permissions import BasePermission, SAFE_METHODS


class TaskPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        user_role = request.user.role

        if user_role == 'ADMIN':
            return True

        if user_role == 'PROJECT_MANAGER':
            return view.action in [
                'list',
                'retrieve',
                'create',
                'update',
                'partial_update',
                'destroy',
            ]

        if user_role == 'EMPLOYEE':
            return view.action in [
                'list',
                'retrieve',
                'partial_update',
            ]

        if user_role == 'CLIENT':
            return view.action in [
                'list',
                'retrieve',
            ]

        return False

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return view.action != 'destroy' or obj.status == 'TODO'

        if user.role == 'PROJECT_MANAGER':
            if obj.project.project_manager != user:
                return False
            if view.action == 'destroy':
                return obj.status == 'TODO'
            return True

        if user.role == 'EMPLOYEE':

            if obj.assigned_to != user:
                return False

            if request.method in SAFE_METHODS:
                return True

            if request.method == 'PATCH':
                return set(request.data.keys()) == {'status'}

            return False

        if user.role == 'CLIENT':

            if request.method not in SAFE_METHODS:
                return False

            return obj.project.client_user == user

        return False


class CommentPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        if request.user.role == 'ADMIN':
            return True

        if request.user.role in [
            'PROJECT_MANAGER',
            'EMPLOYEE',
            'CLIENT',
        ]:
            return view.action in [
                'list',
                'retrieve',
                'create',
                'update',
                'partial_update',
                'destroy',
            ]

        return False

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            allowed = obj.task.project.project_manager == user

        elif user.role == 'EMPLOYEE':
            allowed = obj.task.assigned_to == user

        elif user.role == 'CLIENT':
            allowed = obj.task.project.client_user == user

        else:
            return False

        if not allowed:
            return False

        if request.method in SAFE_METHODS:
            return True

        # Project Managers can moderate comments on their own projects.
        if user.role == 'PROJECT_MANAGER' and request.method == 'DELETE':
            return True

        # Employees and Clients can delete only their own comments.
        return obj.user == user


class TaskAttachmentPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        # Client cannot access Task Attachments.
        if request.user.role == 'CLIENT':
            return False

        return request.user.role in [
            'ADMIN',
            'PROJECT_MANAGER',
            'EMPLOYEE',
        ]

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            allowed = obj.task.project.project_manager == user

        elif user.role == 'EMPLOYEE':
            allowed = obj.task.assigned_to == user

        else:
            return False

        if not allowed:
            return False

        if request.method in SAFE_METHODS:
            return True

        return obj.uploaded_by == user


class TaskActivityPermission(BasePermission):

    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            return obj.task.project.project_manager == user

        if user.role == 'EMPLOYEE':
            return obj.task.assigned_to == user

        if user.role == 'CLIENT':
            return obj.task.project.client_user == user

        return False



class TaskWorkUpdatePermission(BasePermission):

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return request.user.role in [
                'ADMIN',
                'PROJECT_MANAGER',
                'EMPLOYEE',
                'CLIENT',
            ]

        # Work updates are append-only and employees are the only authors.
        return (
            request.method == 'POST'
            and request.user.role == 'EMPLOYEE'
        )

    def has_object_permission(self, request, view, obj):
        if request.method not in SAFE_METHODS:
            return False

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            return obj.task.project.project_manager_id == user.id

        if user.role == 'EMPLOYEE':
            return obj.task.assigned_to_id == user.id

        if user.role == 'CLIENT':
            return obj.task.project.client_user_id == user.id

        return False
