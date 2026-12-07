from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from clients.models import Client
from projects.models import Project


class PaymentProjectOwnershipTests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name='Shared Company',
            contact_person='Company Contact',
            email='shared@example.com',
            phone='9800000000',
            address='Kathmandu'
        )

        self.project_owner = User.objects.create_user(
            username='projectowner',
            email='projectowner@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.other_company_user = User.objects.create_user(
            username='othercompanyuser',
            email='othercompanyuser@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.manager = User.objects.create_user(
            username='ownershipmanager',
            email='ownershipmanager@example.com',
            password='TestPassword@123',
            role=User.Role.PROJECT_MANAGER
        )

        self.project = Project.objects.create(
            name='Assigned Client Project',
            client=self.company,
            client_user=self.project_owner,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=20),
            total_amount=Decimal('1000.00'),
            advance_percentage=Decimal('30.00')
        )

        self.url = reverse('initiate-esewa-payment')

    def test_other_user_in_same_company_cannot_pay_project(self):

        self.client.force_authenticate(user=self.other_company_user)

        response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'payment_type': 'FULL'
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )
