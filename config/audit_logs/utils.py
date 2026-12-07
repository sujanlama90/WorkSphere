from .models import AuditLog

def create_audit_log(request, action, instance, description):

    # Get authenticated user
    user = None

    if request and request.user.is_authenticated:
        user = request.user

    # Get client IP address
    ip_address = None

    if request:
        forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')

        if forwarded_for:
            ip_address = forwarded_for.split(',')[0].strip()
        else:
            ip_address = request.META.get('REMOTE_ADDR')

    # Create audit log
    return AuditLog.objects.create(
        user=user,
        action=action,
        model_name=instance.__class__.__name__,
        object_id=str(instance.pk) if instance.pk else None,
        description=description,
        ip_address=ip_address
    )
