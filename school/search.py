"""Search only destinations that the signed-in role can open."""

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from .access import family
from .models import Application, Entry, Exam, Page, Stock, Student, Bus
from .locale import digits


@login_required
@never_cache
@require_safe
def search(request):
    roles = set(request.user.groups.values_list("name", flat=True))
    text = request.GET.get("q", "").strip()[:80]
    groups = []

    def add(label, rows):
        rows = list(rows)
        if rows:
            groups.append((label, rows))

    if text:
        number = digits(text).upper().removeprefix("MM-")
        match = Q(name__icontains=text)
        if number.isdecimal() and len(number) <= 10:
            match |= Q(pk=int(number))
        office = roles & {"admin", "principal", "accountant"}
        people = Student.objects.all() if office else family(request.user)
        if "teacher" in roles and not office:
            people = Student.objects.filter(
                Q(pk__in=people)
                | Q(
                    enrollment__current=True,
                    enrollment__room__subject__teacher=request.user,
                )
            ).distinct()
        if office or roles & {"teacher", "parent", "student"}:
            add(
                "Students",
                (
                    (str(s), f"/desk/{s.pk}/")
                    for s in people.filter(match).order_by("name", "id")[:12]
                ),
            )
        if "admin" in roles:
            add(
                "Admissions",
                (
                    (str(a), f"/admissions/{a.pk}/")
                    for a in Application.objects.filter(
                        match, category="Admission"
                    ).order_by("-id")[:12]
                ),
            )
        if roles & {"principal", "admin", "teacher"}:
            exams = Exam.objects.filter(
                Q(name__icontains=text) | Q(subject__name__icontains=text)
            ).select_related("subject__room")
            if not roles & {"admin", "principal"}:
                exams = exams.filter(subject__teacher=request.user)
            add(
                "Examinations",
                (
                    (str(e), f"/exams/{e.pk}/")
                    for e in exams.order_by("-date", "id")[:12]
                ),
            )
        if roles & {"accountant", "admin", "parent", "student", "principal"}:
            charges = Entry.objects.filter(
                student__in=people,
                kind__in=["Invoice", "Payment"],
                reference__icontains=digits(text),
            )
            add(
                "Invoices and receipts",
                (
                    (e.reference, f"/desk/{e.student_id}/receipt/{e.pk}/")
                    for e in charges.order_by("-pk")[:12]
                ),
            )
        if office:
            from urllib.parse import urlencode

            items = Stock.objects.filter(
                Q(name__icontains=text) | Q(asset_code__icontains=text)
            ).order_by("name")[:12]
            add(
                "Library and inventory",
                (
                    (
                        str(s),
                        ("/library/?" if s.category == "Book" else "/inventory/?")
                        + urlencode({"q": s.asset_code}),
                    )
                    for s in items
                ),
            )
            add(
                "Transport",
                (
                    (str(bus), f"/transport/?q={bus.pk}")
                    for bus in Bus.objects.filter(
                        Q(name__icontains=text) | Q(route__icontains=text)
                    ).order_by("pk")[:12]
                ),
            )
        pages = (
            Page.objects.filter(
                Q(name__icontains=text) | Q(name_ne__icontains=text), published=True
            )
            .only("name", "name_ne")
            .order_by("pk")
        )
        add(
            "School pages",
            (
                (
                    (p.name_ne if request.LANGUAGE_CODE == "ne" else "") or p.name,
                    f"/page/{p.pk}/",
                )
                for p in pages[:12]
            ),
        )
    return render(request, "search.html", {"text": text, "groups": groups})
