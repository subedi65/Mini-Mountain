"""Posting rules. Amounts are signed from the pupil's perspective."""

import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.utils import timezone
from django.shortcuts import render, redirect
from django.http import HttpResponseForbidden
from django.views.decorators.cache import never_cache
from django import forms
from .models import Entry, Close, Fee, Enrollment, Audit, HELD
from .locale import SchoolDate, translate_form, period_start, month_parts, digits
from .ledger import Request, guard, lock, is_closed, Rate, Account
from django.core.exceptions import PermissionDenied
from .models import Student

RESTRICTED = {
    "Refund",
    "Reversal",
    "Deposit return",
    "Discount",
    "Scholarship",
    "Credit",
}


@transaction.atomic
def review(actor, pk, decision, reason):
    guard()
    task = Request.objects.select_for_update().get(pk=pk)
    if (
        not actor.is_active
        or not actor.groups.filter(name="founder").exists()
        or actor == task.maker
    ):
        raise PermissionDenied()
    if (
        task.decision != "Pending"
        or decision not in ["Approve", "Reject"]
        or not reason.strip()
    ):
        raise ValueError("Already decided or missing decision details.")
    task.decision = decision
    task.checker = actor
    task.reason = reason
    task.decided = timezone.now()
    task.save()
    if decision == "Approve" and task.kind == "Aid terms":
        scholarship, sibling = map(int, task.note.split("/"))
        if min(scholarship, sibling) < 0 or scholarship + sibling > 100:
            raise ValueError("Invalid aid terms.")
        pupil = Student.objects.select_for_update().get(pk=task.student_id)
        pupil.scholarship = scholarship
        pupil.sibling = sibling
        pupil.save(update_fields=["scholarship", "sibling"])
    elif decision == "Approve":
        post(
            task.maker,
            task.student,
            task.kind,
            task.amount,
            task.reference,
            task.note,
            task.source,
            approval=task,
        )
    Audit.objects.create(
        actor=actor, action=f"{decision} request {pk}: {task.reference}"[:150]
    )


CASH = ("Payment", "Refund", "Expense", "Salary", *HELD)


def normalize(ref):
    ref = ref.strip().upper()
    if ref.startswith(("I-", "REV-", "S-")):
        raise ValueError("Reserved reference prefix.")
    return ref


@transaction.atomic
def post(
    actor,
    student,
    kind,
    amount,
    reference,
    note,
    source=None,
    targets=None,
    expense=None,
    approval=None,
):
    guard()
    targets = list(targets or [])
    if targets and (
        kind != "Payment"
        or Entry.objects.filter(student=student, kind="Invoice", pk__in=targets).count()
        != len(targets)
    ):
        raise ValueError("Select this pupil’s invoices only.")
    if expense and (expense.category != "Expense" or kind != "Expense"):
        raise ValueError("Choose an expense account only for expenses.")
    from .access import require

    require(actor, "accountant")
    if kind not in {
        *RESTRICTED,
        "Payment",
        "Debit",
        "Deposit received",
        "Salary",
        "Expense",
    }:
        raise ValueError("Unknown posting type.")
    if kind != "Reversal" and (student is None) != (kind in ("Salary", "Expense")):
        raise ValueError("Incorrect account for this posting.")
    amount = Decimal(amount)
    if (
        not reference.strip()
        or len(reference.strip().upper()) > 150
        or not amount.is_finite()
        or amount.as_tuple().exponent < -2
    ):
        raise ValueError("Check reference and amount in paisa.")
    if approval and (
        approval.maker != actor
        or approval.reference != normalize(reference)
        or not Request.objects.filter(
            pk=approval.pk,
            maker=actor,
            decision="Approve",
            checker__isnull=False,
            amount=amount,
            kind=kind,
            student=student,
            source=source,
            reference=normalize(reference),
            note=note,
        ).exists()
    ):
        raise PermissionDenied
    if not approval and Request.objects.filter(reference=normalize(reference)).exists():
        from django.db import IntegrityError

        raise IntegrityError("Reserved reference.")

    if amount <= 0:
        raise ValueError("Amount must be positive.")
    reference = normalize(reference)
    if kind in CASH and Close.objects.filter(day=timezone.localdate()).exists():
        raise ValueError("Cash is already closed today.")
    if kind in ("Refund", "Deposit return", "Reversal"):
        if not source or source.student != student or source.source_id:
            raise ValueError("Select the original transaction.")
        if source.adjustments.filter(kind="Reversal").exists():
            raise ValueError("Already reversed.")
        if kind == "Reversal":
            if (
                source.adjustments.exists()
                or amount != abs(source.amount)
                or source.kind in HELD
            ):
                raise ValueError(
                    "Reverse the full unadjusted amount. Use deposit return for deposits."
                )
            if (
                source.kind in CASH
                and Close.objects.filter(day=timezone.localdate()).exists()
            ):
                raise ValueError("Cash is already closed today.")
            amount = -source.amount
        else:
            required = "Payment" if kind == "Refund" else "Deposit received"
            if source.kind != required or amount > -source.amount - sum(
                a.amount for a in source.adjustments.all()
            ):
                raise ValueError("Check the original payment and available amount.")
    elif source:
        raise ValueError(
            "Original reference only applies to refunds, returns or reversals."
        )
    if kind in RESTRICTED and not approval:
        if Entry.objects.filter(reference=reference).exists():
            raise ValueError("Duplicate reference.")
        return Request.objects.create(
            maker=actor,
            student=student,
            kind=kind,
            amount=abs(amount),
            reference=reference,
            note=note,
            source=source,
        )
    if kind in ("Payment", "Discount", "Scholarship", "Credit", "Deposit received"):
        amount = -amount
    return Entry.objects.create(
        actor=actor,
        student=student,
        kind=kind,
        amount=amount,
        reference=reference,
        note=note,
        source=source,
        targets=targets,
        expense=expense,
    )


