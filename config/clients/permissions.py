from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdminOrProjectManager(BasePermission):

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False

        role = request.user.role

        if role in ["ADMIN", "PROJECT_MANAGER"]:
            return True

        # Client can only view companies
        if role == "CLIENT" and request.method in SAFE_METHODS:
            return True

        return False
