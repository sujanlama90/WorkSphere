from rest_framework import serializers

from .models import Payment


class PaymentHistorySerializer(serializers.ModelSerializer):

    project_name = serializers.CharField(
        source='project.name',
        read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            'id',
            'project',
            'project_name',
            'payment_type',
            'amount',
            'status',
            'transaction_uuid',
            'transaction_code',
            'paid_at',
            'created_at',
        ]
        read_only_fields = fields
