import base64
import binascii
import json
import requests

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, render

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from projects.models import Project
from .models import Payment
from .utils import (
    generate_esewa_signature,
    verify_esewa_signature,
    normalize_esewa_amount,
)

# ==================================================
# ESEWA SERVER-SIDE VERIFICATION
# ==================================================

def verify_esewa_transaction(payment):
    """
    Verify transaction directly with eSewa.
    Only COMPLETE with matching amount, UUID and product
    code is accepted as a successful payment.
    """

    try:
        response = requests.get(
            settings.ESEWA_STATUS_CHECK_URL,
            params={
                "product_code": settings.ESEWA_PRODUCT_CODE,
                "total_amount": str(payment.amount),
                "transaction_uuid": str(payment.transaction_uuid),
            },
            timeout=15,
        )

        response.raise_for_status()
        result = response.json()

    except (requests.RequestException, ValueError):
        return None

    if not isinstance(result, dict):
        return None

    verified_amount = normalize_esewa_amount(
        result.get("total_amount")
    )

    if result.get("product_code") != settings.ESEWA_PRODUCT_CODE:
        return None

    if str(result.get("transaction_uuid")) != str(payment.transaction_uuid):
        return None

    if verified_amount != payment.amount:
        return None

    return result


# ==================================================
# INITIATE ESEWA PAYMENT
# ==================================================

