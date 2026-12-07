from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

from .models import User


# Profile Picture URL Field
class ProfilePictureURLField(serializers.Field):

    def to_representation(self, value):
        if not value:
            return None

        # CloudinaryField value string huna sakcha
        if isinstance(value, str):
            public_id = value

            if public_id.startswith('http://') or public_id.startswith('https://'):
                return public_id

            import cloudinary.utils

            return cloudinary.utils.cloudinary_url(
                public_id,
                secure=True
            )[0]

        return value.url


# Registration Serializer
class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        validators=[validate_password]
    )

    confirm_password = serializers.CharField(write_only=True)

    profile_picture_url = ProfilePictureURLField(
        source='profile_picture',
        read_only=True
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'password',
            'confirm_password',
            'phone',
            'profile_picture',
            'profile_picture_url',
        ]

        read_only_fields = ['id']

    def validate_email(self, value):
        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "This email is already registered."
            )

        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                'confirm_password': "Passwords do not match."
            })

        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password')

        user = User.objects.create_user(
            role=User.Role.CLIENT,
            **validated_data
        )

        return user


# Login Serializer
class LoginSerializer(TokenObtainPairSerializer):
    pass


# User Profile Serializer
class UserProfileSerializer(serializers.ModelSerializer):

    client_name = serializers.CharField(
        source='client.name',
        read_only=True,
        allow_null=True
    )

    profile_picture_url = ProfilePictureURLField(
        source='profile_picture',
        read_only=True
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'phone',
            'profile_picture',
            'profile_picture_url',
            'role',
            'client',
            'client_name',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'username',
            'role',
            'client',
            'client_name',
            'created_at',
        ]

    def validate_email(self, value):
        value = value.strip().lower()

        users = User.objects.filter(email__iexact=value)

        if self.instance:
            users = users.exclude(pk=self.instance.pk)

        if users.exists():
            raise serializers.ValidationError(
                "This email is already registered."
            )

        return value


# Change Password Serializer
class ChangePasswordSerializer(serializers.Serializer):

    old_password = serializers.CharField(write_only=True)

    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    confirm_new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        user = self.context['request'].user

        if not user.check_password(value):
            raise serializers.ValidationError(
                "Old password is incorrect."
            )

        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_new_password']:
            raise serializers.ValidationError({
                'confirm_new_password': "New passwords do not match."
            })

        if attrs['old_password'] == attrs['new_password']:
            raise serializers.ValidationError({
                'new_password': "New password must be different from old password."
            })

        return attrs

    def save(self, **kwargs):
        user = self.context['request'].user

        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])

        return user


# Forgot Password Serializer
class ForgotPasswordSerializer(serializers.Serializer):

    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


# Reset Password Serializer
class ResetPasswordSerializer(serializers.Serializer):

    uid = serializers.CharField()
    token = serializers.CharField()

    new_password = serializers.CharField(write_only=True)

    confirm_new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):

        if attrs['new_password'] != attrs['confirm_new_password']:
            raise serializers.ValidationError({
                'confirm_new_password': "Passwords do not match."
            })

        try:
            user_id = force_str(
                urlsafe_base64_decode(attrs['uid'])
            )

            user = User.objects.get(
                pk=user_id,
                is_active=True
            )

        except (
            TypeError,
            ValueError,
            OverflowError,
            User.DoesNotExist
        ):
            raise serializers.ValidationError({
                'token': "Invalid or expired password reset link."
            })

        if not default_token_generator.check_token(
            user,
            attrs['token']
        ):
            raise serializers.ValidationError({
                'token': "Invalid or expired password reset link."
            })

        try:
            validate_password(
                attrs['new_password'],
                user=user
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                'new_password': error.messages
            })

        attrs['user'] = user

        return attrs

    def save(self, **kwargs):

        user = self.validated_data['user']

        user.set_password(
            self.validated_data['new_password']
        )

        user.save(update_fields=['password'])

        return user


# User Management Serializer
class UserManagementSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'phone',
            'role',
            'client',
            'is_active',
            'date_joined',
        ]

        read_only_fields = [
            'id',
            'username',
            'date_joined',
        ]

    def validate_email(self, value):
        value = value.strip().lower()

        users = User.objects.filter(email__iexact=value)

        if self.instance:
            users = users.exclude(pk=self.instance.pk)

        if users.exists():
            raise serializers.ValidationError(
                "This email is already registered."
            )

        return value

    def validate_client(self, value):
        if value and not value.is_active:
            raise serializers.ValidationError(
                "Cannot assign an inactive company."
            )

        return value

    def validate(self, attrs):
        role = attrs.get(
            'role',
            self.instance.role if self.instance else None
        )

        client = attrs.get(
            'client',
            self.instance.client if self.instance else None
        )

        if role != User.Role.CLIENT and client is not None:
            raise serializers.ValidationError({
                'client': 'Only Client users can be assigned to a company.'
            })

        return attrs


# Employee Directory Serializer
class EmployeeDirectorySerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'first_name',
            'last_name',
            'email',
        ]

        read_only_fields = fields
