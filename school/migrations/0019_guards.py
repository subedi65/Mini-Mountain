from django.db import migrations

TABLES = [
    "entry",
    "voucher",
    "close",
    "periodevent",
    "audit",
    "reviewlog",
    "rollchange",
    "movement",
    "transportlog",
    "rate",
    "payslip",
    "request",
    "authevent",
]


def create(apps, editor):
    if editor.connection.vendor == "postgresql":
        editor.execute("""CREATE FUNCTION mm_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Immutable record'; END $$""")
    for name in TABLES:
        condition = "OLD.decision <> 'Pending'" if name == "request" else "TRUE"
        if editor.connection.vendor == "sqlite":
            for verb in ("UPDATE", "DELETE"):
                guard = condition if verb == "UPDATE" else "mm_whole_demo_reset()=0"
                editor.execute(f"""CREATE TRIGGER mm_{name}_{verb} BEFORE {verb} ON school_{name}
                    WHEN {guard} BEGIN SELECT RAISE(ABORT,'Immutable record'); END""")
        elif editor.connection.vendor == "postgresql":
            editor.execute(f"""CREATE TRIGGER mm_{name} BEFORE UPDATE OR DELETE ON school_{name}
                FOR EACH ROW WHEN ({condition}) EXECUTE FUNCTION mm_immutable()""")


def remove(apps, editor):
    for name in TABLES:
        if editor.connection.vendor == "sqlite":
            for verb in ("UPDATE", "DELETE"):
                editor.execute(f"DROP TRIGGER IF EXISTS mm_{name}_{verb}")
        elif editor.connection.vendor == "postgresql":
            editor.execute(f"DROP TRIGGER mm_{name} ON school_{name}")
    if editor.connection.vendor == "postgresql":
        editor.execute("DROP FUNCTION mm_immutable()")


class Migration(migrations.Migration):
    dependencies = [("school", "0018_attendance_school_atte_date_0ff606_idx_and_more")]
    operations = [migrations.RunPython(create, remove)]
