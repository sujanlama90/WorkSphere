from django.urls import path

from .views import (
    ProjectReportExportView,
    TaskReportExportView,
    EmployeePerformanceReportExportView
)
from .payment_views import PaymentReportExportView


urlpatterns = [
    path(
        'projects/',
        ProjectReportExportView.as_view(),
        name='export-projects-report'
    ),
    path(
        'tasks/',
        TaskReportExportView.as_view(),
        name='export-tasks-report'
    ),
    path(
        'employees/performance/',
        EmployeePerformanceReportExportView.as_view(),
        name='export-employee-performance-report'
    ),
    path(
        'payments/',
        PaymentReportExportView.as_view(),
        name='export-payment-report'
    ),
]