class InitiateEsewaPaymentView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        if request.user.role != "CLIENT":
            return Response(
                {"error": "Only clients can make project payments."},
                status=status.HTTP_403_FORBIDDEN
            )

        project_id = request.data.get("project")
        payment_type = request.data.get("payment_type")
        gateway = request.data.get("gateway", "ESEWA")

        if gateway not in ("ESEWA", "MOCK"):
            return Response(
                {"error": "Invalid payment gateway."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if gateway == "MOCK" and not (
            settings.DEBUG
            and getattr(settings, "ENABLE_MOCK_PAYMENTS", False)
        ):
            return Response(
                {"error": "Mock payments are disabled."},
                status=status.HTTP_404_NOT_FOUND
            )

        if not project_id or not payment_type:
            return Response(
                {"error": "Project ID and payment type are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if payment_type not in Payment.PaymentType.values:
            return Response(
                {"error": "Invalid payment type."},
                status=status.HTTP_400_BAD_REQUEST
            )

        project = get_object_or_404(Project, id=project_id)

        # A company may have multiple client users. Only the client
        # user assigned to this project can initiate its payment.
        if project.client_user_id != request.user.id:
            return Response(
                {"error": "You cannot pay for this project."},
                status=status.HTTP_403_FORBIDDEN
            )

        if project.total_amount <= Decimal("0.00"):
            return Response(
                {"error": "Project amount must be greater than zero."},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            project = Project.objects.select_for_update().get(
                id=project.id
            )

            paid_total = (
                Payment.objects.filter(
                    project=project,
                    status=Payment.PaymentStatus.PAID
                ).aggregate(total=Sum("amount"))["total"]
                or Decimal("0.00")
            )

            balance = project.total_amount - paid_total

            if balance <= Decimal("0.00"):
                return Response(
                    {"error": "This project is already fully paid."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if Payment.objects.filter(
                project=project,
                status=Payment.PaymentStatus.PENDING
            ).exists():
                return Response(
                    {
                        "error": (
                            "A payment is already pending for this project. "
                            "Please complete or resolve it first."
                        )
                    },
                    status=status.HTTP_409_CONFLICT
                )

            if payment_type == Payment.PaymentType.FULL:

                if paid_total > 0:
                    return Response(
                        {
                            "error": (
                                "Full payment is only available "
                                "before any payment has been made."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                amount = project.total_amount

            elif payment_type == Payment.PaymentType.ADVANCE:

                if paid_total > 0:
                    return Response(
                        {
                            "error": (
                                "Advance payment has already been made."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                amount = (
                    project.total_amount
                    * project.advance_percentage
                    / Decimal("100")
                ).quantize(Decimal("0.01"))

                if amount <= 0 or amount >= project.total_amount:
                    return Response(
                        {
                            "error": (
                                "Advance percentage must be greater "
                                "than 0 and less than 100."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

            else:

                if project.status != Project.Status.COMPLETED:
                    return Response(
                        {
                            "error": (
                                "Final payment is available only "
                                "after project completion."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                amount = balance

            payment = Payment.objects.create(
                project=project,
                client=request.user,
                payment_type=payment_type,
                amount=amount,
                transaction_code="MOCK_PENDING" if gateway == "MOCK" else None,
            )

        if gateway == "MOCK":
            return Response(
                {
                    "message": "Mock payment created. Ask an Admin to confirm it.",
                    "payment_id": payment.id,
                    "project": project.name,
                    "payment_type": payment.payment_type,
                    "amount": str(amount),
                    "status": payment.status,
                    "gateway": "MOCK",
                    "mock_payment": True,
                    "note": "No real money is transferred in mock mode.",
                },
                status=status.HTTP_201_CREATED
            )

        esewa_data = {
            "amount": str(amount),
            "tax_amount": "0",
            "total_amount": str(amount),
            "transaction_uuid": str(payment.transaction_uuid),
            "product_code": settings.ESEWA_PRODUCT_CODE,
            "product_service_charge": "0",
            "product_delivery_charge": "0",
            "success_url": settings.ESEWA_SUCCESS_URL,
            "failure_url": settings.ESEWA_FAILURE_URL,
            "signed_field_names": (
                "total_amount,transaction_uuid,product_code"
            )
        }

        esewa_data["signature"] = generate_esewa_signature(esewa_data)

        return Response(
            {
                "message": "Payment initiated successfully.",
                "payment_id": payment.id,
                "project": project.name,
                "payment_type": payment.payment_type,
                "amount": str(amount),
                "payment_url": settings.ESEWA_PAYMENT_URL,
                "payment_data": esewa_data
            },
            status=status.HTTP_201_CREATED
        )


# ==================================================
# ESEWA SUCCESS CALLBACK
# ==================================================

class EsewaSuccessView(APIView):

    permission_classes = [AllowAny]

    def get(self, request):

        encoded_data = request.query_params.get("data")

        if not encoded_data:
            return Response(
                {"error": "eSewa callback data is missing."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            decoded_bytes = base64.b64decode(
                encoded_data,
                validate=True
            )

            callback_data = json.loads(
                decoded_bytes.decode("utf-8")
            )

        except (
            ValueError,
            UnicodeDecodeError,
            binascii.Error,
            json.JSONDecodeError
        ):
            return Response(
                {"error": "Invalid eSewa callback data."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(callback_data, dict):
            return Response(
                {"error": "Invalid callback data format."},
                status=status.HTTP_400_BAD_REQUEST
            )

        signed_field_names = callback_data.get("signed_field_names")

        if not isinstance(signed_field_names, str):
            return Response(
                {"error": "Invalid signed fields."},
                status=status.HTTP_400_BAD_REQUEST
            )

        signed_fields = signed_field_names.split(",")

        required_fields = {
            "status",
            "total_amount",
            "transaction_uuid",
            "product_code",
        }

        if (
            len(signed_fields) != len(set(signed_fields))
            or not required_fields.issubset(set(signed_fields))
        ):
            return Response(
                {"error": "Required callback fields are not signed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_esewa_signature(
            callback_data,
            callback_data.get("signature")
        ):
            return Response(
                {"error": "Invalid eSewa signature."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if callback_data.get("status") != "COMPLETE":
            return Response(
                {"error": "eSewa has not confirmed this payment."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if callback_data.get("product_code") != settings.ESEWA_PRODUCT_CODE:
            return Response(
                {"error": "Invalid eSewa product code."},
                status=status.HTTP_400_BAD_REQUEST
            )

        callback_amount = normalize_esewa_amount(
            callback_data.get("total_amount")
        )

        if callback_amount is None:
            return Response(
                {"error": "Invalid payment amount."},
                status=status.HTTP_400_BAD_REQUEST
            )

        transaction_uuid = callback_data.get("transaction_uuid")

        payment = Payment.objects.filter(
            transaction_uuid=transaction_uuid
        ).first()

        if payment is None:
            return Response(
                {"error": "Payment transaction not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if callback_amount != payment.amount:
            return Response(
                {"error": "Payment amount does not match."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Browser callback alone is not trusted.
        # Verify directly with eSewa.
        esewa_result = verify_esewa_transaction(payment)

        if esewa_result is None:
            return Response(
                {
                    "error": (
                        "Unable to verify payment with eSewa. "
                        "Payment remains pending. Please retry verification."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        if esewa_result.get("status") != "COMPLETE":
            return Response(
                {
                    "message": "eSewa payment is not completed.",
                    "esewa_status": esewa_result.get("status"),
                    "payment_status": payment.status,
                },
                status=status.HTTP_202_ACCEPTED
            )

        # Also verify the returned amount and identifiers
        # before marking the payment as paid.
        verified_amount = normalize_esewa_amount(
            esewa_result.get("total_amount")
        )

        if (
            esewa_result.get("product_code") != settings.ESEWA_PRODUCT_CODE
            or str(esewa_result.get("transaction_uuid"))
            != str(payment.transaction_uuid)
            or verified_amount != payment.amount
        ):
            return Response(
                {"error": "eSewa verification details do not match."},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            payment = Payment.objects.select_for_update().get(
                id=payment.id
            )

            if payment.status == Payment.PaymentStatus.PAID:
                return Response(
                    {
                        "message": "Payment was already verified.",
                        "payment_id": payment.id,
                        "status": payment.status,
                    },
                    status=status.HTTP_200_OK
                )

            if payment.status != Payment.PaymentStatus.PENDING:
                return Response(
                    {"error": "This payment is not pending."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            payment.mark_as_paid(
                transaction_code=(
                    esewa_result.get("ref_id")
                    or callback_data.get("transaction_code")
                )
            )

        return Response(
            {
                "message": "Payment successfully verified.",
                "payment_id": payment.id,
                "project": payment.project.name,
                "payment_type": payment.payment_type,
                "amount": str(payment.amount),
                "status": payment.status,
            },
            status=status.HTTP_200_OK
        )


# ==================================================
# ESEWA FAILURE CALLBACK
# ==================================================

class EsewaFailureView(APIView):

    permission_classes = [AllowAny]

    def get(self, request):

        transaction_uuid = request.query_params.get(
            "transaction_uuid"
        )

        if not transaction_uuid:
            return Response(
                {"error": "Transaction UUID is missing."},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment = Payment.objects.filter(
            transaction_uuid=transaction_uuid
        ).first()

        if payment is None:
            return Response(
                {"error": "Payment transaction not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if payment.status == Payment.PaymentStatus.PAID:
            return Response(
                {
                    "message": "Payment is already verified.",
                    "status": payment.status,
                },
                status=status.HTTP_200_OK
            )

        # A browser failure redirect is not proof of failure.
        # Keep pending until independently verified.
        return Response(
            {
                "message": (
                    "Payment was not confirmed by the failure redirect. "
                    "The transaction remains pending until verified."
                ),
                "payment_id": payment.id,
                "status": payment.status,
            },
            status=status.HTTP_200_OK
        )


# ==================================================
# CLIENT-INITIATED PAYMENT STATUS CHECK
# ==================================================

class VerifyEsewaPaymentView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, payment_id):

        if request.user.role != "CLIENT":
            return Response(
                {"error": "Only clients can verify their own payments."},
                status=status.HTTP_403_FORBIDDEN
            )

        payment = Payment.objects.filter(
            id=payment_id,
            client=request.user
        ).select_related("project").first()

        if payment is None:
            return Response(
                {"error": "Payment transaction not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if payment.status == Payment.PaymentStatus.PAID:
            return Response(
                {
                    "message": "Payment is already verified.",
                    "payment_id": payment.id,
                    "status": payment.status,
                },
                status=status.HTTP_200_OK
            )

        if payment.status != Payment.PaymentStatus.PENDING:
            return Response(
                {
                    "message": "This transaction is no longer pending.",
                    "payment_id": payment.id,
                    "status": payment.status,
                },
                status=status.HTTP_200_OK
            )

        # Always ask eSewa directly. Network errors and unavailable
        # responses must leave the local transaction pending.
        esewa_result = verify_esewa_transaction(payment)

        if esewa_result is None:
            return Response(
                {
                    "error": (
                        "eSewa could not be reached. This payment remains "
                        "pending; please check again later."
                    ),
                    "status": payment.status,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        esewa_status = esewa_result.get("status")

        with transaction.atomic():
            payment = Payment.objects.select_for_update().get(id=payment.id)

            if payment.status == Payment.PaymentStatus.PAID:
                return Response(
                    {
                        "message": "Payment is already verified.",
                        "payment_id": payment.id,
                        "status": payment.status,
                    },
                    status=status.HTTP_200_OK
                )

            if payment.status != Payment.PaymentStatus.PENDING:
                return Response(
                    {
                        "message": "This transaction is no longer pending.",
                        "payment_id": payment.id,
                        "status": payment.status,
                    },
                    status=status.HTTP_200_OK
                )

            if esewa_status == "COMPLETE":
                payment.mark_as_paid(
                    transaction_code=esewa_result.get("ref_id")
                )
                message = "Payment successfully verified."
            elif esewa_status in ("NOT_FOUND", "CANCELED"):
                payment.status = Payment.PaymentStatus.FAILED
                payment.save(update_fields=["status", "updated_at"])
                message = (
                    "eSewa reports that this transaction was not completed. "
                    "You can now start a new payment."
                )
            else:
                # PENDING, AMBIGUOUS and refund-related states are not
                # treated as successful or failed automatically.
                message = (
                    "eSewa has not confirmed a final payment result yet. "
                    "Please check again later."
                )

        return Response(
            {
                "message": message,
                "payment_id": payment.id,
                "esewa_status": esewa_status,
                "status": payment.status,
            },
            status=status.HTTP_200_OK
        )


# ==================================================
# DEVELOPMENT-ONLY MOCK PAYMENT VERIFICATION
# ==================================================

class MockPaymentVerificationView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, payment_id):

        # Mock payments must never be available in production.
        if not (
            settings.DEBUG
            and getattr(settings, "ENABLE_MOCK_PAYMENTS", False)
        ):
            return Response(
                {"error": "Mock payment verification is disabled."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Only Admin can verify mock payments.
        if request.user.role != "ADMIN":
            return Response(
                {"error": "Only Admin can verify mock payments."},
                status=status.HTTP_403_FORBIDDEN
            )

        with transaction.atomic():

            payment = Payment.objects.select_for_update().filter(
                id=payment_id
            ).first()

            if payment is None:
                return Response(
                    {"error": "Payment not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            if payment.status == Payment.PaymentStatus.PAID:
                return Response(
                    {
                        "message": "Payment is already verified.",
                        "payment_id": payment.id,
                        "status": payment.status,
                        "transaction_code": payment.transaction_code,
                    },
                    status=status.HTTP_200_OK
                )

            if payment.status != Payment.PaymentStatus.PENDING:
                return Response(
                    {
                        "error": "Only pending payments can be verified."
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if payment.transaction_code != "MOCK_PENDING":
                return Response(
                    {"error": "Only mock transactions can be mock-verified."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            mock_transaction_code = (
                f"MOCK-{payment.transaction_uuid}"
            )

            payment.mark_as_paid(
                transaction_code=mock_transaction_code
            )

        return Response(
            {
                "message": (
                    "Mock payment successfully verified. "
                    "No real money was transferred."
                ),
                "payment_id": payment.id,
                "project": payment.project.name,
                "payment_type": payment.payment_type,
                "amount": str(payment.amount),
                "status": payment.status,
                "transaction_code": payment.transaction_code,
                "paid_at": payment.paid_at,
            },
            status=status.HTTP_200_OK
        )


# ==================================================
# TEMPORARY ESEWA TEST PAGE
# ==================================================

def esewa_test_page(request):
    return render(request, 'payments/esewa_test.html')
