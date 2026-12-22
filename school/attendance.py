from collections import Counter
from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction, IntegrityError
from django.db.models import Count, Sum, F
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest
from django.utils import timezone
from .models import (
    Room,
    Enrollment,
    Attendance,
    RollChange,
    StaffDay,
    StaffProfile,
    Payslip,
    Audit,
    Leave,
)
from .access import employees, require
from .finance import post
from .books import period_filter
from .locale import SchoolDate, digits, period_start
from .exports import export

STATES = ["Present", "Late", "Absent", "Leave"]


@login_required
@never_cache
def roll(request):
    roles = set(request.user.groups.values_list("name", flat=True))
    office = bool(roles & {"principal", "admin"})
    if not office and "teacher" not in roles:
        raise PermissionDenied
    rooms = (
        Room.objects.all()
        if office
        else Room.objects.filter(subject__teacher=request.user).distinct()
    )
    room = (
        get_object_or_404(rooms, pk=request.GET["room"])
        if request.GET.get("room", "").isdecimal() and len(request.GET["room"]) < 10
        else rooms.first()
    )
    if not room:
        return HttpResponseBadRequest("No class assignment.")
    try:
        selected = SchoolDate().clean(request.GET.get("day", timezone.localdate()))
        period = digits(request.GET.get("period", selected.strftime("%Y-%m")))
        filters = period_filter(period, "date")
    except (forms.ValidationError, ValueError):
        return HttpResponseBadRequest("Check the date and summary period.")
    roster = list(
        Enrollment.objects.filter(room=room, current=True, student__status="Active")
        .order_by("roll")
        .select_related("student")
    )
    days = (
        Attendance.objects.filter(enrollment__room=room, **filters)
        .select_related("enrollment__student")
        .order_by("date")
    )
    if request.GET.get("export"):
        return export(
            "attendance",
            ["Date", "Student", "Status"],
            ((a.date, a.enrollment.student, a.status) for a in days),
        )
    counts = Counter(a.status for a in days)
    summary = [(state, counts[state]) for state in STATES]
    states = STATES
    leave = set(
        Leave.objects.filter(
            approved=True, date=selected, child_id__in=[e.student_id for e in roster]
        ).values_list("child_id", flat=True)
    )
    with transaction.atomic():
        current = {
            a.enrollment_id: a
            for a in Attendance.objects.select_for_update().filter(
                enrollment__room=room, date=selected
            )
        }
        rows = [(e, current.get(e.pk), e.student_id in leave) for e in roster]
        changes = (
            RollChange.objects.filter(attendance__enrollment__room=room)
            .select_related("actor", "attendance__enrollment__student")
            .order_by("-id")[:15]
        )
        if request.method == "POST":
            reason = request.POST.get("reason", "").strip()[:150]
            try:
                with transaction.atomic():
                    from .terms import working

                    if not working(selected):
                        raise ValueError("School is closed on this date.")
                    changed = 0
                    for e, prior, approved in rows:
                        value = request.POST.get(str(e.pk))
                        if not value or (prior and value == prior.status):
                            continue
                        if value not in STATES or value == "Leave" and not approved:
                            raise ValueError("Leave requires an approved application.")
                        if prior and not reason:
                            raise ValueError("Give a reason for corrections.")
                        before = prior.status if prior else ""
                        item = prior or Attendance(enrollment=e, date=selected)
                        item.present = value in ["Present", "Late"]
                        item.detail = value
                        item.save()
                        RollChange.objects.create(
                            attendance=item,
                            actor=request.user,
                            before=before,
                            after=value,
                            reason=reason,
                        )
                        changed += 1
                    Audit.objects.create(
                        actor=request.user,
                        action=f"Roll {room.pk} {selected} · {changed}",
                    )
                messages.success(request, f"{changed} attendance records saved.")
                return redirect(request.get_full_path())
            except (ValueError, IntegrityError) as err:
                messages.error(
                    request,
                    str(err)
                    if isinstance(err, ValueError)
                    else "Another entry was recorded. Reload.",
                )
    return render(request, "roll.html", locals())


class Pay(forms.Form):
    staff = forms.ModelChoiceField(StaffProfile.objects.all())
    month = forms.CharField(max_length=7, help_text="YYYY-MM")
    allowance = forms.DecimalField(
        min_value=0, max_digits=10, decimal_places=2, initial=0
    )
    deduction = forms.DecimalField(
        min_value=0, max_digits=10, decimal_places=2, initial=0
    )


@login_required
@never_cache
def personnel(request):
    roles = set(request.user.groups.values_list("name", flat=True))
    cash = "accountant" in roles
    office = bool(roles & {"admin", "principal"})
    if not employees().filter(pk=request.user.pk).exists():
        raise PermissionDenied
    period = digits(request.GET.get("period", timezone.localdate().strftime("%Y-%m")))
    try:
        filters = period_filter(period, "date")
    except ValueError:
        return HttpResponseBadRequest("Check reporting period.")
    staff = employees().annotate(subjects=Count("subject", distinct=True))
    if not office and not cash:
        staff = staff.filter(pk=request.user.pk)
    attendance = StaffDay.objects.filter(staff__in=staff, **filters).select_related(
        "staff"
    )
    from .models import ClassSlot
    from datetime import datetime

    minutes = Counter()
    for slot in ClassSlot.objects.filter(
        subject__teacher__in=staff, **filters
    ).select_related("subject"):
        minutes[slot.subject.teacher_id] += int(
            (
                datetime.combine(slot.date, slot.end)
                - datetime.combine(slot.date, slot.start)
            ).total_seconds()
            / 60
        )
    for teacher in staff:
        teacher.hours = round(minutes[teacher.pk] / 60, 2)
    counts = Counter((row.staff_id, row.status) for row in attendance)
    rows = [
        (person, *[counts[person.pk, state] for state in STATES]) for person in staff
    ]
    if request.GET.get("export"):
        return export(
            "staff",
            [
                "Staff",
                "Present",
                "Late",
                "Absent",
                "Leave",
                "Subjects",
                "Scheduled hours",
            ],
            ((*r, r[0].subjects, r[0].hours) for r in rows),
        )
    pay = Pay(request.POST or None)
    pay.fields["staff"].queryset = StaffProfile.objects.filter(
        user__in=employees(), user__is_active=True
    )
    if request.method == "POST":
        if not cash:
            raise PermissionDenied
        if pay.is_valid():
            d = pay.cleaned_data
            try:
                with transaction.atomic():
                    d["month"] = period_start(d["month"])
                    profile = d["staff"]
                    d["basic"] = profile.salary
                    net = profile.salary + d["allowance"] - d["deduction"]
                    entry = post(
                        request.user,
                        None,
                        "Salary",
                        net,
                        f"PAY-{profile.pk}-{d['month']}",
                        profile.display_name,
                    )
                    Payslip.objects.create(entry=entry, **d)
                    Audit.objects.create(
                        actor=request.user, action=f"Payroll {entry.pk}"
                    )
                return redirect(request.path)
            except (IntegrityError, ValueError):
                pay.add_error(
                    None,
                    "Check net pay and month. Only one salary per staff member per month.",
                )
    slips = (
        Payslip.objects.filter(staff__user__in=staff)
        .select_related("entry", "staff")
        .order_by("-month")
    )
    if not cash and "admin" not in roles:
        slips = slips.filter(staff__user=request.user)
    return render(request, "personnel.html", locals())
