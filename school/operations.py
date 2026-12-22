from datetime import timedelta
from django import forms
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponseBadRequest
from django.core.paginator import Paginator
from django.utils import timezone
from .models import Bus, Student, Stock, TransportLog, Movement, Loan, Audit
from .access import employees, require
from .locale import SchoolDate, digits
from .ledger import lock
from .finance import post
from .books import period_filter
from .exports import export


def assign(student, status, bus, stop=None, run=None):
    if stop and not bus:
        raise ValueError("Choose a bus for this pickup point.")
    if bus:
        bus = Bus.objects.select_for_update().get(pk=bus.pk)
        run = run or student.run
        if stop and stop.bus_id != bus.pk:
            raise ValueError("Pickup point must be on this bus.")
        if (
            status == "Active"
            and bus.student_set.filter(run=run, status="Active")
            .exclude(pk=student.pk)
            .count()
            >= bus.capacity
        ):
            raise ValueError("This run is full. Choose another.")
    student.status = status
    student.bus = bus
    student.run = run or 1
    student.stop = stop if bus else None
    student.save(update_fields=["bus", "run", "status", "stop"])


class Cost(forms.Form):
    amount = forms.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, required=False
    )
    reference = forms.CharField(max_length=80, required=False)


class Fuel(Cost, forms.ModelForm):
    day = SchoolDate()

    class Meta:
        model = TransportLog
        fields = ["bus", "day", "kind", "litres", "distance", "next_service"]