def cutoff(first, bs):
    from datetime import timedelta

    # The last day of the billing month, including short BS months.
    if first.year == 9999 and first.month == 12:
        raise ValueError("Unsupported billing period.")
    if bs:
        import nepali_datetime

        if month_parts(first, True)[:2] == (
            nepali_datetime.date.max.year,
            nepali_datetime.date.max.month,
        ):
            return nepali_datetime.date.max.to_datetime_date()
    last = first + timedelta(days=26)
    while month_parts(last + timedelta(days=1), bs)[:2] == month_parts(first, bs)[:2]:
        last += timedelta(days=1)
    return last


def policy_for(fee, first):
    """The original fee remains the baseline until its first explicit revision."""
    revision = max(
        (r for r in fee.schedule_set.all() if r.effective <= first),
        key=lambda r: r.effective,
        default=None,
    )
    if revision:
        revision.bs = fee.bs
    return revision or fee


def opted_in(fee, policy, first):
    from .models import ServicePeriod

    if not getattr(policy, "optional", False) and fee.name.strip().casefold() not in {
        "computer",
        "dance",
        "singing",
    }:
        return None
    return set(
        ServicePeriod.objects.filter(
            fee=fee, starts__lte=cutoff(first, fee.bs), ends__gte=first
        ).values_list("student_id", flat=True)
    )


def in_schedule(fee, first):
    if not fee.starts:
        return True
    year, month, _ = month_parts(first, fee.bs)
    sy, sm, _ = month_parts(fee.starts, fee.bs)
    elapsed = (year - sy) * 12 + month - sm
    return (
        elapsed >= 0
        and not elapsed % fee.interval
        and (not fee.ends or first <= fee.ends)
    )


def _charge(actor, fee, month, first, state, households, scheduled):
    from .models import InvoiceBasis

    if not state or state.enrollment.room_id != fee.room_id:
        raise ValueError(
            "No active class record for that month. Check billing history."
        )
    if fee.name.strip().casefold() == "bus" and not state.bus_id:
        raise ValueError("No transport recorded for that month.")
    if is_closed(first.strftime("%Y-%m")):
        raise ValueError("Billing period closed.")
    policy = (
        Rate.objects.filter(fee=fee, effective__lte=first)
        .order_by("-effective")
        .first()
    )
    price = policy or fee
    if price.amount <= 0:
        raise ValueError("Configure a positive rate.")
    related = None
    scholarship = state.scholarship if price.aid else 0
    if price.aid and state.sibling:
        related = next(
            (
                other
                for g in state.guardians
                for other in households[g]
                if other.student_id != state.student_id
            ),
            None,
        )
    sibling = state.sibling if related else 0
    discount = scholarship + sibling
    amount = (Decimal(price.amount) * (100 - discount) / 100).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )
    if amount < 0:
        raise ValueError("Aid exceeds 100%.")
    item, created = Entry.objects.get_or_create(
        reference=f"I-{state.student_id}-{fee.name}-{month}",
        defaults=dict(
            actor=actor,
            student_id=state.student_id,
            kind="Invoice",
            amount=amount,
            policy=policy,
            note=f"{fee.room} · NPR {price.amount} less {discount}%"[:150],
        ),
    )
    if created:
        InvoiceBasis.objects.create(
            invoice=item,
            fee=fee,
            state=state,
            period=month,
            base=price.amount,
            scholarship=scholarship,
            sibling=sibling,
            sibling_state=related,
            scheduled=scheduled,
        )
    return item, created


