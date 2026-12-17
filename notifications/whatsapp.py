# notifications/whatsapp.py
"""Minimal client for the WhatsApp Cloud API (Meta).

Configure WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID in the environment.
Business-initiated messages outside a 24-hour conversation window must use an
approved template: set WHATSAPP_TEMPLATE_NAME to a template with one body
parameter ({{1}}) and the message text is passed into it.
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class WhatsAppNotConfigured(Exception):
    pass


def is_configured():
    return bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID)


def send_whatsapp_message(phone_digits, text):
    """Send `text` to `phone_digits` (international format, digits only). Returns the message id."""
    if not is_configured():
        raise WhatsAppNotConfigured('WhatsApp Cloud API credentials are not set')

    url = f'https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages'
    if settings.WHATSAPP_TEMPLATE_NAME:
        payload = {
            'messaging_product': 'whatsapp',
            'to': phone_digits,
            'type': 'template',
            'template': {
                'name': settings.WHATSAPP_TEMPLATE_NAME,
                'language': {'code': settings.WHATSAPP_TEMPLATE_LANG},
                'components': [{'type': 'body', 'parameters': [{'type': 'text', 'text': text[:1000]}]}],
            },
        }
    else:
        payload = {
            'messaging_product': 'whatsapp',
            'to': phone_digits,
            'type': 'text',
            'text': {'body': text[:4096], 'preview_url': True},
        }

    response = requests.post(
        url,
        json=payload,
        headers={'Authorization': f'Bearer {settings.WHATSAPP_ACCESS_TOKEN}'},
        timeout=8,
    )
    if response.status_code >= 400:
        raise RuntimeError(f'WhatsApp API error {response.status_code}: {response.text[:300]}')
    data = response.json()
    return (data.get('messages') or [{}])[0].get('id', '')
