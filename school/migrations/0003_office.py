from django.db import migrations


def permissions(apps, schema_editor):
    group, _ = apps.get_model("auth", "Group").objects.get_or_create(name="admin")
    Permission = apps.get_model("auth", "Permission")
    for model in ["staffday", "leave", "stock"]:
        ct, _ = apps.get_model("contenttypes", "ContentType").objects.get_or_create(
            app_label="school", model=model
        )
        for verb in ["view", "change"] + ([] if model == "leave" else ["add"]):
            perm, _ = Permission.objects.get_or_create(
                content_type=ct,
                codename=f"{verb}_{model}",
                defaults={"name": f"Can {verb} {model}"},
            )
            group.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0002_leave_lesson_message_stock_staffday"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(permissions, migrations.RunPython.noop)]
