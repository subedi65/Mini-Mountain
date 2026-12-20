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
    if not actor.groups.filter(name="founder").exists() or actor == task.maker:
        raise PermissionDenied()
    if (
        task.decision != "Pending"
        or decision not in ["Approve", "Reject"]
        or not reason.strip()
    ):
        raise ValueError("Already decided or missing decision details.")
    if decision == "Approve" and task.kind == "Aid terms":
        scholarship, sibling = map(int, task.note.split("/"))
        Student.objects.filter(pk=task.student_id).update(
            scholarship=scholarship, sibling=sibling
        )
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
    task.decision = decision
    task.checker = actor
    task.reason = reason
    task.decided = timezone.now()
    task.save()
    Audit.objects.create(
        actor=actor, action=f"{decision} request {pk}: {task.reference}"[:150]
    )


CASH = ("Payment", "Refund", "Expense", "Salary", *HELD)


def has_sibling(s):
    from django.db.models import Q

    guardians = [s.guardian_id, *s.guardianlink_set.values_list("parent_id", flat=True)]
    return (
        Student.objects.filter(
            Q(guardian_id__in=guardians) | Q(guardianlink__parent_id__in=guardians),
            status="Active",
        )
        .exclude(pk=s.pk)
        .exists()
    )


def normalize(ref):
    ref = ref.strip().upper()
    if ref.startswith(("I-", "REV-")):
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
    if approval and (
        approval.maker != actor
        or approval.reference != normalize(reference)
        or approval.decision != "Pending"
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


@transaction.atomic
def invoice(actor, s, fee, month):
    month = digits(month.strip().upper())
    lock("journal")
    first = period_start(month)
    if month.startswith("BS ") != fee.bs:
        raise ValueError("Use the calendar configured for this fee.")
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
    discount = 0
    if price.aid:
        discount = s.scholarship
        if s.sibling and has_sibling(s):
            discount += s.sibling
    amount = (Decimal(price.amount) * (100 - discount) / 100).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )
    if amount < 0:
        raise ValueError("Aid exceeds 100%.")
    return Entry.objects.get_or_create(
        reference=f"I-{s.pk}-{fee.name}-{month}",
        defaults=dict(
            actor=actor,
            student=s,
            kind="Invoice",
            amount=amount,
            policy=policy,
            note=f"{fee.room} · NPR {price.amount} less {discount}%",
        ),
    )


@transaction.atomic
def bill(actor, day, scheduled=False):
    job = lock("billing")
    if scheduled and job.completed == day:
        return 0
    guard()
    count = 0
    for fee in Fee.objects.filter(starts__isnull=False).select_related("room"):
        year, month, _ = month_parts(day, fee.bs)
        sy, sm, _ = month_parts(fee.starts, fee.bs)
        elapsed = (year - sy) * 12 + month - sm
        key = ("BS " if fee.bs else "") + f"{year:04}-{month:02}"
        if (
            elapsed < 0
            or elapsed % fee.interval
            or (fee.ends and period_start(key) > fee.ends)
        ):
            continue
        for e in Enrollment.objects.filter(
            current=True, room=fee.room, student__status="Active"
        ).select_related("student"):
            if fee.name.casefold() == "bus" and not e.student.bus_id:
                continue
            count += invoice(actor, e.student, fee, key)[1]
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
    for entry in entries.select_related("source"):
        kind = category(entry)
        totals[kind] += entry.amount
        if kind in CASH:
            net -= entry.amount
    return dict(totals), net


def balances():
    amounts = defaultdict(Decimal)
    for student, amount in (
        Entry.objects.exclude(student=None)
        .exclude(kind__in=HELD)
        .values_list("student_id", "amount")
    ):
        amounts[student] += amount
    return {k: v for k, v in amounts.items() if v > 0}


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
    for entry in ledger.select_related("source"):
        if category(entry) in CASH:
            months[timezone.localtime(entry.created).month] -= entry.amount
    for month in range(1, 13):
        movement = months[month]
        trend.append((month, movement, abs(movement)))
    peak = max([v[2] for v in trend] + [1])
    if len(period) > 4:
        ledger = ledger.filter(created__month=int(period[-2:]))
    totals, net = summarize(ledger)
    today_net = summarize(Entry.objects.filter(created__date=today))[1]
    closes = Close.objects.order_by("-day")[:31]
    due = balances()
    outstanding = sum(due.values())
    if cash:
        expenses = ledger.filter(student=None).order_by("-pk")
    return render(request, "finance.html", locals())
