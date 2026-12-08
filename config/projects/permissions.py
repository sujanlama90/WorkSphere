from rest_framework.permissions import BasePermission, SAFE_METHODS


class ProjectPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        user_role = request.user.role

        # Only Admin may permanently delete, archive, restore, or list
        # archived projects. This check must run before SAFE_METHODS.
        if view.action in ["destroy", "archive", "restore", "archived"]:
            return user_role == "ADMIN"

        # All authenticated roles can access normal GET requests.
        # Actual data access is restricted by get_queryset().
        if request.method in SAFE_METHODS:
            return True

        # Admin can create, update and delete projects.
        if user_role == "ADMIN":
            return True

        # Project Manager can update only assigned projects.
        if user_role == "PROJECT_MANAGER":
            return view.action in ["update", "partial_update"]

        # Employees and Clients cannot modify projects.
        return False

    def has_object_permission(self, request, view, obj):

        if request.method in SAFE_METHODS:
            return True

        if request.user.role == "ADMIN":
            return True

        if request.user.role == "PROJECT_MANAGER":
            return obj.project_manager == request.user

        return False


class ProjectRequestPermission(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        user_role = request.user.role

        # Admin can access all Project Request actions.
        if user_role == "ADMIN":
            return True

        # Client can view, create and resubmit own requests.
        if user_role == "CLIENT":

            if request.method in SAFE_METHODS:
                return True

            return view.action in ["create", "resubmit", "cancel"]

        return False

    def has_object_permission(self, request, view, obj):

        if request.user.role == "ADMIN":
            return True

        if request.user.role == "CLIENT":
            return obj.requested_by_id == request.user.id

        return False
