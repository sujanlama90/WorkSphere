from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from accounts.models import User
from .models import Payment
from .serializers import PaymentHistorySerializer


class PaymentHistoryView(ListAPIView):

    serializer_class = PaymentHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        user = self.request.user

        queryset = Payment.objects.select_related(
            'project',
            'client',
        ).order_by('-created_at')

        if user.role == User.Role.ADMIN:
            return queryset

        if user.role == User.Role.PROJECT_MANAGER:
            return queryset.filter(
                project__project_manager=user,
                project__is_archived=False
            )

        if user.role == User.Role.CLIENT:
            return queryset.filter(
                client=user,
                project__client_user=user,
            )

        raise PermissionDenied(
            "You do not have permission to view payment history."
        )
