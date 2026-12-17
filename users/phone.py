# users/phone.py
"""Helpers for working with phone numbers (Kyrgyzstan by default)."""

import re
from urllib.parse import quote

from django.conf import settings


def normalize_phone(raw):
    """Return a phone number as digits with country code (e.g. '996555123456'), or '' if invalid.

    Accepts the formats farmers actually type: '+996 555 123 456', '0555123456',
    '555-12-34-56', '996555123456'.
    """
    if not raw:
        return ''
    digits = re.sub(r'\D', '', str(raw))
    cc = getattr(settings, 'PHONE_DEFAULT_COUNTRY_CODE', '996')
    if digits.startswith('00'):
        digits = digits[2:]
    if digits.startswith(cc):
        pass
    elif digits.startswith('0') and len(digits) == 10:
        digits = cc + digits[1:]
    elif len(digits) == 9:
        digits = cc + digits
    if len(digits) < 10 or len(digits) > 15:
        return ''
    return digits


def format_phone(raw):
    """Human-readable '+996555123456' form, or the raw value if it cannot be normalised."""
    n = normalize_phone(raw)
    return f'+{n}' if n else (raw or '')


def whatsapp_url(raw, text=''):
    """https://wa.me link that opens a WhatsApp chat with the number, optionally with a prefilled message."""
    n = normalize_phone(raw)
    if not n:
        return ''
    url = f'https://wa.me/{n}'
    if text:
        url += '?text=' + quote(str(text))
    return url
