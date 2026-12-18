from django.db import migrations
from school.chart import opening


class Migration(migrations.Migration):
    dependencies = [("school", "0009_account_mutex_entry_targets_fee_bs_and_more")]
    operations = [migrations.RunPython(opening, migrations.RunPython.noop)]
