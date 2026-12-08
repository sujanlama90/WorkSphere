import csv
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import HttpResponse

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from payments.models import Payment
from projects.models import Project
from audit_logs.utils import create_audit_log


def format_amount(value):
    """Return monetary values with exactly two decimal places for CSV."""
    return f'{value:.2f}'


class PaymentReportExportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if user.role == 'ADMIN':

            projects = Project.objects.all()

        elif user.role == 'PROJECT_MANAGER':

            projects = Project.objects.filter(
                project_manager=user,
                is_archived=False
            )

        else:

            raise PermissionDenied(
                "You do not have permission to export payment reports."
            )

        projects = projects.select_related(
            'client',
            'project_manager'
        ).annotate(
            advance_paid_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PAID,
                    payments__payment_type=Payment.PaymentType.ADVANCE
                )
            ),
            full_paid_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PAID,
                    payments__payment_type=Payment.PaymentType.FULL
                )
            ),
            final_paid_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PAID,
                    payments__payment_type=Payment.PaymentType.FINAL
                )
            ),
            paid_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PAID
                )
            ),
            pending_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PENDING
                )
            ),
            failed_amount=Sum(
                'payments__amount',
                filter=Q(
                    payments__status=Payment.PaymentStatus.FAILED
                )
            ),
            total_payment_count=Count(
                'payments',
                distinct=True
            ),
            paid_count=Count(
                'payments',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PAID
                ),
                distinct=True
            ),
            pending_count=Count(
                'payments',
                filter=Q(
                    payments__status=Payment.PaymentStatus.PENDING
                ),
                distinct=True
            ),
            failed_count=Count(
                'payments',
                filter=Q(
                    payments__status=Payment.PaymentStatus.FAILED
                ),
                distinct=True
            )
        ).order_by('id')

        response = HttpResponse(
            content_type='text/csv'
        )

        response['Content-Disposition'] = (
            'attachment; filename="payment_report.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'Project ID',
            'Project Name',
            'Client Company',
            'Project Manager',
            'Project Total Amount',
            'Advance Percentage',
            'Expected Advance Amount',
            'Advance Paid',
            'Full Paid',
            'Final Paid',
            'Total Paid',
            'Remaining Balance',
            'Pending Amount',
            'Failed Amount',
            'Total Payments',
            'Paid Payments',
            'Pending Payments',
            'Failed Payments',
            'Payment Status'
        ])

        exported_count = 0

        for project in projects.iterator():

            advance_paid_amount = (
                project.advance_paid_amount
                if project.advance_paid_amount is not None
                else Decimal('0.00')
            )

            full_paid_amount = (
                project.full_paid_amount
                if project.full_paid_amount is not None
                else Decimal('0.00')
            )

            final_paid_amount = (
                project.final_paid_amount
                if project.final_paid_amount is not None
                else Decimal('0.00')
            )

            paid_amount = (
                project.paid_amount
                if project.paid_amount is not None
                else Decimal('0.00')
            )

            pending_amount = (
                project.pending_amount
                if project.pending_amount is not None
                else Decimal('0.00')
            )

            failed_amount = (
                project.failed_amount
                if project.failed_amount is not None
                else Decimal('0.00')
            )

            expected_advance_amount = (
                project.total_amount
                * project.advance_percentage
                / Decimal('100')
            ).quantize(Decimal('0.01'))

            remaining_balance = max(
                project.total_amount - paid_amount,
                Decimal('0.00')
            )

            if (
                project.total_amount > 0
                and paid_amount >= project.total_amount
            ):
                payment_status = 'FULLY_PAID'

            elif paid_amount > 0:
                payment_status = 'PARTIALLY_PAID'

            elif project.pending_count > 0:
                payment_status = 'PAYMENT_PENDING'

            elif project.failed_count > 0:
                payment_status = 'PAYMENT_FAILED'

            else:
                payment_status = 'NOT_PAID'

            writer.writerow([
                project.id,
                project.name,
                project.client.name if project.client else '',
                (
                    project.project_manager.username
                    if project.project_manager else ''
                ),
                format_amount(project.total_amount),
                project.advance_percentage,
                format_amount(expected_advance_amount),
                format_amount(advance_paid_amount),
                format_amount(full_paid_amount),
                format_amount(final_paid_amount),
                format_amount(paid_amount),
                format_amount(remaining_balance),
                format_amount(pending_amount),
                format_amount(failed_amount),
                project.total_payment_count,
                project.paid_count,
                project.pending_count,
                project.failed_count,
                payment_status
            ])

            exported_count += 1

        create_audit_log(
            request=request,
            action='EXPORT',
            instance=projects.first() if exported_count else user,
            description=(
                f"Exported payment report containing "
                f"{exported_count} projects by '{user.username}'."
            )
        )

        return response
