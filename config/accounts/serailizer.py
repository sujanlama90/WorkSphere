
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password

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
