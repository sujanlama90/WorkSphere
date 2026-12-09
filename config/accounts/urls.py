from rest_framework.routers import DefaultRouter
from django.urls import path

from .social_views import GoogleSocialAuthStartView, SocialLoginExchangeView

from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    UserProfileView,
    ChangePasswordView,
    ForgotPasswordView,
    ResetPasswordView,
    UserViewSet
)

from rest_framework_simplejwt.views import TokenRefreshView


router = DefaultRouter()
router.register('users', UserViewSet, basename='users')


urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('google-login-start/', GoogleSocialAuthStartView.as_view(), name='google-login-start'),\n    path('social-login-exchange/', SocialLoginExchangeView.as_view(), name='social-login-exchange'),
    path('logout/', LogoutView.as_view(), name='logout'),

    path(
        'forgot-password/',
        ForgotPasswordView.as_view(),
        name='forgot-password'
    ),

    path(
        'reset-password/',
        ResetPasswordView.as_view(),
        name='reset-password'
    ),

    path('profile/', UserProfileView.as_view(), name='profile'),

    path(
        'change-password/',
        ChangePasswordView.as_view(),
        name='change-password'
    ),

    path(
        'token/refresh/',
        TokenRefreshView.as_view(),
        name='token_refresh'
    ),
]

urlpatterns += router.urls
