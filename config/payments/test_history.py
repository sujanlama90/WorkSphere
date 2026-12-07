from datetime import date, timedelta
from decimal import Decimal

from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from clients.models import Client
from projects.models import Project
from .models import Payment


class PaymentHistoryAPITests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name='History Company',
            contact_person='Test Contact',
            email='history-company@example.com',
            phone='9800000000',
            address='Kathmandu'
        )

        self.client_user = User.objects.create_user(
            username='historyclient',
            email='historyclient@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.other_client_user = User.objects.create_user(
            username='historyclient2',
            email='historyclient2@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.manager = User.objects.create_user(
            username='historymanager',
            email='historymanager@example.com',
            password='TestPassword@123',
            role=User.Role.PROJECT_MANAGER
        )

        self.employee = User.objects.create_user(
            username='historyemployee',
            email='historyemployee@example.com',
            password='TestPassword@123',
            role=User.Role.EMPLOYEE
        )

        self.project = Project.objects.create(
            name='Client One Project',
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=20),
            total_amount=Decimal('1000.00'),
            advance_percentage=Decimal('30.00')
        )

        self.other_project = Project.objects.create(
            name='Client Two Project',
            client=self.company,
            client_user=self.other_client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=20),
            total_amount=Decimal('2000.00'),
            advance_percentage=Decimal('30.00')
        )

        self.payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal('300.00'),
            status=Payment.PaymentStatus.PAID
        )

        self.other_payment = Payment.objects.create(
            project=self.other_project,
            client=self.other_client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal('600.00'),
            status=Payment.PaymentStatus.PAID
        )

        self.url = reverse('payment-history')

    def test_client_sees_only_own_payment_history(self):

        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.payment.id
        )

    def test_same_company_client_cannot_see_another_users_payments(self):

        self.client.force_authenticate(user=self.other_client_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.other_payment.id
        )

    def test_project_manager_sees_only_managed_project_payments(self):

        self.client.force_authenticate(user=self.manager)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_employee_cannot_view_payment_history(self):

        self.client.force_authenticate(user=self.employee)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_unauthenticated_user_cannot_view_payment_history(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