@transaction.atomic
def invoice(actor, s, fee, month):
    from .access import require
    from .billing_history import roster

    require(actor, "admin", "accountant")
    guard()
    month = digits(month.strip().upper())
    first = period_start(month)
    if month.startswith("BS ") != fee.bs:
        raise ValueError("Use the calendar configured for this fee.")
    policy = policy_for(fee, first)
    eligible = opted_in(fee, policy, first)
    if eligible is not None and s.pk not in eligible:
        raise ValueError("No service enrollment for this month.")
    if not in_schedule(policy, first):
        raise ValueError("This month is outside the fee schedule.")
    pupils, households = roster(cutoff(first, fee.bs))
    return _charge(actor, fee, month, first, pupils.get(s.pk), households, False)


@transaction.atomic
def bill(actor, day, scheduled=False, calendar=None):
    from .access import require
    from .billing_history import roster

    require(actor, "accountant")
    job = lock("billing")
    if scheduled and job.completed == day:
        return 0
    guard()
    count = 0
    rosters = {}
    from django.db.models import Q

    fees = (
        Fee.objects.filter(Q(starts__isnull=False) | Q(schedule__isnull=False))
        .distinct()
        .select_related("room")
        .prefetch_related("schedule_set")
    )
    if calendar is not None:
        fees = fees.filter(bs=calendar)
    for fee in fees:
        year, month, _ = month_parts(day, fee.bs)
        key = ("BS " if fee.bs else "") + f"{year:04}-{month:02}"
        first = period_start(key)
        policy = policy_for(fee, first)
        if not policy.starts or not in_schedule(policy, first):
            continue
        eligible = opted_in(fee, policy, first)
        if first not in rosters:
            rosters[first] = roster(cutoff(first, fee.bs))
        pupils, households = rosters[first]
        for state in pupils.values():
            if eligible is not None and state.student_id not in eligible:
                continue
            if state.enrollment.room_id != fee.room_id:
                continue
            if fee.name.strip().casefold() == "bus" and not state.bus_id:
                continue
            count += _charge(actor, fee, key, first, state, households, True)[1]
    if scheduled:
        job.completed = day
        job.save()
    Audit.objects.create(actor=actor, action=f"Billing {day:%Y-%m} · {count} created")
    return count


def category(entry):
    return entry.source.kind if entry.kind == "Reversal" else entry.kind


def summarize(entries):
    totals = defaultdict(Decimal)
    net = Decimal(0)
    for kind, original, amount in entries.values_list("kind", "source__kind", "amount"):
        if kind == "Reversal":
            kind = original
        totals[kind] += amount
        if kind in CASH:
            net -= amount
    return dict(totals), net


def balances(student_ids=None, as_of=None):
    amounts = defaultdict(Decimal)
    entries = Entry.objects.exclude(student=None).exclude(kind__in=HELD)
    if as_of is not None:
        entries = entries.filter(created__date__lte=as_of)
    if student_ids is not None:
        entries = entries.filter(student_id__in=student_ids)
    for student, amount in entries.values_list("student_id", "amount"):
        amounts[student] += amount
    return {k: v for k, v in amounts.items() if v > 0}


