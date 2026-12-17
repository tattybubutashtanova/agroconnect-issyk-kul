# users/backends.py
"""Authentication backend: sign in with username, phone number or email."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .phone import normalize_phone


class UsernamePhoneEmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if not username or not password:
            return None
        User = get_user_model()
        identifier = username.strip()

        query = Q(username__iexact=identifier)
        if '@' in identifier:
            query |= Q(email__iexact=identifier)
        phone = normalize_phone(identifier)
        if phone and not any(c.isalpha() for c in identifier):
            query |= Q(phone_number=phone)

        candidates = list(User.objects.filter(query)[:5])
        for user in candidates:
            if user.check_password(password) and self.user_can_authenticate(user):
                return user
        # Run the hasher once to reduce timing differences when no user matched
        if not candidates:
            User().set_password(password)
        return None
