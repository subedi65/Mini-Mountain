from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render, get_object_or_404
from django.utils import timezone
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, F
from .models import Account, Entry, Request, PeriodEvent, Close, Audit
from .ledger import totals, is_closed, lock
from .finance import review
from .locale import digits
from datetime import date
import re


def period_filter(period, field):
    if not re.fullmatch(r"20\d\d(-\d\d(-\d\d)?)?", period):
        raise ValueError()
    day = date.fromisoformat((period + "-01-01")[:10])
    parts = [day.year, day.month, day.day][: len(period.split("-"))]
    return {
        field + "__" + key: value for key, value in zip(["year", "month", "day"], parts)
    }


@login_required
@never_cache
def books(request):
    roles = set(request.user.groups.values_list("name", flat=True))
    founder = "founder" in roles
    if not roles & {"founder", "accountant", "admin"}:
        raise PermissionDenied
    period = digits(request.GET.get("period", timezone.localdate().strftime("%Y-%m")))
    try:
        filters = period_filter(period, "created")
    except ValueError:
        return HttpResponseBadRequest("Use YYYY, YYYY-MM or YYYY-MM-DD.")
    if request.method == "POST":
        if not founder:
            raise PermissionDenied
        reason = request.POST.get("reason", "").strip()[:140]
        decision = request.POST.get("decision")
        try:
            with transaction.atomic():
                lock("journal")
                if not reason:
                    raise ValueError("Provide a reason.")
                if decision in ["Close", "Reopen"] and len(period) == 7:
                    if bool(is_closed(period)) == (decision == "Close"):
                        raise ValueError("No change needed.")
                    if decision == "Close":
                        current = Entry.objects.filter(**filters)
                        if unreconciled(current):
                            raise ValueError("Reconcile cash days before closing.")
                        if Close.objects.filter(**period_filter(period, "day")).exclude(
                            counted=F("expected")
                        ).exists() and not request.POST.get("acknowledge"):
                            raise ValueError(
                                "Review and acknowledge each daily variance."
                            )
                        trial = totals(current)
                        if sum(d - c for d, c in trial.values()):
                            raise ValueError("Trial balance mismatch.")
                    PeriodEvent.objects.create(
                        actor=request.user,
                        period=period,
                        closed=decision == "Close",
                        reason=reason,
                    )
                    Audit.objects.create(
                        actor=request.user,
                        action=f"{decision} {period} · {reason}"[:150],
                    )
                else:
                    pk = request.POST.get("task", "")
                    if not pk.isdigit() or len(pk) > 10:
                        raise ValueError("Invalid decision.")
                    review(request.user, int(pk), decision, reason)
            messages.success(request, "Decision recorded.")
        except (ValueError, Request.DoesNotExist) as exc:
            messages.error(request, str(exc))
        return redirect(request.get_full_path())
    pending = Request.objects.filter(checker=None).select_related("maker", "source")
    history = (
        Request.objects.exclude(checker=None)
        .select_related("checker", "maker")
        .order_by("-decided")[:30]
    )
    events = PeriodEvent.objects.select_related("actor").order_by("-pk")[:12]
    closed = is_closed(period)
    journal = Entry.objects.filter(**filters)
    trial = totals(journal)
    through = Entry.objects.all()
    if len(period) == 4:
        end = date(int(period) + 1, 1, 1)
    elif len(period) == 7:
        y, m = map(int, period.split("-"))
        end = date(y + m // 12, m % 12 + 1, 1)
    else:
        from datetime import timedelta

        end = date.fromisoformat(period) + timedelta(days=1)
    closing = totals(through.filter(created__date__lt=end))
    from collections import defaultdict

    headings = defaultdict(int)
    accounts = Account.objects.select_related("statementgroup").order_by("code")
    income = expense = assets = liabilities = equity = turnover = 0
    for a in accounts:
        a.dr, a.cr = trial[a.pk]
        turnover += a.dr
        a.net = a.dr - a.cr
        heading = getattr(getattr(a, "statementgroup", None), "heading", a.name)
        headings[f"{a.category} · {heading}"] += a.net
        debit, credit = closing[a.pk]
        a.balance = debit - credit
        if a.category == "Income":
            income -= a.net
        if a.category == "Expense":
            expense += a.net
        if a.category == "Asset":
            assets += a.balance
        elif a.category == "Liability":
            liabilities -= a.balance
        else:
            equity -= a.balance
    surplus = income - expense
    funding = equity + liabilities
    reconciliation = Close.objects.filter(**period_filter(period, "day")).order_by(
        "-day"
    )
    variance = sum(c.variance for c in reconciliation)
    open_days = unreconciled(journal)
    headings = dict(headings)
    mode = "all" if request.GET.get("mode") == "all" else "cash"
    if mode == "cash":
        journal = journal.filter(
            Q(voucher__debit__code="100") | Q(voucher__credit__code="100")
        )
    rows = Paginator(
        journal.select_related("voucher__debit", "voucher__credit", "actor").order_by(
            "-id"
        ),
        25,
    ).get_page(request.GET.get("p"))
    return render(request, "books.html", locals())


def unreconciled(journal):
    from .finance import CASH
    from django.db.models.functions import TruncDate

    cash = journal.filter(Q(kind__in=CASH) | Q(kind="Reversal", source__kind__in=CASH))
    # Historical synthetic opening imports have no till session.
    return (
        cash.exclude(reference__startswith="S-", note="Synthetic opening records")
        .annotate(day=TruncDate("created"))
        .exclude(day__in=Close.objects.values("day"))
        .values_list("day", flat=True)
        .order_by("day")
        .distinct()
    )
