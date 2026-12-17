from django.db import migrations


def normalize_existing_phones(apps, schema_editor):
    """Store all phone numbers in one format (996XXXXXXXXX) so phone login and WhatsApp links work."""
    from users.phone import normalize_phone

    User = apps.get_model('users', 'User')
    for user in User.objects.exclude(phone_number__isnull=True).exclude(phone_number=''):
        normalized = normalize_phone(user.phone_number)
        if normalized and normalized != user.phone_number:
            user.phone_number = normalized
            user.save(update_fields=['phone_number'])


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0007_contact_preferences'),
    ]

    operations = [
        migrations.RunPython(normalize_existing_phones, migrations.RunPython.noop),
    ]
