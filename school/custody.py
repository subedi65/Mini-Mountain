"""Holder balances and witnessed counts of unassigned equipment."""

from django import forms
from django.db import transaction
from django.db.models import Sum, Case, When, F, BigIntegerField
from django.utils import timezone
from .access import employees, require
from .ledger import lock
from .models import Stock, StockEvent, Movement, Audit


class Custody(forms.Form):
    asset = forms.ModelChoiceField(Stock.objects.filter(category="Equipment"))
    operation = forms.ChoiceField(
        choices=[
            ("Assign", "Assign to staff"),
            ("Release", "Return from staff"),
            ("Count", "Count available units"),
        ]
    )
    holder = forms.ModelChoiceField(employees(), required=False)
    units = forms.IntegerField(min_value=0, max_value=2147483647)
    note = forms.CharField(max_length=150)


def balances(items):
    return (
        StockEvent.objects.filter(item__in=items, holder__isnull=False)
        .values("item__asset_code", "holder__username")
        .annotate(
            held=Sum(
                Case(
                    When(kind="Assign", then=F("quantity")),
                    default=-F("quantity"),
                    output_field=BigIntegerField(),
                )
            )
        )
        .filter(held__gt=0)
        .order_by("item__asset_code", "holder__username")
    )


@transaction.atomic
def reconcile(actor, asset, operation, holder, units, note):
    require(actor, "admin")
    lock("journal")
    asset = Stock.objects.select_for_update().get(pk=asset.pk, category="Equipment")
    before = asset.available
    if operation == "Count":
        if holder:
            raise ValueError("Count only unassigned units. Leave holder empty.")
        after = units
        kind = "Increase" if after > before else "Decrease"
    else:
        if not holder or not units:
            raise ValueError("Choose a staff holder and positive quantity.")
        if operation == "Assign":
            if not holder.is_active or units > before:
                raise ValueError("Check active holder and available units.")
            after = before - units
            kind = "Issue"
        else:
            held = balances([asset]).filter(holder=holder).first()
            if not held or units > held["held"]:
                raise ValueError("Return only units held by this staff member.")
            after = before + units
            kind = "Return"
    if after > 2147483647:
        raise ValueError("Quantity out of range.")
    event = StockEvent.objects.create(
        actor=actor,
        item=asset,
        kind=operation,
        holder=holder,
        quantity=units,
        before=before,
        after=after,
        note=note,
    )
    if after != before:
        Movement.objects.create(
            actor=actor,
            item=asset,
            kind=kind,
            quantity=abs(after - before),
            day=timezone.localdate(),
            reason=f"Custody #{event.pk} · {note}"[:150],
        )
        asset.available = after
        asset.save(update_fields=["available"])
    Audit.objects.create(
        actor=actor, action=f"Equipment {asset.pk} · {operation} #{event.pk}"
    )
