"""Read-only audit. Reconcile immutable evidence to replay, per student and event."""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby
from operator import attrgetter
from django.db import transaction
from django.core.management.base import BaseCommand, CommandError
from school.models import Entry, Allocation, InvoiceBasis, Request
from school.ledger import totals, Mutex
from school.billing_history import distribution


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        Mutex.objects.select_for_update().filter(name="journal").first()
        trial = totals(Entry.objects.all())
        debit = sum(a for a, b in trial.values())
        if debit != sum(b for a, b in trial.values()):
            raise CommandError("Unbalanced trial")
        movements = defaultdict(list)
        for event, credit, charge, amount in Allocation.objects.values_list(
            "event_id", "credit_id", "charge_id", "amount"
        ):
            movements[event].append(((credit, charge), amount))
        entries = Entry.objects.exclude(student=None).order_by("student_id", "pk")
        for _, items in groupby(entries.iterator(), attrgetter("student_id")):
            history = []
            allocated = defaultdict(Decimal)
            for item in items:
                history.append(item)
                for pair, delta in movements.pop(item.pk, []):
                    allocated[pair] += delta
                if {k: v for k, v in allocated.items() if v} != distribution(history):
                    raise CommandError(f"Allocation mismatch at posting {item.pk}")
        if movements:
            raise CommandError("Unexpected allocation event")
        for basis in InvoiceBasis.objects.select_related(
            "invoice", "state__enrollment", "fee"
        ):
            expected = (
                basis.base * (100 - basis.scholarship - basis.sibling) / 100
            ).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            if (
                expected != basis.invoice.amount
                or basis.invoice.student_id != basis.state.student_id
                or basis.state.enrollment.room_id != basis.fee.room_id
                or basis.invoice.kind != "Invoice"
            ):
                raise CommandError(f"Invoice basis mismatch at {basis.pk}")
        posted = set(Entry.objects.values_list("reference", flat=True))
        for request in Request.objects.exclude(kind="Aid terms"):
            if (request.reference in posted) != (request.decision == "Approve"):
                raise CommandError(f"Review mismatch at request {request.pk}")
        return f"Verified {len(posted)} entries, {Allocation.objects.count()} allocation changes, NPR {debit:.2f} per side"
