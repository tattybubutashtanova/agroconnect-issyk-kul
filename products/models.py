# products/models.py

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _

class Category(models.Model):
    name = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100, blank=True, null=True)
    name_ru = models.CharField(max_length=100, blank=True, null=True)
    name_ky = models.CharField(max_length=100, blank=True, null=True)


    def get_translated_name(self):
        """Returns the category name in the current language"""
        from django.utils.translation import get_language
        current_lang = get_language()
        
        if current_lang == 'ru' and self.name_ru:
            return self.name_ru
        elif current_lang == 'ky' and self.name_ky:
            return self.name_ky
        elif current_lang == 'en' and self.name_en:
            return self.name_en
        else:
            return self.name
    
    def __str__(self):
        return self.get_translated_name()
    


    class Meta:
        verbose_name_plural = 'Categories'


        

REGION_CHOICES = [
    ('ISSYK_KUL', _('Issyk-Kul')),
    ('NARYN', _('Naryn')),
    ('CHUI', _('Chui')),
    ('TALAS', _('Talas')),
    ('JALAL_ABAD', _('Jalal-Abad')),
    ('OSH', _('Osh')),
    ('BATKEN', _('Batken')),
]


class Product(models.Model):
    name = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, blank=True, null=True)
    name_ru = models.CharField(max_length=200, blank=True, null=True)
    name_ky = models.CharField(max_length=200, blank=True, null=True)
    
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    
    description = models.TextField(blank=True)
    description_en = models.TextField(blank=True, null=True)
    description_ru = models.TextField(blank=True, null=True)
    description_ky = models.TextField(blank=True, null=True)
    
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity_available = models.PositiveIntegerField(default=0)
    unit = models.CharField(max_length=50, default='kg')  # kg, piece, bunch, etc.
    image = models.ImageField(upload_to='product_images/', null=True, blank=True)
    is_available = models.BooleanField(default=True)

    # Where the product is (field research: buyers search by region, farmers sell from villages)
    region = models.CharField(max_length=20, choices=REGION_CHOICES, default='ISSYK_KUL')
    village = models.CharField(max_length=120, blank=True)
    harvest_date = models.DateField(null=True, blank=True)

    # Large-volume / wholesale selling (farmers reported 2–9 tonnes per season)
    min_order_quantity = models.PositiveIntegerField(default=1)
    wholesale_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    wholesale_min_quantity = models.PositiveIntegerField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    @property
    def has_wholesale(self):
        return bool(self.wholesale_price and self.wholesale_min_quantity)

    def price_for_quantity(self, quantity):
        """Unit price for an order of `quantity`: the wholesale price applies from wholesale_min_quantity."""
        if self.has_wholesale and quantity >= self.wholesale_min_quantity:
            return self.wholesale_price
        return self.price

    def validate_order_quantity(self, quantity):
        """Return an error message if `quantity` cannot be ordered, otherwise None."""
        from django.utils.translation import gettext as _t
        if quantity < 1:
            return _t('Quantity must be at least 1.')
        if quantity < self.min_order_quantity:
            return _t('Minimum order for this product is {n} {unit}.').format(n=self.min_order_quantity, unit=self.unit)
        if not self.is_available or self.quantity_available < quantity:
            return _t('Only {n} {unit} available.').format(n=self.quantity_available, unit=self.unit)
        return None

    @property
    def location_display(self):
        parts = [self.village, self.get_region_display()]
        return ', '.join(p for p in parts if p)

    def get_translated_name(self):
        """Returns the product name in the current language"""
        from django.utils.translation import get_language
        current_lang = get_language()
        
        if current_lang == 'ru' and self.name_ru:
            return self.name_ru
        elif current_lang == 'ky' and self.name_ky:
            return self.name_ky
        elif current_lang == 'en' and self.name_en:
            return self.name_en
        else:
            return self.name
    
    def get_translated_description(self):
        """Returns the product description in the current language"""
        from django.utils.translation import get_language
        current_lang = get_language()
        
        if current_lang == 'ru' and self.description_ru:
            return self.description_ru
        elif current_lang == 'ky' and self.description_ky:
            return self.description_ky
        elif current_lang == 'en' and self.description_en:
            return self.description_en
        else:
            return self.description
    
    def __str__(self):
        return self.get_translated_name()