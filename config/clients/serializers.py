from rest_framework import serializers
from .models import Client, ClientJoinRequest


class ClientSerializer(serializers.ModelSerializer):

    class Meta:
        model = Client
        fields = [
            'id',
            'name',
            'contact_person',
            'email',
            'phone',
            'address',
            'description',
            'is_active',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
        ]

class ClientJoinRequestSerializer(serializers.ModelSerializer):

    company_name = serializers.CharField(
        source='client.name',
        read_only=True
    )

    class Meta:
        model = ClientJoinRequest

        fields = [
            'id',
            'client',
            'company_name',
            'status',
            'admin_feedback',
            'reviewed_by',
            'reviewed_at',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'status',
            'admin_feedback',
            'reviewed_by',
            'reviewed_at',
            'created_at',
        ]

    def validate_client(self, value):

        user = self.context['request'].user

        # Only CLIENT users can submit requests
        if user.role != 'CLIENT':
            raise serializers.ValidationError(
                "Only Client users can request to join a company."
            )

        # User must not already belong to a company
        if user.client is not None:
            raise serializers.ValidationError(
                "You are already assigned to a company."
            )

        # Only active companies are allowed
        if not value.is_active:
            raise serializers.ValidationError(
                "You cannot request to join an inactive company."
            )

        # Prevent duplicate pending requests
        existing_request = ClientJoinRequest.objects.filter(
            user=user,
            status=ClientJoinRequest.Status.PENDING
        ).exists()

        if existing_request:
            raise serializers.ValidationError(
                "You already have a pending join request."
            )

        return value

class ClientListSerializer(serializers.ModelSerializer):

    class Meta:
        model = Client
        fields = [
            'id',
            'name',
        ]
