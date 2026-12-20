"""Record one explicitly evidenced, historical roster revision. Never reprice a bill."""

from datetime import date
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import transaction
from school.ledger import lock
from school.models import Audit, BillingState, Bus, Enrollment, User


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--enrollment", type=int, required=True)
        parser.add_argument("--effective", type=date.fromisoformat, required=True)
        parser.add_argument("--status", choices=["active", "inactive"], required=True)
        parser.add_argument("--guardian", type=int, action="append", required=True)
        parser.add_argument("--bus", type=int, required=True, help="Use 0 for no bus")
        parser.add_argument("--scholarship", type=int, required=True)
        parser.add_argument("--sibling", type=int, required=True)
        parser.add_argument("--reason", required=True)

    @transaction.atomic
    def handle(self, **d):
        lock("journal")
        actor = User.objects.filter(
            username=d["actor"], groups__name="admin", is_active=True
        ).first()
        enrolled = Enrollment.objects.filter(pk=d["enrollment"]).first()
        guardians = sorted(set(d["guardian"]))
        if (
            not actor
            or not enrolled
            or not 0 < len(d["reason"].strip()) <= 150
            or d["effective"] >= timezone.localdate()
            or min(d["scholarship"], d["sibling"]) < 0
            or d["scholarship"] + d["sibling"] > 100
            or User.objects.filter(pk__in=guardians, groups__name="parent").count()
            != len(guardians)
            or d["bus"]
            and not Bus.objects.filter(pk=d["bus"]).exists()
        ):
            raise CommandError(
                "Check actor, enrollment, prior date, guardians, bus, aid and evidence."
            )
        state = BillingState.objects.create(
            actor=actor,
            student_id=enrolled.student_id,
            enrollment=enrolled,
            bus_id=d["bus"] or None,
            guardians=guardians,
            active=d["status"] == "active",
            scholarship=d["scholarship"],
            sibling=d["sibling"],
            effective=d["effective"],
            reason=d["reason"].strip(),
        )
        Audit.objects.create(
            actor=actor,
            action=f"Historical billing state {state.pk} · {state.effective}",
        )
        return f"Recorded state {state.pk}. Existing invoices unchanged."
