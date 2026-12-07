import csv
from datetime import date
from decimal import Decimal
from io import StringIO

from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase, APIClient

from accounts.models import User
from clients.models import Client
from payments.models import Payment
from projects.models import Project


class PaymentReportExportTests(APITestCase):

    def setUp(self):

        self.api_client = APIClient()

        self.admin = User.objects.create_user(
            username='payment_report_admin',
            email='payment_report_admin@test.com',
            password='testpass123',
            role='ADMIN'
        )

        self.manager = User.objects.create_user(
            username='payment_report_manager',
            email='payment_report_manager@test.com',
            password='testpass123',
            role='PROJECT_MANAGER'
        )

        self.other_manager = User.objects.create_user(
            username='payment_report_other_manager',
            email='payment_report_other_manager@test.com',
            password='testpass123',
            role='PROJECT_MANAGER'
        )

        self.employee = User.objects.create_user(
            username='payment_report_employee',
            email='payment_report_employee@test.com',
            password='testpass123',
            role='EMPLOYEE'
        )

        self.client_user = User.objects.create_user(
            username='payment_report_client',
            email='payment_report_client@test.com',
            password='testpass123',
            role='CLIENT'
        )

        self.company = Client.objects.create(
            name='Payment Report Company',
            contact_person='Test Contact',
            email='payment-company@test.com',
            phone='9800000000',
            address='Kathmandu'
        )

        self.project1 = Project.objects.create(
            name='Payment Project One',
            description='First payment report project',
            client=self.company,
            project_manager=self.manager,
            start_date=date(2026, 11, 20),
            deadline=date(2026, 12, 20),
            total_amount=Decimal('100000.00'),
            advance_percentage=Decimal('30.00'),
            status='IN_PROGRESS',
            priority='HIGH'
        )

        self.project2 = Project.objects.create(
            name='Payment Project Two',
            description='Second payment report project',
            client=self.company,
            project_manager=self.other_manager,
            start_date=date(2026, 11, 20),
            deadline=date(2026, 12, 30),
            total_amount=Decimal('50000.00'),
            advance_percentage=Decimal('40.00'),
            status='PLANNING',
            priority='MEDIUM'
        )

        # Project One: one paid, one pending and one failed payment.
        Payment.objects.create(
            project=self.project1,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal('30000.00'),
            status=Payment.PaymentStatus.PAID,
            transaction_code='PAID-001'
        )

        Payment.objects.create(
            project=self.project1,
            client=self.client_user,
            payment_type=Payment.PaymentType.FINAL,
            amount=Decimal('10000.00'),
            status=Payment.PaymentStatus.PENDING
        )

        Payment.objects.create(
            project=self.project1,
            client=self.client_user,
            payment_type=Payment.PaymentType.FINAL,
            amount=Decimal('5000.00'),
            status=Payment.PaymentStatus.FAILED
        )

        # Project Two: fully paid.
        Payment.objects.create(
            project=self.project2,
            client=self.client_user,
            payment_type=Payment.PaymentType.FULL,
            amount=Decimal('50000.00'),
            status=Payment.PaymentStatus.PAID,
            transaction_code='PAID-002'
        )

        self.url = reverse('export-payment-report')

    def authenticate(self, user):

        self.api_client.force_authenticate(
            user=user
        )

    def get_csv_rows(self, response):

        content = response.content.decode('utf-8')

        return list(
            csv.reader(StringIO(content))
        )

    def test_admin_can_export_all_project_payment_summaries(self):

        self.authenticate(self.admin)

        response = self.api_client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response['Content-Type'],
            'text/csv'
        )

        self.assertIn(
            'attachment; filename="payment_report.csv"',
            response['Content-Disposition']
        )

        rows = self.get_csv_rows(response)

        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][0], 'Project ID')

        project1_rows = [
            row for row in rows[1:]
            if row[1] == self.project1.name
        ]

        project2_rows = [
            row for row in rows[1:]
            if row[1] == self.project2.name
        ]

        self.assertEqual(len(project1_rows), 1)
        self.assertEqual(len(project2_rows), 1)

        project1_row = project1_rows[0]

        self.assertEqual(project1_row[4], '100000.00')
        self.assertEqual(project1_row[5], '30.00')
        self.assertEqual(project1_row[6], '30000.00')
        self.assertEqual(project1_row[7], '30000.00')
        self.assertEqual(project1_row[8], '0.00')
        self.assertEqual(project1_row[9], '0.00')
        self.assertEqual(project1_row[10], '30000.00')
        self.assertEqual(project1_row[11], '70000.00')
        self.assertEqual(project1_row[12], '10000.00')
        self.assertEqual(project1_row[13], '5000.00')
        self.assertEqual(project1_row[14], '3')
        self.assertEqual(project1_row[15], '1')
        self.assertEqual(project1_row[16], '1')
        self.assertEqual(project1_row[17], '1')
        self.assertEqual(project1_row[18], 'PARTIALLY_PAID')

        project2_row = project2_rows[0]

        self.assertEqual(project2_row[6], '20000.00')
        self.assertEqual(project2_row[7], '0.00')
        self.assertEqual(project2_row[8], '50000.00')
        self.assertEqual(project2_row[10], '50000.00')
        self.assertEqual(project2_row[11], '0.00')
        self.assertEqual(project2_row[18], 'FULLY_PAID')

    def test_manager_can_export_only_own_project_payment_summary(self):

        self.authenticate(self.manager)

        response = self.api_client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        rows = self.get_csv_rows(response)

        self.assertEqual(len(rows), 2)

        project_names = [
            row[1] for row in rows[1:]
        ]

        self.assertIn(
            self.project1.name,
            project_names
        )

        self.assertNotIn(
            self.project2.name,
            project_names
        )

    def test_employee_cannot_export_payment_report(self):

        self.authenticate(self.employee)

        response = self.api_client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_client_cannot_export_payment_report(self):

        self.authenticate(self.client_user)

        response = self.api_client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_unauthenticated_user_cannot_export_payment_report(self):

        response = self.api_client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
