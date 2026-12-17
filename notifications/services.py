# notifications/services.py
"""Send a notification to a user: WhatsApp first, then email, and always in-app."""

import logging

from django.conf import settings
from django.core.mail import send_mail

from users.phone import normalize_phone

from . import whatsapp
from .models import Notification

logger = logging.getLogger(__name__)


def absolute_url(path):
    if not path or path.startswith('http'):
        return path
    return settings.SITE_URL.rstrip('/') + path


def notify(user, message, link=''):
    """Create an in-app notification and deliver it on the user's best available channel."""
    note = Notification.objects.create(user=user, message=message, link=link)
    full_text = message + (f'\n{absolute_url(link)}' if link else '')

    phone = normalize_phone(user.phone_number)
    wants_whatsapp = user.whatsapp_notifications and phone and user.preferred_contact != 'EMAIL'

    if wants_whatsapp and whatsapp.is_configured():
        try:
            whatsapp.send_whatsapp_message(phone, full_text)
            note.delivered_via = Notification.Channel.WHATSAPP
            note.save(update_fields=['delivered_via'])
            return note
        except Exception as exc:  # network/API problems must never break an order
            logger.warning('WhatsApp notification failed for user %s: %s', user.pk, exc)
            note.delivery_error = str(exc)[:500]

    if user.email and (user.email_verified or user.preferred_contact == 'EMAIL'):
        try:
            send_mail(
                subject='AgroConnect Issyk-Kul',
                message=full_text,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
                recipient_list=[user.email],
                fail_silently=False,
            )
            note.delivered_via = Notification.Channel.EMAIL
        except Exception as exc:
            logger.warning('Email notification failed for user %s: %s', user.pk, exc)
            note.delivery_error = (note.delivery_error + '\n' + str(exc))[:500]

    note.save(update_fields=['delivered_via', 'delivery_error'])
    return note
