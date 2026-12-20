"""Dated roster facts and signed, append-only settlement changes."""

from collections import defaultdict
from itertools import groupby
from operator import attrgetter
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.utils import timezone

from .models import BillingState, Enrollment, GuardianLink, Student, Allocation, Entry
from .ledger import settle


def capture(enrollment, student, guardians, day, reason, model=BillingState):
    return model(
        enrollment_id=enrollment.pk,
        student_id=student.pk,
        active=student.status == "Active",
        effective=day,
        guardians=sorted({student.guardian_id, *guardians}),
        bus_id=student.bus_id,
        scholarship=student.scholarship,
        sibling=student.sibling,
        reason=reason,
    )


@receiver(post_save, sender=Student)
@receiver(post_save, sender=Enrollment)
@receiver(post_save, sender=GuardianLink)
@receiver(post_delete, sender=GuardianLink)
def record_state(sender, instance, raw=False, created=False, **kwargs):
    if raw or (sender == Student and created):
        return
    if sender == Enrollment and not instance.current:
        return
    if sender == Enrollment and created:
        enrollment = instance
    else:
        student_id = instance.pk if sender == Student else instance.student_id
        enrollment = (
            Enrollment.objects.select_related("student")
            .filter(student_id=student_id, current=True)
            .first()
        )
    if enrollment:
        pupil = enrollment.student
        others = pupil.guardianlink_set.values_list("parent_id", flat=True)
        capture(enrollment, pupil, others, timezone.localdate(), sender.__name__).save()


def roster(cutoff):
    """Choose the last revision per pupil before testing class or active status."""
    from django.db.models import OuterRef, Subquery

    history = BillingState.objects.filter(effective__lte=cutoff)
    latest = history.filter(student_id=OuterRef("student_id")).order_by(
        "-effective", "-pk"
    )
    pupils = {}
    households = defaultdict(list)
    for row in (
        history.filter(pk=Subquery(latest.values("pk")[:1]), active=True)
        .select_related("enrollment", "student")
        .order_by("student_id")
    ):
        pupils[row.student_id] = row
        for guardian in row.guardians:
            households[guardian].append(row)
    return pupils, households


def distribution(entries):
    return {
        (credit.pk, charge): amount
        for credit in settle(entries)
        for charge, amount in credit.allocations
    }


def changes(model, event, before, after, reconstructed=False):
    for credit, charge in sorted(before.keys() | after.keys()):
        delta = after.get((credit, charge), 0) - before.get((credit, charge), 0)
        if delta:
            yield model(
                credit_id=credit,
                charge_id=charge,
                event_id=event.pk,
                amount=delta,
                reconstructed=reconstructed,
            )


def allocate(event):
    if event.student_id:
        entries = list(Entry.objects.filter(student_id=event.student_id).order_by("pk"))
        if entries[-1].pk != event.pk:
            raise ValueError("Unexpected journal sequence.")
        Allocation.objects.bulk_create(
            changes(
                Allocation, event, distribution(entries[:-1]), distribution(entries)
            )
        )


def opening(apps, editor=None):
    """Reconstruct the opening allocation history, without rewriting any posting."""
    Event = apps.get_model("school", "Entry")
    Delta = apps.get_model("school", "Allocation")
    State = apps.get_model("school", "BillingState")
    Enrol = apps.get_model("school", "Enrollment")
    Link = apps.get_model("school", "GuardianLink")
    if editor is not None:
        # Existing data only proves today's membership. Never infer earlier months.
        guardians = defaultdict(list)
        for pupil, parent in Link.objects.values_list("student_id", "parent_id"):
            guardians[pupil].append(parent)
        day = timezone.localdate()
        State.objects.bulk_create(
            capture(e, e.student, guardians[e.student_id], day, "Opening roster", State)
            for e in Enrol.objects.filter(current=True).select_related("student")
        )
    events = Event.objects.exclude(student=None).order_by("student_id", "id")
    rows = []
    for _, items in groupby(events.iterator(), attrgetter("student_id")):
        prior = {}
        history = []
        for event in items:
            history.append(event)
            current = distribution(history)
            rows.extend(changes(Delta, event, prior, current, True))
            prior = current
    Delta.objects.bulk_create(rows)
