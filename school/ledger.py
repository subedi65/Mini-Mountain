"""Accounting policy, immutable journal projections and settlement order."""

from collections import defaultdict
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db import models as m
from .models import Entry, Fee, Student, User, Journal, link, Named, HELD


class Frozen(m.Model):
    objects = Journal.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Create a new revision.")
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Immutable record.")


class Rate(Frozen):
    fee = link(Fee)
    effective = m.DateField(help_text="First day of the billing month in AD")
    amount = m.DecimalField(max_digits=10, decimal_places=2)
    aid = m.BooleanField(default=False)
    reason = m.CharField(max_length=120)

    class Meta:
        unique_together = [("fee", "effective")]
        constraints = [
            m.CheckConstraint(condition=m.Q(amount__gt=0), name="positive_rate")
        ]

    def clean(self):
        if self.effective and self.fee_id:
            from .locale import month_parts

            try:
                number = month_parts(self.effective, self.fee.bs)[2]
            except ValueError as exc:
                raise ValidationError(str(exc))
            if number != 1:
                raise ValidationError("Choose a month boundary.")

    def __str__(self):
        return f"{self.fee.room} · {self.fee.name} · {self.effective}"


class Account(Named):
    code = m.CharField(max_length=12, unique=True)
    category = m.CharField(
        max_length=12,
        choices=[(v, v) for v in ["Asset", "Liability", "Income", "Expense", "Equity"]],
    )

    def __str__(self):
        return f"{self.code} · {self.name}"


class Voucher(Frozen):
    entry = m.OneToOneField(Entry, on_delete=m.PROTECT)
    debit = link(Account, related_name="debits")
    credit = link(Account, related_name="credits")

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=~m.Q(debit=m.F("credit")), name="distinct_accounts"
            )
        ]


class Request(m.Model):
    maker = link(User, related_name="initiated")
    checker = link(User, null=True, related_name="reviewed")
    student = link(Student, null=True)
    kind = m.CharField(max_length=24)
    source = link(Entry, null=True)
    amount = m.DecimalField(max_digits=12, decimal_places=2)
    reference = m.CharField(max_length=150, unique=True)
    note = m.CharField(max_length=150)
    created = m.DateTimeField(auto_now_add=True)
    decided = m.DateTimeField(null=True)
    decision = m.CharField(max_length=10, default="Pending")
    reason = m.CharField(max_length=150, blank=True)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=~m.Q(maker=m.F("checker")), name="independent_checker"
            )
        ]


class PeriodEvent(Frozen):
    period = m.CharField(max_length=7, db_index=True)
    closed = m.BooleanField()
    actor = link(User)
    reason = m.CharField(max_length=140)
    created = m.DateTimeField(auto_now_add=True)


class Mutex(m.Model):
    name = m.CharField(max_length=30, primary_key=True)
    completed = m.DateField(null=True)


def lock(name):
    Mutex.objects.get_or_create(name=name)
    return Mutex.objects.select_for_update().get(name=name)


def is_closed(period):
    event = PeriodEvent.objects.filter(period=period).last()
    return event and event.closed


def guard():
    lock("journal")
    if is_closed(timezone.localdate().strftime("%Y-%m")):
        raise ValueError("Posting period closed.")


def settle(entries):
    """Replay immutable allocations. Selected invoices first, then oldest charge."""
    entries = list(entries)
    adjustments = defaultdict(Decimal)
    for row in entries:
        if row.source_id:
            adjustments[row.source_id] += row.amount
    due = {}
    credits = []
    for row in entries:
        if row.source_id or row.kind in HELD:
            continue
        amount = row.amount + adjustments[row.pk]
        if amount > 0:
            due[row.pk] = amount
        elif amount < 0:
            credits.append((row, -amount))
    allocated = defaultdict(list)
    advances = {}
    for row, amount in credits:
        for pk in dict.fromkeys([*row.targets, *due]):
            if not amount:
                break
            part = min(amount, due.get(pk, 0))
            if part:
                due[pk] -= part
                amount -= part
                allocated[row.pk].append((pk, part))
        advances[row.pk] = amount
    for row in entries:
        row.allocations = allocated[row.pk]
        row.remaining = due.get(row.pk)
        row.advance = advances.get(row.pk)
    return entries


def totals(entries):
    trial = defaultdict(lambda: [Decimal(0), Decimal(0)])
    for debit, credit, amount in entries.values_list(
        "voucher__debit_id", "voucher__credit_id", "amount"
    ):
        if not debit or not credit:
            raise ValueError("Missing accounting pair.")
        trial[debit][0] += abs(amount)
        trial[credit][1] += abs(amount)
    return trial


class BillingState(Frozen):
    enrollment = link("Enrollment")
    student = link(Student)
    effective = m.DateField()
    active = m.BooleanField()
    bus = link("Bus", null=True)
    guardians = m.JSONField()
    scholarship = m.PositiveSmallIntegerField()
    sibling = m.PositiveSmallIntegerField()
    reason = m.CharField(max_length=150)
    actor = link(User, null=True)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [m.Index(fields=["student", "effective", "id"])]
        constraints = [
            m.CheckConstraint(
                condition=m.Q(scholarship__lte=100 - m.F("sibling")),
                name="billing_aid_limit",
            )
        ]


class InvoiceBasis(Frozen):
    invoice = m.OneToOneField(Entry, on_delete=m.PROTECT)
    fee = link(Fee)
    state = link(BillingState)
    period = m.CharField(max_length=10)
    base = m.DecimalField(max_digits=10, decimal_places=2)
    scholarship = m.PositiveSmallIntegerField()
    sibling = m.PositiveSmallIntegerField()
    sibling_state = link(BillingState, null=True, related_name="supporting")
    scheduled = m.BooleanField()

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["fee", "state", "period"], name="one_billing_basis"
            )
        ]


class Allocation(Frozen):
    """Signed change to a credit/charge pair caused by one posting."""

    event = link(Entry, related_name="movements")
    credit = link(Entry, related_name="uses")
    charge = link(Entry, related_name="settlements")
    amount = m.DecimalField(max_digits=12, decimal_places=2)
    reconstructed = m.BooleanField(default=False)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["event", "credit", "charge"], name="one_allocation_delta"
            ),
            m.CheckConstraint(
                condition=~m.Q(amount=0) & ~m.Q(credit=m.F("charge")),
                name="allocation_delta",
            ),
        ]
