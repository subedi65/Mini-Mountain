from datetime import timedelta, date
import nepali_datetime as bs
from django.test import SimpleTestCase
from django.core.exceptions import ValidationError
from .locale import SchoolDate, period_start, month_parts


class Calendar(SimpleTestCase):
    def test_boundaries(self):
        start = bs.date.min.to_datetime_date()
        end = bs.date.max.to_datetime_date()
        day = start
        field = SchoolDate()
        count = 0
        while day <= end:
            value = bs.date.from_datetime_date(day)
            if value.day in (1, 2) or value.day >= 28:
                self.assertEqual(field.clean(f"BS {value}"), day)
                if value.day == 1:
                    self.assertEqual(period_start("BS " + str(value)[:7]), day)
                    count += 1
            day += timedelta(days=1)
        self.assertEqual(count, 1512)
        for value in [
            "BS 1974-12-30",
            "BS 2101-01-01",
            "BS 2083-01-33",
            "BS 2083-13-01",
            "BS 2083-01-00",
            "BS 2083-01--1",
        ]:
            with self.assertRaises(ValidationError):
                field.clean(value)
        self.assertEqual(field.clean("२०२६-१०-०१"), date(2026, 10, 1))

    def test_billing_month_end(self):
        from .finance import cutoff

        self.assertEqual(cutoff(date(2028, 2, 1), False), date(2028, 2, 29))
        self.assertEqual(
            cutoff(period_start("BS 2100-12"), True), bs.date.max.to_datetime_date()
        )
        self.assertEqual(
            cutoff(period_start("BS 2083-03"), True) + timedelta(days=1),
            period_start("BS 2083-04"),
        )
