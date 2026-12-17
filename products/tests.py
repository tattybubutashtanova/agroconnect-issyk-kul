from decimal import Decimal

from django.test import TestCase

from users.models import User

from .models import Category, Product


def make_product(**kw):
    farmer = kw.pop('farmer', None) or User.objects.create_user(
        username=f"farmer{User.objects.count()}", password='x', user_type='FARMER',
        phone_number=f'99655500{User.objects.count():04d}')
    defaults = dict(name='Apple', farmer=farmer, category=Category.objects.get_or_create(name='Fruits')[0],
                    price=Decimal('40'), quantity_available=9000, unit='kg')
    defaults.update(kw)
    return Product.objects.create(**defaults)


class WholesaleTests(TestCase):
    def test_price_tiers(self):
        p = make_product(wholesale_price=Decimal('30'), wholesale_min_quantity=500)
        self.assertEqual(p.price_for_quantity(10), Decimal('40'))
        self.assertEqual(p.price_for_quantity(500), Decimal('30'))
        self.assertTrue(p.has_wholesale)

    def test_min_order_and_stock_validation(self):
        p = make_product(min_order_quantity=100, quantity_available=300)
        self.assertIsNotNone(p.validate_order_quantity(50))
        self.assertIsNone(p.validate_order_quantity(100))
        self.assertIsNotNone(p.validate_order_quantity(400))

    def test_products_page_filters(self):
        a = make_product(name='Issyk apples', region='ISSYK_KUL', wholesale_price=Decimal('30'), wholesale_min_quantity=500)
        b = make_product(name='Naryn potatoes', region='NARYN', quantity_available=50)
        r = self.client.get('/en/products/?region=ISSYK_KUL')
        self.assertEqual(list(r.context['products']), [a])
        r = self.client.get('/en/products/?wholesale=1')
        self.assertEqual(list(r.context['products']), [a])
        r = self.client.get('/en/products/?min_qty=100')
        self.assertEqual(list(r.context['products']), [a])
        r = self.client.get('/en/products/?sort=price_asc&category=abc')
        self.assertEqual(r.status_code, 200)
        self.assertContains(self.client.get(f'/en/products/{a.id}/'), 'Wholesale price')
        self.assertIn(b, list(self.client.get('/en/products/').context['products']))


class ProductFormTests(TestCase):
    def test_farmer_creates_wholesale_listing(self):
        farmer = User.objects.create_user(username='f', password='x', user_type='FARMER',
                                          phone_number='996555111222', farm_location='Kosh-Kol')
        self.client.force_login(farmer)
        cat = Category.objects.create(name='Fruits')
        page = self.client.get('/en/farmer/products/add/')
        self.assertEqual(page.context['default_region'], 'ISSYK_KUL')
        r = self.client.post('/en/farmer/products/add/', {
            'name': 'Pears', 'category': cat.id, 'price': '65', 'quantity_available': '5000', 'unit': 'kg',
            'is_available': 'on', 'region': 'ISSYK_KUL', 'village': 'Kosh-Kol', 'harvest_date': '2026-10-01',
            'min_order_quantity': '20', 'wholesale_price': '55', 'wholesale_min_quantity': '1000',
        })
        self.assertEqual(r.status_code, 302)
        p = Product.objects.get(name='Pears')
        self.assertEqual((p.region, p.village, p.min_order_quantity, p.wholesale_min_quantity), ('ISSYK_KUL', 'Kosh-Kol', 20, 1000))
        self.assertEqual(p.wholesale_price, Decimal('55'))
        self.assertEqual(str(p.harvest_date), '2026-10-01')
