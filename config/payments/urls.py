
from django.urls import path

from .history import PaymentHistoryView

from .views import (
    InitiateEsewaPaymentView,
    EsewaSuccessView,
    EsewaFailureView,
    MockPaymentVerificationView,
    VerifyEsewaPaymentView,
    esewa_test_page,
)


urlpatterns = [

    path(
        'history/',
        PaymentHistoryView.as_view(),
        name='payment-history'
    ),

    # Initiate eSewa payment
    path(
        'initiate/',
        InitiateEsewaPaymentView.as_view(),
        name='initiate-esewa-payment'
    ),

    # eSewa success callback
    path(
        'esewa/success/',
        EsewaSuccessView.as_view(),
        name='esewa-success'
    ),

    # eSewa failure callback
    path(
        'esewa/failure/',
        EsewaFailureView.as_view(),
        name='esewa-failure'
    ),

    # Client checks the latest status of their pending eSewa transaction
    path(
        '<int:payment_id>/verify/',
        VerifyEsewaPaymentView.as_view(),
        name='verify-esewa-payment'
    ),

    # Development-only Mock Payment Verification
    path(
        'mock/<int:payment_id>/verify/',
        MockPaymentVerificationView.as_view(),
        name='mock-payment-verify'
    ),

    # Temporary eSewa test page
    path(
        'test-page/',
        esewa_test_page,
        name='esewa-test-page'
    ),
]
