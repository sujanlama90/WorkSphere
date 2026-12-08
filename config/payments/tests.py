
import base64
import json
import uuid

from decimal import Decimal
from datetime import date, timedelta
from unittest.mock import patch

from django.urls import reverse
from django.contrib.auth import get_user_model
from django.test import override_settings

from rest_framework.test import APITestCase
from rest_framework import status

from clients.models import Client
from projects.models import Project
from .models import Payment


User = get_user_model()


# ==================================================
# PAYMENT INITIATION TESTS
# ==================================================

class PaymentInitiationTests(APITestCase):

    def setUp(self):

        self.password = "TestPassword@123"

        self.company = Client.objects.create(
            name="Test Company",
            contact_person="Test Contact",
            email="testcompany@example.com",
            phone="9800000000",
            address="Kathmandu"
        )

        self.other_company = Client.objects.create(
            name="Other Company",
            contact_person="Other Contact",
            email="other@example.com",
            phone="9811111111",
            address="Pokhara"
        )

        self.client_user = User.objects.create_user(
            username="testclient",
            email="client@example.com",
            password=self.password,
            role="CLIENT",
            client=self.company
        )

        self.other_client = User.objects.create_user(
            username="otherclient",
            email="otherclient@example.com",
            password=self.password,
            role="CLIENT",
            client=self.other_company
        )

        self.manager = User.objects.create_user(
            username="testmanager",
            email="manager@example.com",
            password=self.password,
            role="PROJECT_MANAGER"
        )

        self.employee = User.objects.create_user(
            username="testemployee",
            email="employee@example.com",
            password=self.password,
            role="EMPLOYEE"
        )

        self.project = Project.objects.create(
            name="Test Project",
            description="Payment testing project",
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal("100000.00"),
            advance_percentage=Decimal("30.00")
        )

        self.url = reverse("initiate-esewa-payment")

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    @patch(
        "payments.views.generate_esewa_signature",
        return_value="test-signature"
    )
    def test_client_can_initiate_advance_payment(self, mock_signature):

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "ADVANCE"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(response.data["amount"], "30000.00")

        payment = Payment.objects.get(project=self.project)

        self.assertEqual(
            payment.status,
            Payment.PaymentStatus.PENDING
        )

        self.assertEqual(
            payment.payment_type,
            Payment.PaymentType.ADVANCE
        )

        mock_signature.assert_called_once()

    @patch(
        "payments.views.generate_esewa_signature",
        return_value="test-signature"
    )
    def test_client_can_initiate_full_payment(self, mock_signature):

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(response.data["amount"], "100000.00")

    def test_client_cannot_pay_other_company_project(self):

        self.authenticate(self.other_client)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_employee_cannot_initiate_payment(self):

        self.authenticate(self.employee)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_project_manager_cannot_initiate_payment(self):

        self.authenticate(self.manager)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_unauthenticated_user_cannot_initiate_payment(self):

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_invalid_payment_type_is_rejected(self):

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "INVALID"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_duplicate_pending_payment_is_rejected(self):

        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00")
        )

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FULL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

    def test_final_payment_requires_completed_project(self):

        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00"),
            status=Payment.PaymentStatus.PAID
        )

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FINAL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    @patch(
        "payments.views.generate_esewa_signature",
        return_value="test-signature"
    )
    def test_final_payment_amount_is_remaining_balance(
        self,
        mock_signature
    ):

        self.project.status = Project.Status.COMPLETED
        self.project.save(update_fields=["status"])

        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00"),
            status=Payment.PaymentStatus.PAID
        )

        self.authenticate(self.client_user)

        response = self.client.post(
            self.url,
            {
                "project": self.project.id,
                "payment_type": "FINAL"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(response.data["amount"], "70000.00")


# ==================================================
# ESEWA SUCCESS CALLBACK TESTS
# ==================================================

class EsewaSuccessCallbackTests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name="Callback Test Company",
            contact_person="Test Contact",
            email="callback@example.com",
            phone="9800000000",
            address="Kathmandu"
        )

        self.client_user = User.objects.create_user(
            username="callbackclient",
            email="callbackclient@example.com",
            password="TestPassword@123",
            role="CLIENT",
            client=self.company
        )

        self.manager = User.objects.create_user(
            username="callbackmanager",
            email="manager@example.com",
            password="TestPassword@123",
            role="PROJECT_MANAGER"
        )

        self.project = Project.objects.create(
            name="Callback Test Project",
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal("100000.00"),
            advance_percentage=Decimal("30.00")
        )

        self.payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00")
        )

        self.url = reverse("esewa-success")

    def create_callback_data(self, amount="30000.00"):

        callback_data = {
            "transaction_code": "TEST-TRANSACTION-001",
            "status": "COMPLETE",
            "total_amount": amount,
            "transaction_uuid": str(
                self.payment.transaction_uuid
            ),
            "product_code": "EPAYTEST",
            "signed_field_names": (
                "transaction_code,status,total_amount,"
                "transaction_uuid,product_code,signed_field_names"
            ),
            "signature": "test-signature"
        }

        encoded_data = base64.b64encode(
            json.dumps(callback_data).encode("utf-8")
        ).decode("utf-8")

        return encoded_data

    def verified_esewa_response(self):

        return {
            "product_code": "EPAYTEST",
            "transaction_uuid": str(self.payment.transaction_uuid),
            "total_amount": "30000.00",
            "status": "COMPLETE",
            "ref_id": "TEST-TRANSACTION-001"
        }

    @patch("payments.views.verify_esewa_transaction")
    @patch(
        "payments.views.verify_esewa_signature",
        return_value=True
    )
    def test_success_callback_marks_payment_as_paid(
        self,
        mock_signature,
        mock_esewa
    ):

        mock_esewa.return_value = self.verified_esewa_response()

        encoded_data = self.create_callback_data()

        response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PAID
        )

        self.assertEqual(
            self.payment.transaction_code,
            "TEST-TRANSACTION-001"
        )

        mock_signature.assert_called_once()
        mock_esewa.assert_called_once()

    @patch(
        "payments.views.verify_esewa_signature",
        return_value=False
    )
    def test_invalid_signature_is_rejected(self, mock_verify):

        encoded_data = self.create_callback_data()

        response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    @patch(
        "payments.views.verify_esewa_signature",
        return_value=True
    )
    def test_wrong_amount_is_rejected(self, mock_verify):

        encoded_data = self.create_callback_data("50000.00")

        response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    @patch("payments.views.verify_esewa_transaction")
    @patch(
        "payments.views.verify_esewa_signature",
        return_value=True
    )
    def test_duplicate_callback_does_not_process_payment_again(
        self,
        mock_signature,
        mock_esewa
    ):

        mock_esewa.return_value = self.verified_esewa_response()

        encoded_data = self.create_callback_data()

        first_response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        second_response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PAID
        )

        self.assertEqual(mock_esewa.call_count, 2)

    @patch("payments.views.verify_esewa_transaction")
    @patch(
        "payments.views.verify_esewa_signature",
        return_value=True
    )
    def test_unverified_esewa_transaction_keeps_payment_pending(
        self,
        mock_signature,
        mock_esewa
    ):

        mock_esewa.return_value = None

        encoded_data = self.create_callback_data()

        response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    @patch("payments.views.verify_esewa_transaction")
    @patch(
        "payments.views.verify_esewa_signature",
        return_value=True
    )
    def test_incomplete_esewa_transaction_keeps_payment_pending(
        self,
        mock_signature,
        mock_esewa
    ):

        mock_esewa.return_value = {
            **self.verified_esewa_response(),
            "status": "PENDING"
        }

        encoded_data = self.create_callback_data()

        response = self.client.get(
            self.url,
            {"data": encoded_data}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_202_ACCEPTED
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_missing_callback_data_is_rejected(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_invalid_base64_callback_is_rejected(self):

        response = self.client.get(
            self.url,
            {"data": "invalid-base64-data"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )


# ==================================================
# ESEWA FAILURE CALLBACK TESTS
# ==================================================

class EsewaFailureCallbackTests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name="Failure Test Company",
            contact_person="Test Contact",
            email="failure@example.com",
            phone="9800000000",
            address="Kathmandu"
        )

        self.client_user = User.objects.create_user(
            username="failureclient",
            email="failureclient@example.com",
            password="TestPassword@123",
            role="CLIENT",
            client=self.company
        )

        self.manager = User.objects.create_user(
            username="failuremanager",
            email="manager@example.com",
            password="TestPassword@123",
            role="PROJECT_MANAGER"
        )

        self.project = Project.objects.create(
            name="Failure Test Project",
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal("100000.00"),
            advance_percentage=Decimal("30.00")
        )

        self.payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00")
        )

        self.url = reverse("esewa-failure")

    def test_failure_callback_keeps_pending_payment_pending(self):

        response = self.client.get(
            self.url,
            {
                "transaction_uuid": str(
                    self.payment.transaction_uuid
                )
            }
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_failure_callback_does_not_change_paid_payment(self):

        self.payment.status = Payment.PaymentStatus.PAID
        self.payment.save(update_fields=["status"])

        response = self.client.get(
            self.url,
            {
                "transaction_uuid": str(
                    self.payment.transaction_uuid
                )
            }
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PAID
        )

    def test_failure_callback_rejects_missing_transaction_uuid(self):

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_failure_callback_returns_404_for_unknown_transaction(self):

        response = self.client.get(
            self.url,
            {
                "transaction_uuid": str(uuid.uuid4())
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_duplicate_failure_callback_keeps_payment_pending(self):

        transaction_uuid = str(self.payment.transaction_uuid)

        first_response = self.client.get(
            self.url,
            {"transaction_uuid": transaction_uuid}
        )

        second_response = self.client.get(
            self.url,
            {"transaction_uuid": transaction_uuid}
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )


# ==================================================
# MOCK PAYMENT VERIFICATION TESTS
# ==================================================

@override_settings(
    DEBUG=True,
    ENABLE_MOCK_PAYMENTS=True
)
class MockPaymentVerificationTests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name="Mock Test Company",
            contact_person="Test Contact",
            email="mockcompany@example.com",
            phone="9800000000",
            address="Kathmandu"
        )

        self.admin = User.objects.create_user(
            username="mockadmin",
            email="mockadmin@example.com",
            password="TestPassword@123",
            role="ADMIN"
        )

        self.client_user = User.objects.create_user(
            username="mockclient",
            email="mockclient@example.com",
            password="TestPassword@123",
            role="CLIENT",
            client=self.company
        )

        self.manager = User.objects.create_user(
            username="mockmanager",
            email="mockmanager@example.com",
            password="TestPassword@123",
            role="PROJECT_MANAGER"
        )

        self.project = Project.objects.create(
            name="Mock Payment Project",
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal("100000.00"),
            advance_percentage=Decimal("30.00")
        )

        self.payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00"),
            transaction_code="MOCK_PENDING",
        )

        self.url = reverse(
            "mock-payment-verify",
            kwargs={"payment_id": self.payment.id}
        )

    def test_admin_can_verify_mock_payment(self):

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(self.url)

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PAID
        )

        self.assertTrue(
            self.payment.transaction_code.startswith("MOCK-")
        )

        self.assertIsNotNone(self.payment.paid_at)

    def test_client_cannot_verify_mock_payment(self):

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(self.url)

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_project_manager_cannot_verify_mock_payment(self):

        self.client.force_authenticate(user=self.manager)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_unauthenticated_user_cannot_verify_mock_payment(self):

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_mock_verification_is_disabled_when_setting_is_false(self):

        with override_settings(ENABLE_MOCK_PAYMENTS=False):

            self.client.force_authenticate(user=self.admin)

            response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_mock_verification_is_disabled_when_debug_is_false(self):

        with override_settings(DEBUG=False):

            self.client.force_authenticate(user=self.admin)

            response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.PaymentStatus.PENDING
        )

    def test_already_paid_payment_is_not_processed_again(self):

        self.payment.status = Payment.PaymentStatus.PAID
        self.payment.transaction_code = "MOCK-ALREADY-PAID"
        self.payment.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(self.url)

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            self.payment.transaction_code,
            "MOCK-ALREADY-PAID"
        )

    def test_unknown_payment_returns_404(self):

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            "mock-payment-verify",
            kwargs={"payment_id": 999999}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    @patch("payments.views.generate_esewa_signature", return_value="test-signature")
    @override_settings(DEBUG=True, ENABLE_MOCK_PAYMENTS=True)
    def test_client_can_create_mock_advance_payment_without_redirect(self, mock_signature):
        self.payment.status = Payment.PaymentStatus.FAILED
        self.payment.save(update_fields=["status"])
        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(
            reverse("initiate-esewa-payment"),
            {
                "project": self.project.id,
                "payment_type": "ADVANCE",
                "gateway": "MOCK",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["mock_payment"])
        payment = Payment.objects.get(id=response.data["payment_id"])
        self.assertEqual(payment.status, Payment.PaymentStatus.PENDING)
        self.assertEqual(payment.transaction_code, "MOCK_PENDING")
        mock_signature.assert_not_called()

    @override_settings(DEBUG=True, ENABLE_MOCK_PAYMENTS=True)
    def test_mock_verification_rejects_regular_esewa_pending_transaction(self):
        payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00"),
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse("mock-payment-verify", kwargs={"payment_id": payment.id})
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.PaymentStatus.PENDING)


