from django.db import models as m
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from .models import Bus, Named, Student, User, Stock, Entry, link
from .ledger import Frozen


class Stop(Named):
    bus = link(Bus)
    pickup = m.TimeField()

    def __str__(self):
        return f"{self.bus} · {self.name} · {self.pickup}"


class TransportLog(Frozen):
    bus = link(Bus)
    day = m.DateField(db_index=True)
    kind = m.CharField(
        max_length=20, choices=[(x, x) for x in ["Fuel", "Repair", "Service"]]
    )
    litres = m.DecimalField(max_digits=7, decimal_places=2, default=0)
    distance = m.PositiveIntegerField(
        default=0, help_text="Kilometres since previous fill"
    )
    next_service = m.DateField(blank=True, null=True)
    entry = m.OneToOneField(Entry, on_delete=m.PROTECT)

    def clean(self):
        if self.kind == "Fuel" and (not self.litres or self.litres <= 0):
            raise ValidationError("Enter positive litres for fuel.")
        if self.next_service and self.day and self.next_service <= self.day:
            raise ValidationError("Next service must be later.")


class Book(Named):
    author = m.CharField(max_length=100)
    subject = m.CharField(max_length=80)

    def __str__(self):
        return f"{self.name} · {self.author}"


class Loan(m.Model):
    copy = link(Stock)
    student = link(Student, null=True, blank=True)
    staff = link(User, null=True, blank=True)
    lent = m.DateField()
    due = m.DateField()
    returned = m.DateField(null=True, blank=True)
    renewed = m.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["copy"], condition=m.Q(returned=None), name="available_copy"
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(student=None, staff__isnull=False)
                    | m.Q(student__isnull=False, staff=None)
                ),
                name="one_patron",
            ),
        ]


class Movement(Frozen):
    item = link(Stock)
    actor = link(User)
    kind = m.CharField(
        max_length=20,
        choices=[
            (v, v)
            for v in [
                "Purchase",
                "Issue",
                "Return",
                "Increase",
                "Decrease",
                "Maintenance",
            ]
        ],
    )
    quantity = m.PositiveIntegerField(validators=[MinValueValidator(1)])
    reason = m.CharField(max_length=150)
    day = m.DateField()
    entry = m.OneToOneField(Entry, on_delete=m.PROTECT, null=True)
