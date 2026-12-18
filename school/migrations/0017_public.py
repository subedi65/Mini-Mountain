from django.db import migrations


def published(apps, editor):
    apps.get_model("school", "Page").objects.filter(pk__lte=14).update(published=True)


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0016_branding_application_category_application_email_and_more")
    ]
    operations = [migrations.RunPython(published, migrations.RunPython.noop)]
