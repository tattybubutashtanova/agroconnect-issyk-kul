from django.db import migrations

# (name, English, Russian, Kyrgyz). `name` stays in English because templates
# compare it (e.g. category.name == "Fruits").
CATEGORIES = [
    ('Fruits', 'Fruits', 'Фрукты', 'Мөмө-жемиштер'),
    ('Vegetables', 'Vegetables', 'Овощи', 'Жашылчалар'),
    ('Berries', 'Berries', 'Ягоды', 'Мөмөлөр'),
    ('Dried Fruits', 'Dried fruits', 'Сухофрукты', 'Кургатылган жемиштер'),
    ('Nuts', 'Nuts', 'Орехи', 'Жаңгактар'),
    ('Grains', 'Grains', 'Зерновые', 'Дан эгиндери'),
    ('Dairy', 'Dairy', 'Молочные продукты', 'Сүт азыктары'),
    ('Meat', 'Meat', 'Мясо', 'Эт'),
    ('Honey', 'Honey', 'Мёд', 'Бал'),
    ('Eggs', 'Eggs', 'Яйца', 'Жумуртка'),
    ('Herbs', 'Herbs', 'Зелень и травы', 'Чөптөр'),
    ('Preserves', 'Jams & preserves', 'Варенье и заготовки', 'Кыям жана консервалар'),
]


def add_categories(apps, schema_editor):
    Category = apps.get_model('products', 'Category')
    for name, en, ru, ky in CATEGORIES:
        cat = Category.objects.filter(name__iexact=name).first()
        if cat is None:
            Category.objects.create(name=name, name_en=en, name_ru=ru, name_ky=ky)
        else:
            # fill missing translations of an existing category, never overwrite
            changed = False
            for field, value in (('name_en', en), ('name_ru', ru), ('name_ky', ky)):
                if not getattr(cat, field):
                    setattr(cat, field, value)
                    changed = True
            if changed:
                cat.save()


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0005_default_region_issyk_kul'),
    ]

    operations = [
        migrations.RunPython(add_categories, migrations.RunPython.noop),
    ]
