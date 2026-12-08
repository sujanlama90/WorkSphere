from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags


def send_work_sphere_email(
    subject,
    title,
    message,
    recipient_email,
    name="User",
    action_url=None,
    action_text="View Details",
):
    """
    Reusable HTML email service for WorkSphere.
    Includes a permanent link to the frontend website in every email.
    """

    if not recipient_email:
        return False

    try:
        site_url = getattr(
            settings,
            "FRONTEND_URL",
            "http://localhost:5173"
        ).rstrip("/")

        context = {
            "title": title,
            "name": name,
            "message": message,
            "action_url": action_url,
            "action_text": action_text,
            "site_url": site_url,
        }

        html_message = render_to_string(
            "emails/base_email.html",
            context
        )

        # Keep the website address visible in plain-text email clients too.
        plain_message = (
            f"{strip_tags(html_message)}\n\n"
            f"Visit WorkSphere: {site_url}"
        )

        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            html_message=html_message,
            fail_silently=False,
        )

        return True

    except Exception as error:
        print(f"WorkSphere Email Error: {error}")
        return False
