
from django.urls import reverse
from django.core import mail
from django.core.cache import cache
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from unittest.mock import patch

from rest_framework.test import APITestCase
from rest_framework import status

from .models import User


# =====================================================
# ACCOUNTS API TESTS
# =====================================================

class AccountsAPITestCase(APITestCase):

    def setUp(self):

        cache.clear()

        self.password = "WorkSphere@2026Strong"

        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

    # -------------------------
    # Registration Tests
    # -------------------------

    def test_user_registration_success(self):

        url = reverse('register')

        data = {
            "username": "newuser",
            "email": "new@example.com",
            "first_name": "New",
            "last_name": "User",
            "password": self.password,
            "confirm_password": self.password,
            "phone": "9800000000",
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        user = User.objects.get(username="newuser")

        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertTrue(user.check_password(self.password))

    def test_duplicate_email_registration(self):

        url = reverse('register')

        data = {
            "username": "anotheruser",
            "email": "test@example.com",
            "password": self.password,
            "confirm_password": self.password,
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_password_mismatch_registration(self):

        url = reverse('register')

        data = {
            "username": "newuser2",
            "email": "new2@example.com",
            "password": self.password,
            "confirm_password": "DifferentPassword@123",
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # -------------------------
    # Login Tests
    # -------------------------

    def test_login_success(self):

        url = reverse('login')

        data = {
            "username": "testuser",
            "password": self.password,
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_invalid_password(self):

        url = reverse('login')

        data = {
            "username": "testuser",
            "password": "WrongPassword123!",
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_inactive_user_cannot_login(self):

        self.user.is_active = False
        self.user.save()

        url = reverse('login')

        data = {
            "username": "testuser",
            "password": self.password,
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # -------------------------
    # Profile Tests
    # -------------------------

    def test_user_can_view_own_profile(self):

        self.client.force_authenticate(user=self.user)

        url = reverse('profile')

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data['username'],
            'testuser'
        )

    def test_user_can_update_own_profile(self):

        self.client.force_authenticate(user=self.user)

        url = reverse('profile')

        data = {
            "first_name": "Updated",
            "last_name": "Name",
        }

        response = self.client.patch(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.first_name,
            "Updated"
        )

    def test_unauthenticated_user_cannot_view_profile(self):

        url = reverse('profile')

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # -------------------------
    # Change Password Tests
    # -------------------------

    def test_change_password_success(self):

        self.client.force_authenticate(user=self.user)

        url = reverse('change-password')

        new_password = "NewWorkSphere@2026Strong"

        data = {
            "old_password": self.password,
            "new_password": new_password,
            "confirm_new_password": new_password,
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(new_password)
        )

    def test_change_password_wrong_old_password(self):

        self.client.force_authenticate(user=self.user)

        url = reverse('change-password')

        data = {
            "old_password": "WrongPassword123!",
            "new_password": "NewWorkSphere@2026Strong",
            "confirm_new_password": "NewWorkSphere@2026Strong",
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_change_password_mismatch(self):

        self.client.force_authenticate(user=self.user)

        url = reverse('change-password')

        data = {
            "old_password": self.password,
            "new_password": "NewWorkSphere@2026Strong",
            "confirm_new_password": "DifferentPassword@2026",
        }

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )


# =====================================================
# USER MANAGEMENT API TESTS
# =====================================================

class UserManagementAPITestCase(APITestCase):

    def setUp(self):

        cache.clear()

        self.password = "WorkSphere@2026Strong"

        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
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

    def test_admin_can_view_users(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse('users-list')
        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_employee_cannot_view_users(self):

        self.client.force_authenticate(user=self.employee)

        url = reverse('users-list')
        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_admin_can_update_user_role(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'users-detail',
            kwargs={'pk': self.employee.id}
        )

        data = {
            "role": User.Role.PROJECT_MANAGER
        }

        response = self.client.patch(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.employee.refresh_from_db()

        self.assertEqual(
            self.employee.role,
            User.Role.PROJECT_MANAGER
        )

    def test_admin_cannot_deactivate_own_account(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'users-detail',
            kwargs={'pk': self.admin.id}
        )

        response = self.client.patch(
            url,
            {"is_active": False}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_admin_cannot_change_own_role(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'users-detail',
            kwargs={'pk': self.admin.id}
        )

        response = self.client.patch(
            url,
            {"role": User.Role.EMPLOYEE}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_admin_cannot_delete_last_active_admin(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'users-detail',
            kwargs={'pk': self.admin.id}
        )

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_admin_cannot_delete_superuser(self):

        superuser = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            password=self.password,
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'users-detail',
            kwargs={'pk': superuser.id}
        )

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )


# =====================================================
# FORGOT PASSWORD AND RESET PASSWORD TESTS
# =====================================================

class PasswordResetAPITestCase(APITestCase):

    def setUp(self):

        # Important: clear throttle cache before every test.
        cache.clear()

        self.password = "WorkSphere@2026Strong"

        self.user = User.objects.create_user(
            username="resetuser",
            email="reset@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

    # -------------------------
    # Forgot Password Tests
    # -------------------------

    def test_forgot_password_success(self):

        url = reverse('forgot-password')

        response = self.client.post(
            url,
            {"email": "reset@example.com"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertIn(
            "Reset Your WorkSphere Password",
            mail.outbox[0].subject
        )

    def test_forgot_password_unknown_email(self):

        url = reverse('forgot-password')

        response = self.client.post(
            url,
            {"email": "unknown@example.com"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(mail.outbox), 0)

    # -------------------------
    # Reset Password Helper
    # -------------------------

    def get_reset_data(self):

        uid = urlsafe_base64_encode(
            force_bytes(self.user.pk)
        )

        token = default_token_generator.make_token(
            self.user
        )

        new_password = "NewWorkSphere@2026Strong"

        return {
            "uid": uid,
            "token": token,
            "new_password": new_password,
            "confirm_new_password": new_password,
        }

    # -------------------------
    # Reset Password Tests
    # -------------------------

    def test_reset_password_success(self):

        url = reverse('reset-password')

        data = self.get_reset_data()

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(
                "NewWorkSphere@2026Strong"
            )
        )

    def test_reset_password_invalid_token(self):

        url = reverse('reset-password')

        data = self.get_reset_data()
        data["token"] = "invalid-token"

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_reset_password_password_mismatch(self):

        url = reverse('reset-password')

        data = self.get_reset_data()

        data["confirm_new_password"] = "DifferentPassword@2026"

        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_reset_password_token_cannot_be_reused(self):

        url = reverse('reset-password')

        data = self.get_reset_data()

        first_response = self.client.post(url, data)

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK
        )

        second_response = self.client.post(url, data)

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST
        )


# =====================================================
# API THROTTLING TESTS
# =====================================================

class AccountThrottlingAPITestCase(APITestCase):

    def setUp(self):

        # Each throttling test starts with a clean cache.
        cache.clear()

    # -------------------------
    # Login Throttling Test
    # -------------------------

    def test_login_throttling(self):

        url = reverse('login')

        data = {
            "username": "unknownuser",
            "password": "WrongPassword123!",
        }

        # First 5 requests should not be throttled.
        for _ in range(5):

            response = self.client.post(url, data)

            self.assertNotEqual(
                response.status_code,
                status.HTTP_429_TOO_MANY_REQUESTS
            )

        # 6th request should be throttled.
        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS
        )

    # -------------------------
    # Registration Throttling Test
    # -------------------------

    def test_register_throttling(self):

        url = reverse('register')

        data = {
            "username": "newuser",
            "email": "new@example.com",
            "password": "WorkSphere@2026Strong",
            "confirm_password": "WorkSphere@2026Strong",
        }

        # First 5 requests should not be throttled.
        for _ in range(5):

            response = self.client.post(url, data)

            self.assertNotEqual(
                response.status_code,
                status.HTTP_429_TOO_MANY_REQUESTS
            )

        # 6th request should be throttled.
        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS
        )

    # -------------------------
    # Forgot Password Throttling Test
    # -------------------------

    def test_forgot_password_throttling(self):

        url = reverse('forgot-password')

        data = {
            "email": "unknown@example.com",
        }

        # First 3 requests should not be throttled.
        for _ in range(3):

            response = self.client.post(url, data)

            self.assertNotEqual(
                response.status_code,
                status.HTTP_429_TOO_MANY_REQUESTS
            )

        # 4th request should be throttled.
        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS
        )

    # -------------------------
    # Reset Password Throttling Test
    # -------------------------

    def test_reset_password_throttling(self):

        url = reverse('reset-password')

        data = {
            "uid": "invalid-uid",
            "token": "invalid-token",
            "new_password": "NewWorkSphere@2026Strong",
            "confirm_new_password": "NewWorkSphere@2026Strong",
        }

        # First 5 requests should not be throttled.
        for _ in range(5):

            response = self.client.post(url, data)

            self.assertNotEqual(
                response.status_code,
                status.HTTP_429_TOO_MANY_REQUESTS
            )

        # 6th request should be throttled.
        response = self.client.post(url, data)

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS
        )



# =====================================================
# GOOGLE LOGIN PIPELINE TESTS
# =====================================================

class GoogleLoginAPITestCase(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse('google-login')
        self.google_payload = {
            'email': 'new.google@example.com',
            'email_verified': True,
            'given_name': 'Google',
            'family_name': 'User',
        }

    @patch('accounts.google_views.verify_google_credential')
    def test_first_google_login_creates_client_account(self, verify):
        verify.return_value = self.google_payload

        response = self.client.post(
            self.url,
            {'credential': 'valid-google-id-token'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        user = User.objects.get(email='new.google@example.com')
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertIsNone(user.client)
        self.assertFalse(user.has_usable_password())

    @patch('accounts.google_views.verify_google_credential')
    def test_google_login_reuses_existing_manual_account_case_insensitively(self, verify):
        existing = User.objects.create_user(
            username='manualemployee',
            email='New.Google@Example.com',
            password='ExistingPassword@2026',
            role=User.Role.EMPLOYEE,
        )
        verify.return_value = self.google_payload

        response = self.client.post(
            self.url,
            {'credential': 'valid-google-id-token'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(User.objects.filter(email__iexact='new.google@example.com').count(), 1)

        existing.refresh_from_db()
        self.assertEqual(existing.role, User.Role.EMPLOYEE)
        self.assertTrue(existing.check_password('ExistingPassword@2026'))

    @patch('accounts.google_views.verify_google_credential')
    def test_google_login_does_not_allow_unverified_email(self, verify):
        verify.return_value = {
            **self.google_payload,
            'email_verified': False,
        }

        response = self.client.post(
            self.url,
            {'credential': 'unverified-google-id-token'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email='new.google@example.com').exists())

    @patch('accounts.google_views.verify_google_credential')
    def test_inactive_existing_account_cannot_google_login(self, verify):
        user = User.objects.create_user(
            username='inactivegoogle',
            email='new.google@example.com',
            password='ExistingPassword@2026',
            role=User.Role.CLIENT,
            is_active=False,
        )
        verify.return_value = self.google_payload

        response = self.client.post(
            self.url,
            {'credential': 'valid-google-id-token'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(User.objects.filter(email__iexact='new.google@example.com').count(), 1)
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    @patch('accounts.google_views.verify_google_credential')
    def test_invalid_google_token_is_rejected(self, verify):
        verify.side_effect = ValueError('Invalid Google credential.')

        response = self.client.post(
            self.url,
            {'credential': 'invalid-token'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email='new.google@example.com').exists())
