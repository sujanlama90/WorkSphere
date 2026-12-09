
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
from .pipeline import (
    associate_by_email,
    create_worksphere_user,
    require_verified_google_email,
)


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
# GOOGLE SOCIAL AUTH PIPELINE TESTS
# =====================================================

class GoogleSocialAuthPipelineTests(APITestCase):

    def setUp(self):
        cache.clear()

        class GoogleBackend:
            name = "google-oauth2"

        self.backend = GoogleBackend()

    def test_existing_manual_account_is_reused_by_case_insensitive_email(self):
        existing = User.objects.create_user(
            username="manualemployee",
            email="Google.User@example.com",
            password="ExistingPassword@2026",
            role=User.Role.EMPLOYEE,
        )

        result = associate_by_email(
            strategy=None,
            details={"email": "google.user@example.com"},
            backend=self.backend,
            uid="google-uid-1",
        )

        self.assertEqual(result["user"].pk, existing.pk)
        existing.refresh_from_db()
        self.assertEqual(existing.role, User.Role.EMPLOYEE)
        self.assertTrue(existing.check_password("ExistingPassword@2026"))

    def test_different_google_email_does_not_reuse_session_admin(self):
        admin = User.objects.create_user(
            username="sessionadmin",
            email="admin@example.com",
            password="AdminPassword@2026",
            role=User.Role.ADMIN,
            is_staff=True,
        )

        result = associate_by_email(
            strategy=None,
            details={"email": "brand.new.google@example.com"},
            backend=self.backend,
            uid="new-google-uid",
            user=admin,
        )

        self.assertIsNone(result["user"])
        admin.refresh_from_db()
        self.assertEqual(admin.role, User.Role.ADMIN)

    def test_matching_google_email_can_reuse_session_user(self):
        existing = User.objects.create_user(
            username="matchinguser",
            email="matching@example.com",
            password="ExistingPassword@2026",
            role=User.Role.CLIENT,
        )

        result = associate_by_email(
            strategy=None,
            details={"email": "matching@example.com"},
            backend=self.backend,
            uid="matching-google-uid",
            user=existing,
        )

        self.assertEqual(result["user"].pk, existing.pk)
        existing.refresh_from_db()
        self.assertEqual(existing.role, User.Role.CLIENT)

    def test_first_google_account_is_created_as_client_without_company(self):
        result = create_worksphere_user(
            strategy=None,
            details={
                "email": "first.google@example.com",
                "first_name": "Google",
                "last_name": "Client",
            },
            backend=self.backend,
            username="first.google",
        )

        user = result["user"]
        self.assertEqual(user.email, "first.google@example.com")
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertIsNone(user.client)
        self.assertFalse(user.has_usable_password())

    def test_existing_account_is_not_modified_by_create_pipeline(self):
        existing = User.objects.create_user(
            username="existingpm",
            email="existing.pm@example.com",
            password="ExistingPassword@2026",
            role=User.Role.PROJECT_MANAGER,
        )

        result = create_worksphere_user(
            strategy=None,
            details={"email": "existing.pm@example.com"},
            backend=self.backend,
            user=existing,
        )

        existing.refresh_from_db()
        self.assertEqual(result["user"].pk, existing.pk)
        self.assertEqual(existing.role, User.Role.PROJECT_MANAGER)
        self.assertTrue(existing.check_password("ExistingPassword@2026"))

    def test_unverified_google_email_is_rejected(self):
        from social_core.exceptions import AuthForbidden

        with self.assertRaises(AuthForbidden):
            require_verified_google_email(
                strategy=None,
                backend=self.backend,
                response={"email_verified": False},
                details={"email": "unverified@example.com"},
            )

    def test_verified_google_email_is_accepted(self):
        result = require_verified_google_email(
            strategy=None,
            backend=self.backend,
            response={"email_verified": True},
            details={"email": "verified@example.com"},
        )
        self.assertEqual(result, {})



class SocialLoginExchangeAPITestCase(APITestCase):

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="googleexchange",
            email="exchange@example.com",
            password=None,
            role=User.Role.CLIENT,
        )

    def test_exchange_returns_jwt_and_code_can_only_be_used_once(self):
        from .social_views import SOCIAL_LOGIN_CODE_PREFIX

        code = "single-use-test-code"
        cache.set(
            f"{SOCIAL_LOGIN_CODE_PREFIX}{code}",
            self.user.pk,
            timeout=90,
        )

        url = reverse("social-login-exchange")
        response = self.client.post(url, {"code": code}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        second_response = self.client.post(
            url,
            {"code": code},
            format="json",
        )
        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_exchange_rejects_unknown_code(self):
        response = self.client.post(
            reverse("social-login-exchange"),
            {"code": "unknown-code"},
            format="json",
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
