from django.db import migrations


def migrate(apps, editor):
    apps.get_model("school", "Result").objects.filter(approved__isnull=False).update(
        stage="Published"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0011_rubric_exam_end_result_proposed_result_stage_and_more")
    ]
    operations = [migrations.RunPython(migrate, migrations.RunPython.noop)]
