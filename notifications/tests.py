from django.test import TestCase

from users.models import User

from .models import Notification
from .services import notify


class NotificationViewsTests(TestCase):
    def test_open_marks_read_and_redirects(self):
        user = User.objects.create_user(username='u', password='x', phone_number='996555999000', whatsapp_notifications=False)
        note = notify(user, 'Hello', '/en/orders/')
        self.client.force_login(user)
        r = self.client.get(f'/en/notifications/{note.pk}/')
        self.assertRedirects(r, '/en/orders/', fetch_redirect_response=False)
        note.refresh_from_db()
        self.assertTrue(note.is_read)

    def test_cannot_open_other_users_notification(self):
        a = User.objects.create_user(username='a', password='x', phone_number='996555999001')
        b = User.objects.create_user(username='b', password='x', phone_number='996555999002')
        note = notify(a, 'secret')
        self.client.force_login(b)
        self.assertEqual(self.client.get(f'/en/notifications/{note.pk}/').status_code, 404)

    def test_external_link_not_followed(self):
        user = User.objects.create_user(username='c', password='x', phone_number='996555999003')
        note = Notification.objects.create(user=user, message='x', link='https://evil.example.com')
        self.client.force_login(user)
        self.assertRedirects(self.client.get(f'/en/notifications/{note.pk}/'), '/en/notifications/', fetch_redirect_response=False)
