
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from django.urls import reverse

from audit_logs.models import AuditLog
from accounts.models import User


class AuditLogAPITestCase(APITestCase):

    def setUp(self):

        # Create Admin user
        self.admin = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            password='Admin123!',
            role='ADMIN',
            is_active=True
        )

        # Create Project Manager
        self.manager = User.objects.create_user(
            username='manager',
            email='manager@example.com',
            password='Manager123!',
            role='PROJECT_MANAGER',
            is_active=True
        )

        # Create Employee
        self.employee = User.objects.create_user(
            username='employee',
            email='employee@example.com',
            password='Employee123!',
            role='EMPLOYEE',
            is_active=True
        )

        # Create Client
        self.client_user = User.objects.create_user(
            username='client',
            email='client@example.com',
            password='Client123!',
            role='CLIENT',
            is_active=True
        )

        # Create sample audit logs
        self.admin_log = AuditLog.objects.create(
            user=self.admin,
            action='CREATE',
            model_name='Project',
            object_id='1',
            description='Created project.'
        )

        self.manager_log = AuditLog.objects.create(
            user=self.manager,
            action='UPDATE',
            model_name='Project',
            object_id='2',
            description='Updated project.'
        )

        self.employee_log = AuditLog.objects.create(
            user=self.employee,
            action='UPDATE',
            model_name='Task',
            object_id='3',
            description='Updated task.'
        )

        self.client_log = AuditLog.objects.create(
            user=self.client_user,
            action='CREATE',
            model_name='ProjectRequest',
            object_id='4',
            description='Created project request.'
        )

        self.url = reverse('audit-log-list')

    def authenticate(self, user):

        refresh = RefreshToken.for_user(user)

        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}'
        )

    # ADMIN TESTS

    def test_admin_can_view_all_audit_logs(self):

        self.authenticate(self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 4)

    # PROJECT MANAGER TESTS

    def test_manager_can_view_only_own_audit_logs(self):

        self.authenticate(self.manager)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

        self.assertEqual(
            response.data['results'][0]['user'],
            self.manager.id
        )

    # EMPLOYEE TESTS

    def test_employee_can_view_only_own_audit_logs(self):

        self.authenticate(self.employee)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

        self.assertEqual(
            response.data['results'][0]['user'],
            self.employee.id
        )

    # CLIENT TESTS

    def test_client_can_view_only_own_audit_logs(self):

        self.authenticate(self.client_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

        self.assertEqual(
            response.data['results'][0]['username'],
            'client'
        )

    # AUTHENTICATION TEST

    def test_unauthenticated_user_cannot_view_audit_logs(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # READ-ONLY TEST

    def test_audit_logs_are_read_only(self):

        self.authenticate(self.admin)

        response = self.client.post(
            self.url,
            {
                'action': 'CREATE',
                'model_name': 'Project',
                'description': 'Test log'
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED
        )

    # USER DELETION TEST

    def test_audit_log_remains_after_user_deletion(self):

        manager_log_id = self.manager_log.id

        # Delete manager
        self.manager.delete()

        # Authenticate as admin
        self.authenticate(self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        # Find deleted user's audit log
        deleted_user_log = next(
            (
                item for item in response.data['results']
                if item['id'] == manager_log_id
            ),
            None
        )

        self.assertIsNotNone(deleted_user_log)

        self.assertIsNone(deleted_user_log['user'])

        self.assertIsNone(deleted_user_log['username'])
