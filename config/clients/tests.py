from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from accounts.models import User
from unittest.mock import patch
from notifications.models import Notification
from .models import Client, ClientJoinRequest


class ClientAPITestCase(APITestCase):

    def setUp(self):
        self.password = "WorkSphere@2026Strong"

        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

        self.manager = User.objects.create_user(
            username="manager",
            email="manager@example.com",
            password=self.password,
            role=User.Role.PROJECT_MANAGER,
        )

        self.employee = User.objects.create_user(
            username="employee",
            email="employee@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

        self.client_user = User.objects.create_user(
            username="clientuser",
            email="client@example.com",
            password=self.password,
            role=User.Role.CLIENT,
        )

        self.company = Client.objects.create(
            name="ABC Technologies",
            contact_person="Ram Sharma",
            email="ram@abc.com",
            phone="9800000000",
            address="Kathmandu, Nepal",
            description="Software company",
        )

        self.inactive_company = Client.objects.create(
            name="Inactive Technologies",
            contact_person="Test Person",
            email="inactive@example.com",
            phone="9800000001",
            address="Kathmandu, Nepal",
            description="Inactive company",
            is_active=False,
        )

        self.url = reverse('clients-list')

    # Create Tests

    def test_admin_can_create_client(self):
        self.client.force_authenticate(user=self.admin)

        data = {
            "name": "XYZ Technologies",
            "contact_person": "Hari Sharma",
            "email": "hari@xyz.com",
            "phone": "9811111111",
            "address": "Pokhara, Nepal",
            "description": "IT company",
        }

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Client.objects.filter(name="XYZ Technologies").exists()
        )

    def test_manager_can_create_client(self):
        self.client.force_authenticate(user=self.manager)

        data = {
            "name": "New Company",
            "contact_person": "Sita",
            "email": "sita@company.com",
            "phone": "9822222222",
            "address": "Lalitpur, Nepal",
        }

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_employee_cannot_create_client(self):
        self.client.force_authenticate(user=self.employee)

        data = {
            "name": "Test Company",
            "contact_person": "Test Person",
            "email": "test@company.com",
            "phone": "9800000000",
            "address": "Kathmandu",
        }

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_user_cannot_create_client(self):
        self.client.force_authenticate(user=self.client_user)

        data = {
            "name": "Client Created Company",
            "contact_person": "Test Person",
            "email": "clientcreated@example.com",
            "phone": "9800000000",
            "address": "Kathmandu",
        }

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # Read Tests

    def test_admin_can_view_clients(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_manager_can_view_clients(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_employee_cannot_view_clients(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_user_can_view_active_clients(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Client user should see only active companies
        self.assertEqual(response.data['count'], 1)

        company_names = [
            item['name']
            for item in response.data['results']
        ]

        self.assertIn("ABC Technologies", company_names)
        self.assertNotIn("Inactive Technologies", company_names)

        # Client user should receive only id and name
        self.assertTrue(
            all(
                set(item.keys()) == {'id', 'name'}
                for item in response.data['results']
            )
        )

    # Update Tests

    def test_manager_can_update_client(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.patch(url, {
            "name": "Updated ABC Technologies"
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.company.refresh_from_db()
        self.assertEqual(self.company.name, "Updated ABC Technologies")

    def test_employee_cannot_update_client(self):
        self.client.force_authenticate(user=self.employee)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.patch(url, {
            "name": "Updated Company"
        })

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_user_cannot_update_client(self):
        self.client.force_authenticate(user=self.client_user)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.patch(url, {
            "name": "Client Updated Company"
        })

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # Delete Tests

    def test_manager_cannot_delete_client(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.assertTrue(
            Client.objects.filter(id=self.company.id).exists()
        )

    def test_client_user_cannot_delete_client(self):
        self.client.force_authenticate(user=self.client_user)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.assertTrue(
            Client.objects.filter(id=self.company.id).exists()
        )

    def test_admin_can_delete_client(self):
        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'clients-detail',
            kwargs={'pk': self.company.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            Client.objects.filter(id=self.company.id).exists()
        )

    # Search, Filter and Ordering Tests

    def test_search_clients(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url, {'search': 'ABC'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_filter_inactive_clients(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            self.url,
            {'is_active': 'false'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_ordering_clients_by_name(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            self.url,
            {'ordering': 'name'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        names = [
            item['name']
            for item in response.data['results']
        ]

        self.assertEqual(names, sorted(names))


class ClientJoinRequestAPITestCase(APITestCase):

    def setUp(self):
        self.password = "WorkSphere@2026Strong"

        self.admin = User.objects.create_user(
            username="joinadmin",
            email="joinadmin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

        self.manager = User.objects.create_user(
            username="joinmanager",
            email="joinmanager@example.com",
            password=self.password,
            role=User.Role.PROJECT_MANAGER,
        )

        self.employee = User.objects.create_user(
            username="joinemployee",
            email="joinemployee@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

        self.client_user = User.objects.create_user(
            username="joinclient",
            email="joinclient@example.com",
            password=self.password,
            role=User.Role.CLIENT,
        )

        self.another_client = User.objects.create_user(
            username="anotherclient",
            email="anotherclient@example.com",
            password=self.password,
            role=User.Role.CLIENT,
        )

        self.company = Client.objects.create(
            name="ABC Technologies",
            contact_person="Ram Sharma",
            email="ram@abc.com",
            phone="9800000000",
            address="Kathmandu, Nepal",
        )

        self.inactive_company = Client.objects.create(
            name="Inactive Technologies",
            contact_person="Test Person",
            email="inactive@example.com",
            phone="9800000001",
            address="Kathmandu, Nepal",
            is_active=False,
        )

        self.url = reverse('join-requests-list')

    # Create Tests

    def test_client_can_submit_join_request(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.url,
            {'client': self.company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            ClientJoinRequest.objects.filter(
                user=self.client_user,
                client=self.company,
                status=ClientJoinRequest.Status.PENDING
            ).exists()
        )

    def test_client_cannot_submit_duplicate_pending_request(self):
        ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.url,
            {'client': self.company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_client_cannot_request_inactive_company(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.url,
            {'client': self.inactive_company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_non_client_cannot_submit_join_request(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.post(
            self.url,
            {'client': self.company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_manager_cannot_submit_join_request(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            {'client': self.company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_already_assigned_client_cannot_submit_request(self):
        self.client_user.client = self.company
        self.client_user.save(update_fields=['client'])

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.url,
            {'client': self.company.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # Read Tests

    def test_admin_can_view_all_join_requests(self):
        ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        ClientJoinRequest.objects.create(
            user=self.another_client,
            client=self.company
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 2)

    def test_client_can_view_only_own_join_requests(self):
        ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        ClientJoinRequest.objects.create(
            user=self.another_client,
            client=self.company
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

        self.assertEqual(
            response.data['results'][0]['client'],
            self.company.id
        )

    def test_employee_cannot_view_join_requests(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 0)

    # Review Tests

    @patch('clients.views.send_work_sphere_email')
    def test_admin_can_approve_join_request(self, mock_email):
        join_request = ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'join-requests-review',
            kwargs={'pk': join_request.id}
        )

        response = self.client.post(url, {
            'status': 'APPROVED',
            'admin_feedback': 'Welcome to ABC Technologies.'
        })

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.client_user.refresh_from_db()
        join_request.refresh_from_db()

        self.assertEqual(self.client_user.client, self.company)

        self.assertEqual(
            join_request.status,
            ClientJoinRequest.Status.APPROVED
        )

        self.assertEqual(
            join_request.reviewed_by,
            self.admin
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Company Join Request Approved"
            ).exists()
        )

        mock_email.assert_called_once()

    @patch('clients.views.send_work_sphere_email')
    def test_admin_can_reject_join_request(self, mock_email):
        join_request = ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'join-requests-review',
            kwargs={'pk': join_request.id}
        )

        response = self.client.post(url, {
            'status': 'REJECTED',
            'admin_feedback': 'Please provide more information.'
        })

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        join_request.refresh_from_db()
        self.client_user.refresh_from_db()

        self.assertEqual(
            join_request.status,
            ClientJoinRequest.Status.REJECTED
        )

        self.assertIsNone(self.client_user.client)

        self.assertEqual(
            join_request.admin_feedback,
            'Please provide more information.'
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Company Join Request Rejected"
            ).exists()
        )

        mock_email.assert_called_once()

    @patch('clients.views.send_work_sphere_email')
    def test_admin_cannot_approve_inactive_company_request(self, mock_email):
        join_request = ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.inactive_company
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'join-requests-review',
            kwargs={'pk': join_request.id}
        )

        response = self.client.post(url, {
            'status': 'APPROVED'
        })

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.client_user.refresh_from_db()

        self.assertIsNone(self.client_user.client)

        mock_email.assert_not_called()

    def test_manager_cannot_review_join_request(self):
        join_request = ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company
        )

        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'join-requests-review',
            kwargs={'pk': join_request.id}
        )

        response = self.client.post(url, {
            'status': 'APPROVED'
        })

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_already_reviewed_request_cannot_be_reviewed_again(self):
        join_request = ClientJoinRequest.objects.create(
            user=self.client_user,
            client=self.company,
            status=ClientJoinRequest.Status.REJECTED
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'join-requests-review',
            kwargs={'pk': join_request.id}
        )

        response = self.client.post(url, {
            'status': 'APPROVED'
        })

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
