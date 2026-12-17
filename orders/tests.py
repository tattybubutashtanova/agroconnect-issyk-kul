from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings

from notifications.models import Notification
from products.tests import make_product
from users.models import User

from .models import Order


class OrderFlowTests(TestCase):
    def setUp(self):
        self.farmer = User.objects.create_user(username='farmer', password='x', user_type='FARMER',
                                               phone_number='996700000001', first_name='Bakyt', language='en')
        self.buyer = User.objects.create_user(username='buyer', password='x', user_type='BUYER',
                                              phone_number='996700000002', first_name='Aida', language='en')
        self.product = make_product(farmer=self.farmer, price=Decimal('40'), wholesale_price=Decimal('30'),
                                    wholesale_min_quantity=500, quantity_available=2000)
        self.client.force_login(self.buyer)
        self.cart_id = self.client.get('/api/orders/cart/').json()['id']

    def add(self, qty):
        return self.client.post(f'/api/orders/{self.cart_id}/add_item/', {'product_id': self.product.id, 'quantity': qty},
                                content_type='application/json')

    def test_wholesale_price_applies_in_cart(self):
        self.assertEqual(self.add(100).status_code, 200)
        order = Order.objects.get(id=self.cart_id)
        self.assertEqual(order.total_amount, Decimal('4000'))
        self.add(400)  # now 500 kg -> wholesale price for all
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal('15000'))

    def test_cannot_exceed_stock(self):
        r = self.add(5000)
        self.assertEqual(r.status_code, 400)
        self.assertIn('available', r.json()['error'])

    def test_bad_quantity(self):
        r = self.client.post(f'/api/orders/{self.cart_id}/add_item/', {'product_id': self.product.id, 'quantity': 'x'},
                             content_type='application/json')
        self.assertEqual(r.status_code, 400)

    @override_settings(WHATSAPP_ACCESS_TOKEN='token', WHATSAPP_PHONE_NUMBER_ID='123')
    def test_checkout_notifies_farmer_on_whatsapp(self):
        self.add(10)
        with mock.patch('notifications.whatsapp.requests.post') as post:
            post.return_value.status_code = 200
            post.return_value.json.return_value = {'messages': [{'id': 'wamid.1'}]}
            r = self.client.post('/en/checkout/', {'delivery_address': 'Naryn, Lenina 1', 'contact_phone': '0700000002'})
        self.assertEqual(r.status_code, 302)
        farmer_note = Notification.objects.get(user=self.farmer)
        self.assertEqual(farmer_note.delivered_via, 'WHATSAPP')
        self.assertIn(f'#{self.cart_id}', farmer_note.message)
        sent_to = {call.kwargs['json']['to'] for call in post.call_args_list}
        self.assertEqual(sent_to, {'996700000001', '996700000002'})

    def test_checkout_without_whatsapp_config_keeps_in_app_notification(self):
        self.add(10)
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        note = Notification.objects.get(user=self.farmer)
        self.assertEqual(note.delivered_via, 'IN_APP')
        self.client.force_login(self.farmer)
        self.assertContains(self.client.get('/en/notifications/'), f'#{self.cart_id}')

    @override_settings(WHATSAPP_ACCESS_TOKEN='token', WHATSAPP_PHONE_NUMBER_ID='123')
    def test_whatsapp_failure_does_not_break_checkout(self):
        self.add(10)
        with mock.patch('notifications.whatsapp.requests.post', side_effect=ConnectionError('offline')):
            r = self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Order.objects.get(id=self.cart_id).status, 'ORDERED')
        self.assertIn('offline', Notification.objects.get(user=self.farmer).delivery_error)

    def test_farmer_marks_delivered_and_buyer_is_notified(self):
        self.add(10)
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        self.client.force_login(self.farmer)
        self.assertEqual(self.client.get(f'/en/orders/{self.cart_id}/').status_code, 200)
        r = self.client.post(f'/en/orders/{self.cart_id}/complete/')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Order.objects.get(id=self.cart_id).status, 'COMPLETED')
        self.assertTrue(Notification.objects.filter(user=self.buyer, message__contains='delivered').exists())

    def test_buyer_cancels_unpaid_order(self):
        self.add(10)
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        self.client.post(f'/en/orders/{self.cart_id}/cancel/')
        self.assertEqual(Order.objects.get(id=self.cart_id).status, 'CANCELLED')
        self.assertTrue(Notification.objects.filter(user=self.farmer, message__contains='cancelled').exists())

    def test_stranger_cannot_complete_order(self):
        self.add(10)
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        other = User.objects.create_user(username='other', password='x', user_type='FARMER', phone_number='996700000009')
        self.client.force_login(other)
        self.client.post(f'/en/orders/{self.cart_id}/complete/')
        self.assertEqual(Order.objects.get(id=self.cart_id).status, 'ORDERED')

    def test_farmer_with_two_items_can_open_order(self):
        second = make_product(farmer=self.farmer, name='Pear', price=Decimal('65'), quantity_available=100)
        self.add(10)
        self.client.post(f'/api/orders/{self.cart_id}/add_item/', {'product_id': second.id, 'quantity': 5},
                         content_type='application/json')
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        self.client.force_login(self.farmer)
        r = self.client.get(f'/en/orders/{self.cart_id}/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'wa.me/996700000002')

    def test_notification_in_farmers_language(self):
        self.farmer.language = 'ru'
        self.farmer.save()
        self.add(10)
        self.client.post('/en/checkout/', {'delivery_address': 'Naryn', 'contact_phone': '0700000002'})
        note = Notification.objects.get(user=self.farmer)
        self.assertIn('Новый заказ', note.message)
        self.assertIn('+996700000002', note.message)
        self.assertIn('/ru/orders/', note.link)

    def test_buyer_cannot_mark_paid_via_api(self):
        self.add(10)
        r = self.client.post(f'/api/orders/{self.cart_id}/mark_as_paid/')
        self.assertEqual(r.status_code, 403)