class Adjust(Cost, forms.ModelForm):
    day = SchoolDate()

    class Meta:
        model = Movement
        fields = ["item", "kind", "quantity", "reason", "day"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = Stock.objects.filter(category="Equipment")


class Checkout(forms.Form):
    copy = forms.ModelChoiceField(
        Stock.objects.filter(category="Book").exclude(
            pk__in=Loan.objects.filter(returned=None).values("copy")
        )
    )
    student = forms.ModelChoiceField(
        Student.objects.filter(status="Active"), required=False
    )
    staff = forms.ModelChoiceField(employees(), required=False)
    due = SchoolDate()

    def clean(self):
        d = super().clean()
        if bool(d.get("student")) == bool(d.get("staff")):
            raise forms.ValidationError("Select one student or staff member.")
        if d.get("due") and d["due"] <= timezone.localdate():
            raise forms.ValidationError("Choose a future due date.")
        return d


def expense(user, form, note):
    require(user, "accountant")
    d = form.cleaned_data
    if not d.get("reference") or not d.get("amount"):
        raise ValueError("Enter a cost and unique payment reference.")
    return post(user, None, "Expense", d["amount"], d["reference"], note)


def save_resource(request, area, form):
    user = request.user
    d = form.cleaned_data
    if area == "library":
        item = Loan.objects.create(lent=timezone.localdate(), **d)
    elif area == "transport":
        item = form.save(commit=False)
        item.entry = expense(user, form, f"{item.bus} · {item.kind}")
        item.save()
    else:
        item = form.save(commit=False)
        item.actor = user
        asset = Stock.objects.select_for_update().get(pk=item.item_id)
        if item.kind == "Purchase" or (item.kind == "Maintenance" and d.get("amount")):
            item.entry = expense(
                user, form, f"{asset.asset_code} · {item.reason}"[:150]
            )
        elif d.get("amount") or d.get("reference"):
            raise ValueError("Costs only apply to purchases and maintenance.")
        delta = {"Issue": -1, "Decrease": -1, "Maintenance": 0}.get(item.kind, 1)
        asset.available += delta * item.quantity
        if asset.available < 0:
            raise ValueError("Insufficient available stock.")
        item.save()
        asset.save(update_fields=["available"])
    Audit.objects.create(actor=user, action=f"{area} · {item.pk}")


@never_cache
@login_required
def resources(request, area):
    require(request.user, "admin", "accountant", "principal")
    admin = request.user.groups.filter(name="admin").exists()
    cash = request.user.groups.filter(name="accountant").exists()
    today = timezone.localdate()
    editable = {"library": admin, "inventory": admin or cash, "transport": cash}[area]
    form = (
        {"library": Checkout, "inventory": Adjust, "transport": Fuel}[area](
            request.POST or None
        )
        if editable
        else None
    )
    from .custody import Custody, reconcile, balances
    from .models import StockEvent

    manage_stock = area == "inventory" and request.POST.get("action") == "custody"
    if area == "inventory" and admin:
        custody = Custody(request.POST if manage_stock else None)
        if manage_stock:
            form = Adjust()
    if request.method == "POST":
        if not editable:
            raise PermissionDenied
        try:
            with transaction.atomic():
                lock("journal")
                if manage_stock:
                    if not admin:
                        raise PermissionDenied
                    if not custody.is_valid():
                        raise ValueError("Check the fields below.")
                    reconcile(request.user, **custody.cleaned_data)
                elif area == "library" and request.POST.get("action") in (
                    "Return",
                    "Renew",
                ):
                    pk = request.POST.get("loan", "")
                    if not pk.isdecimal() or len(pk) > 10:
                        raise ValueError("Check loan number.")
                    loan = get_object_or_404(
                        Loan.objects.select_for_update(), pk=pk, returned=None
                    )
                    if request.POST["action"] == "Return":
                        loan.returned = today
                    else:
                        loan.due = max(today, loan.due) + timedelta(days=14)
                        loan.renewed += 1
                    loan.save()
                    Audit.objects.create(
                        actor=request.user,
                        action=f"Loan {loan.pk} {request.POST['action']}",
                    )
                elif form.is_valid():
                    save_resource(request, area, form)
                else:
                    raise ValueError("Check the fields below.")
            messages.success(request, "Saved.")
            return redirect(request.get_full_path())
        except (ValueError, IntegrityError) as exc:
            messages.error(
                request,
                str(exc)
                if isinstance(exc, ValueError)
                else "Duplicate reference or record.",
            )
    q = request.GET.get("q", "")[:80]
    period = digits(request.GET.get("period", today.strftime("%Y-%m")))
    try:
        filters = period_filter(period, "day")
    except ValueError:
        return HttpResponseBadRequest("Invalid reporting period.")
    if area == "transport":
        buses = Bus.objects.all()
        bus = (
            get_object_or_404(buses, pk=q)
            if q.isdecimal() and len(q) < 10
            else buses.first()
        )
        log = (
            TransportLog.objects.filter(**filters, bus=bus)
            .select_related("entry")
            .prefetch_related("entry__adjustments")
        )
        soon = today + timedelta(days=30)
        if bus:
            crew = bus.crew_set.all()
            deadlines = bus.vehicledeadline_set.filter(
                completed=None, due__lte=soon
            ).order_by("due")
            service = (
                bus.transportlog_set.exclude(entry__adjustments__kind="Reversal")
                .filter(next_service__isnull=False)
                .order_by("-day", "-id")
                .first()
            )
        valid = [x for x in log if not x.entry.adjustments.all()]
        cost = sum(x.entry.amount for x in valid)
        litres = sum(x.litres for x in valid if x.kind == "Fuel")
        km = sum(x.distance for x in valid if x.kind == "Fuel")
        efficiency = round(km / litres, 2) if litres else None
        run = request.GET.get("run", "1")
        if not run.isdecimal() or len(run) > 5 or not 1 <= int(run) <= 32767:
            return HttpResponseBadRequest("Choose a run.")
        runs = (
            Student.objects.filter(bus=bus, status="Active")
            .values_list("run", flat=True)
            .distinct()
            .order_by("run")
        )
        records = (
            Student.objects.filter(bus=bus, run=int(run), status="Active")
            .select_related("stop__bus")
            .order_by("stop__pickup", "id")
            if bus
            else Student.objects.none()
        )
        if request.GET.get("export"):
            return export(
                "passengers",
                ["Day", "Bus", "Run", "Student", "Pickup"],
                ((today, bus, run, s, s.stop or "") for s in records),
            )
    elif area == "library":
        loans = Loan.objects.select_related("copy", "student", "staff").order_by("-id")
        mode = request.GET.get("mode", "active")
        if mode != "all":
            loans = loans.filter(returned=None)
        if mode == "overdue":
            loans = loans.filter(due__lt=today)
        loans = loans.filter(
            Q(copy__name__icontains=q)
            | Q(copy__asset_code__icontains=q)
            | Q(student__name__icontains=q)
            | Q(staff__username__icontains=q)
        )
        if request.GET.get("export"):
            return export(
                "loans",
                ["Copy", "Borrower", "Due", "Returned"],
                (
                    (l.copy, l.staff or l.student, l.due, l.returned or "")
                    for l in loans
                ),
            )
        log = Paginator(loans, 20).get_page(request.GET.get("l"))
        records = (
            Stock.objects.filter(category="Book")
            .select_related("title")
            .filter(
                Q(name__icontains=q)
                | Q(asset_code__icontains=q)
                | Q(title__author__icontains=q)
                | Q(title__name__icontains=q)
            )
        )
        borrowed = set(
            Loan.objects.filter(returned=None).values_list("copy_id", flat=True)
        )
    else:
        records = Stock.objects.filter(category="Equipment").filter(
            Q(name__icontains=q)
            | Q(asset_code__icontains=q)
            | Q(department__icontains=q)
        )
        held = balances(records)
        counts = (
            StockEvent.objects.filter(item__in=records, kind="Count")
            .select_related("actor", "item")
            .order_by("-pk")[:20]
        )
        log = (
            Movement.objects.filter(**filters, item__in=records)
            .select_related("actor", "item", "entry")
            .prefetch_related("entry__adjustments")
            .order_by("-id")
        )
        if request.GET.get("export"):
            return export(
                "inventory",
                ["Equipment", "Category", "Available", "Condition", "Service"],
                (
                    (s, s.department, s.available, s.condition, s.service_due or "")
                    for s in records
                ),
            )
    rows = Paginator(
        records.order_by("id") if area != "transport" else records,
        50 if area == "transport" else 20,
    ).get_page(request.GET.get("p"))
    params = request.GET.copy()
    params.pop("p", None)
    params.pop("l", None)
    query = params.urlencode()
    return render(request, "resources.html", locals())
