from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User
from .phone import normalize_phone, whatsapp_url


class PhoneHelpersTests(TestCase):
    def test_normalize_common_formats(self):
        for raw in ['0555 123 456', '+996 555 123 456', '996555123456', '555-12-34-56', '00996555123456']:
            self.assertEqual(normalize_phone(raw), '996555123456', raw)

    def test_invalid_numbers(self):
        self.assertEqual(normalize_phone(''), '')
        self.assertEqual(normalize_phone('12345'), '')
        self.assertEqual(normalize_phone('hello'), '')

    def test_whatsapp_url_with_text(self):
        self.assertEqual(whatsapp_url('0555123456', 'Салам!'), 'https://wa.me/996555123456?text=%D0%A1%D0%B0%D0%BB%D0%B0%D0%BC%21')
        self.assertEqual(whatsapp_url('bad'), '')


class RegistrationAndLoginTests(TestCase):
    def register(self, **extra):
        data = {
            'user_type': 'FARMER', 'first_name': 'Asel', 'phone_number': '0700 11 22 33',
            'password': 'apples-2026!', 'farm_location': 'Chyrpykty', 'whatsapp_notifications': 'on',
        }
        data.update(extra)
        return self.client.post('/en/register/', data)

    def test_farmer_can_register_with_phone_only(self):
        response = self.register()
        user = User.objects.get(phone_number='996700112233')
        self.assertTrue(user.is_farmer())
        self.assertEqual(user.email, '')
        self.assertFalse(user.needs_email_verification)
        self.assertTrue(user.whatsapp_notifications)
        self.assertRedirects(response, reverse('frontend:add_product'), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_duplicate_phone_rejected(self):
        self.register()
        self.client.logout()
        self.register(first_name='Other', phone_number='+996700112233')
        self.assertEqual(User.objects.count(), 1)

    def test_farmer_needs_village(self):
        self.register(farm_location='')
        self.assertFalse(User.objects.exists())

    def test_weak_password_rejected(self):
        self.register(password='123')
        self.assertFalse(User.objects.exists())

    def test_login_with_any_phone_format(self):
        self.register()
        self.client.logout()
        response = self.client.post('/en/login/', {'username': '+996 700 112 233', 'password': 'apples-2026!'})
        self.assertEqual(response.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_with_username_still_works(self):
        User.objects.create_user(username='buyer1', password='buyerpass123', phone_number='996555000111')
        response = self.client.post('/en/login/', {'username': 'buyer1', 'password': 'buyerpass123'})
        self.assertEqual(response.status_code, 302)

    def test_unverified_email_blocks_login(self):
        User.objects.create_user(username='e', email='e@example.com', password='buyerpass123', phone_number='996555000222')
        response = self.client.post('/en/login/', {'username': '0555000222', 'password': 'buyerpass123'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_wrong_password(self):
        self.register()
        self.client.logout()
        self.client.post('/en/login/', {'username': '0700112233', 'password': 'nope'})
        self.assertNotIn('_auth_user_id', self.client.session)