def aged_balances(as_of):
    """Reconstruct open charges at the selected local date using posting age only."""
    from itertools import groupby
    from operator import attrgetter
    from .ledger import settle

    items = (
        Entry.objects.exclude(student=None)
        .filter(created__date__lte=as_of)
        .order_by("student_id", "id")
    )
    amounts = {}
    for student, rows in groupby(items.iterator(), attrgetter("student_id")):
        buckets = [Decimal(0) for _ in range(4)]
        for row in settle(rows):
            if row.remaining:
                age = (as_of - timezone.localtime(row.created).date()).days
                buckets[sum(age > threshold for threshold in (30, 60, 90))] += (
                    row.remaining
                )
        if any(buckets):
            amounts[student] = buckets
    return amounts


class Reconcile(forms.Form):
    day = SchoolDate()
    counted = forms.DecimalField(
        max_digits=14,
        decimal_places=2,
        label="Counted net movement (cash in minus cash out)",
    )
    note = forms.CharField(max_length=150)


@login_required
@never_cache
def statement(request):
    roles = set(request.user.groups.values_list("name", flat=True))
    if not roles.intersection({"founder", "accountant", "admin"}):
        return HttpResponseForbidden()
    cash = "accountant" in roles
    today = timezone.localdate()
    form = translate_form(Reconcile(request.POST or None))
    if request.method == "POST":
        if not cash:
            return HttpResponseForbidden()
        if form.is_valid():
            d = form.cleaned_data
            try:
                with transaction.atomic():
                    lock("journal")
                    if is_closed(d["day"].strftime("%Y-%m")):
                        raise ValueError("Reopen this month before reconciling.")
                    if d["day"] > today:
                        raise ValueError("Choose today or earlier.")
                    expected = summarize(Entry.objects.filter(created__date=d["day"]))[
                        1
                    ]
                    Close.objects.create(actor=request.user, expected=expected, **d)
                    Audit.objects.create(
                        actor=request.user, action=f"Cash close {d['day']}"
                    )
                return redirect("/finance/")
            except IntegrityError:
                form.add_error(None, "Already closed.")
            except ValueError as exc:
                form.add_error(None, str(exc))
    period = digits(request.GET.get("period", today.strftime("%Y-%m")))
    if not re.fullmatch(r"20[0-9]{2}(-(0[1-9]|1[0-2]))?", period):
        from django.http import HttpResponseBadRequest

        return HttpResponseBadRequest("Use YYYY or YYYY-MM.")
    ledger = Entry.objects.filter(created__year=int(period[:4]))
    trend = []
    months = defaultdict(Decimal)
    for kind, original, created, amount in ledger.values_list(
        "kind", "source__kind", "created", "amount"
    ):
        if (original if kind == "Reversal" else kind) in CASH:
            months[timezone.localtime(created).month] -= amount
    for month in range(1, 13):
        movement = months[month]
        trend.append((month, movement, abs(movement)))
    peak = max([v[2] for v in trend] + [1])
    if len(period) > 4:
        ledger = ledger.filter(created__month=int(period[-2:]))
    totals, net = summarize(ledger)
    today_net = summarize(Entry.objects.filter(created__date=today))[1]
    closes = Close.objects.select_related("actor").order_by("-day")[:31]
    from django.http import HttpResponseBadRequest

    as_of = today
    if request.GET.get("as_of"):
        try:
            as_of = SchoolDate().clean(request.GET["as_of"])
            if as_of > today:
                raise ValueError
        except (forms.ValidationError, ValueError):
            return HttpResponseBadRequest("Choose today or an earlier date.")
    if request.GET.get("as_of") or request.GET.get("export") == "due":
        aging = aged_balances(as_of)
        by_age = list(map(sum, zip(*aging.values()))) if aging else [0] * 4
        due = {pk: sum(amounts) for pk, amounts in aging.items()}
    else:
        due = balances(as_of=as_of)
    if request.GET.get("export") == "due":
        if not (cash or "admin" in roles):
            raise PermissionDenied
        from .exports import export

        return export(
            "outstanding",
            [
                "As of",
                "Pupil",
                "NPR",
                "0-30 days",
                "31-60 days",
                "61-90 days",
                "91+ days",
            ],
            (
                (as_of, pupil, due[pupil.pk], *aging[pupil.pk])
                for pupil in Student.objects.filter(pk__in=due).order_by("id")
            ),
        )
    outstanding = sum(due.values())
    if cash:
        expenses = ledger.filter(student=None).order_by("-pk")
    return render(request, "finance.html", locals())