# ==================================================
# CLIENT PAYMENT STATUS CHECK TESTS
# ==================================================

class EsewaPaymentStatusCheckTests(APITestCase):

    def setUp(self):
        self.company = Client.objects.create(
            name="Status Check Company",
            contact_person="Test Contact",
            email="status-company@example.com",
            phone="9800000000",
            address="Kathmandu"
        )
        self.other_company = Client.objects.create(
            name="Other Status Company",
            contact_person="Other Contact",
            email="other-status@example.com",
            phone="9811111111",
            address="Pokhara"
        )
        self.client_user = User.objects.create_user(
            username="statusclient",
            email="statusclient@example.com",
            password="TestPassword@123",
            role="CLIENT",
            client=self.company
        )
        self.other_client = User.objects.create_user(
            username="otherstatusclient",
            email="otherstatusclient@example.com",
            password="TestPassword@123",
            role="CLIENT",
            client=self.other_company
        )
        self.manager = User.objects.create_user(
            username="statusmanager",
            email="statusmanager@example.com",
            password="TestPassword@123",
            role="PROJECT_MANAGER"
        )
        self.project = Project.objects.create(
            name="Status Check Project",
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal("100000.00"),
            advance_percentage=Decimal("30.00")
        )
        self.payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("30000.00")
        )
        self.url = reverse(
            "verify-esewa-payment",
            kwargs={"payment_id": self.payment.id}
        )

    def test_client_can_verify_completed_payment(self):
        self.client.force_authenticate(user=self.client_user)
        with patch("payments.views.verify_esewa_transaction") as verify:
            verify.return_value = {
                "product_code": "EPAYTEST",
                "transaction_uuid": str(self.payment.transaction_uuid),
                "total_amount": "30000.00",
                "status": "COMPLETE",
                "ref_id": "ESEWA-REF-123",
            }
            response = self.client.post(self.url)

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.payment.status, Payment.PaymentStatus.PAID)
        self.assertEqual(self.payment.transaction_code, "ESEWA-REF-123")

    def test_not_found_marks_transaction_failed_for_retry(self):
        self.client.force_authenticate(user=self.client_user)
        with patch("payments.views.verify_esewa_transaction") as verify:
            verify.return_value = {
                "product_code": "EPAYTEST",
                "transaction_uuid": str(self.payment.transaction_uuid),
                "total_amount": "30000.00",
                "status": "NOT_FOUND",
                "ref_id": None,
            }
            response = self.client.post(self.url)

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.payment.status, Payment.PaymentStatus.FAILED)

    def test_canceled_transaction_is_failed(self):
        self.client.force_authenticate(user=self.client_user)
        with patch("payments.views.verify_esewa_transaction") as verify:
            verify.return_value = {
                "product_code": "EPAYTEST",
                "transaction_uuid": str(self.payment.transaction_uuid),
                "total_amount": "30000.00",
                "status": "CANCELED",
                "ref_id": "CANCEL-123",
            }
            response = self.client.post(self.url)

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.payment.status, Payment.PaymentStatus.FAILED)

    def test_pending_status_keeps_transaction_pending(self):
        self.client.force_authenticate(user=self.client_user)
        with patch("payments.views.verify_esewa_transaction") as verify:
            verify.return_value = {
                "product_code": "EPAYTEST",
                "transaction_uuid": str(self.payment.transaction_uuid),
                "total_amount": "30000.00",
                "status": "PENDING",
                "ref_id": None,
            }
            response = self.client.post(self.url)

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.payment.status, Payment.PaymentStatus.PENDING)

    def test_unavailable_esewa_keeps_transaction_pending(self):
        self.client.force_authenticate(user=self.client_user)
        with patch("payments.views.verify_esewa_transaction", return_value=None):
            response = self.client.post(self.url)

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(self.payment.status, Payment.PaymentStatus.PENDING)

    def test_other_client_cannot_check_transaction(self):
        self.client.force_authenticate(user=self.other_client)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_client_cannot_check_transaction(self):
        self.client.force_authenticate(user=self.manager)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
