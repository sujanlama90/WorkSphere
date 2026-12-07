from django.urls import path
from .views import (
    ProjectReportExportView,
    TaskReportExportView,
    EmployeePerformanceReportExportView
)
urlpatterns = [
    path('projects/',ProjectReportExportView.as_view(),name='export-projects-report'),
    path('tasks/',TaskReportExportView.as_view(),name='export-tasks-report'),
    path(
    'employees/performance/',
    EmployeePerformanceReportExportView.as_view(),
    name='export-employee-performance-report'
),
]
