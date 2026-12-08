
from rest_framework.permissions import BasePermission, SAFE_METHODS


class TicketPermission(BasePermission):
    """
    Permissions for Ticket APIs.

    ADMIN:
        Full access.

    PROJECT_MANAGER:
        Full access to tickets of own projects.

    EMPLOYEE:
        View assigned tickets.
        Update only ticket status.

    CLIENT:
        View own project tickets.
        Create tickets for own projects.
    """

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            return True

        if user.role == 'CLIENT':
            return view.action in [
                'list',
                'retrieve',
                'create',
            ]

        if user.role == 'EMPLOYEE':
            return view.action in [
                'list',
                'retrieve',
                'partial_update',
            ]

        return False

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            return obj.project.project_manager == user

        if user.role == 'EMPLOYEE':

            if obj.assigned_to != user:
                return False

            if request.method in SAFE_METHODS:
                return True

            # Employee can only update status using PATCH.
            if request.method == 'PATCH':
                return set(request.data.keys()) == {'status'}

            return False

        if user.role == 'CLIENT':

            return (
                obj.project.client_user == user
                and request.method in SAFE_METHODS
            )

        return False


class TicketCommentPermission(BasePermission):
    """
    Permissions for Ticket Comments.

    Users can view and comment on tickets they can access.
    Only comment authors can update or delete their comments.
    """

    ALLOWED_ROLES = [
        'ADMIN',
        'PROJECT_MANAGER',
        'EMPLOYEE',
        'CLIENT',
    ]

    ALLOWED_ACTIONS = [
        'list',
        'retrieve',
        'create',
        'update',
        'partial_update',
        'destroy',
    ]

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        return (
            user.role in self.ALLOWED_ROLES
            and view.action in self.ALLOWED_ACTIONS
        )

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            allowed = obj.ticket.project.project_manager == user

        elif user.role == 'EMPLOYEE':
            allowed = obj.ticket.assigned_to == user

        elif user.role == 'CLIENT':
            allowed = obj.ticket.project.client_user == user

        else:
            return False

        if not allowed:
            return False

        if request.method in SAFE_METHODS:
            return True

        # Only comment author can edit or delete.
        return obj.user == user


class TicketAttachmentPermission(BasePermission):
    """
    Permissions for Ticket Attachments.

    ADMIN:
        Full access.

    PROJECT_MANAGER:
        Access attachments of own project tickets.

    EMPLOYEE:
        Access attachments of assigned tickets.

    CLIENT:
        Access attachments of own project tickets.
    """

    ALLOWED_ROLES = [
        'ADMIN',
        'PROJECT_MANAGER',
        'EMPLOYEE',
        'CLIENT',
    ]

    ALLOWED_ACTIONS = [
        'list',
        'retrieve',
        'create',
        'update',
        'partial_update',
        'destroy',
        'download',
    ]

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        return (
            user.role in self.ALLOWED_ROLES
            and view.action in self.ALLOWED_ACTIONS
        )

    def has_object_permission(self, request, view, obj):

        user = request.user

        if user.role == 'ADMIN':
            return True

        if user.role == 'PROJECT_MANAGER':
            allowed = obj.ticket.project.project_manager == user

        elif user.role == 'EMPLOYEE':
            allowed = obj.ticket.assigned_to == user

        elif user.role == 'CLIENT':
            allowed = obj.ticket.project.client_user == user

        else:
            return False

        if not allowed:
            return False

        if request.method in SAFE_METHODS:
            return True

        # Only uploader can update or delete own attachment.
        return obj.uploaded_by == user
