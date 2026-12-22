from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponseForbidden, HttpResponseBadRequest
from django.views.decorators.cache import never_cache
from django.contrib import messages
from .models import Exam, Result, Enrollment, Subject, Room, Audit, DEVELOPMENT, Rubric
from .finance import balances


def preschool(room):
    return room.name.startswith(("Nursery", "LKG", "UKG"))


def fields(required=True, *, rubrics=None, domains=()):
    if rubrics is None:
        rubrics = Rubric.objects.all()
    items = dict(
        marks=forms.IntegerField(label="Written", required=required, min_value=0),
        internal=forms.IntegerField(required=False, min_value=0),
        practical=forms.IntegerField(required=False, min_value=0),
        development=forms.ChoiceField(
            required=False,
            choices=[("", "Numeric")]
            + DEVELOPMENT
            + [(r.name, r.name + " · " + r.description) for r in rubrics],
        ),
        feedback=forms.CharField(required=False, max_length=150),
    )

    for domain in domains:
        items[f"domain_{domain.pk}"] = forms.ChoiceField(
            label=domain.name,
            required=False,
            choices=[("", "—")] + DEVELOPMENT + [(r.name, r.name) for r in rubrics],
        )
    return items


def build(
    enrollment,
    exam,
    marks,
    internal=None,
    practical=None,
    development="",
    feedback="",
    existing=None,
    domains=None,
    **levels,
):
    if marks is None and not development:
        raise ValueError("Enter written marks or select development.")
    if development and not enrollment.room.name.startswith(("Nursery", "LKG", "UKG")):
        raise ValueError("Developmental assessments are for preschool.")
    from .models import Domain

    if levels:
        domains = {
            d.name: levels[f"domain_{d.pk}"]
            for d in Domain.objects.filter(active=True)
            if levels.get(f"domain_{d.pk}")
        }
    if domains and not development:
        raise ValueError("Select an overall developmental level and add feedback.")
    internal, practical = internal or 0, practical or 0
    result = Result(
        enrollment=enrollment,
        exam=exam,
        marks=(marks or 0) + internal + practical,
        internal=internal,
        practical=practical,
        development=development,
        feedback=feedback,
        domains=domains or None,
    )
    try:
        if existing:
            result.pk = existing.pk
            result._state.adding = False
        result.full_clean()
    except ValidationError as exc:
        raise ValueError(" ".join(exc.messages))
    return result


@login_required
@never_cache
def academics(request, pk=None):
    roles = set(request.user.groups.values_list("name", flat=True))
    principal = "principal" in roles
    office = principal or "admin" in roles
    if not office and "teacher" not in roles:
        return HttpResponseForbidden()
    exams = Exam.objects.select_related("subject__room").order_by("date", "id")
    if not office:
        exams = exams.filter(subject__teacher=request.user)
    rooms = Room.objects.filter(subject__exam__in=exams).distinct().order_by("id")
    if not pk:
        room = request.GET.get("room")
        if room and room.isdecimal() and len(room) < 10:
            exams = exams.filter(subject__room_id=room)
        from django.core.paginator import Paginator

        exams = Paginator(exams, 24).get_page(request.GET.get("p"))
        return render(request, "academics.html", locals())
    exam = get_object_or_404(exams, pk=pk)
    room = exam.subject.room
    teacher = "teacher" in roles and exam.subject.teacher_id == request.user.id
    roster = (
        Enrollment.objects.filter(room=room, current=True, student__status="Active")
        .select_related("student", "room")
        .order_by("roll")
    )
    results = {
        r.enrollment_id: r
        for r in Result.objects.filter(exam=exam).select_related("exam")
    }
    from django.db.models import Count, Avg, Max, Min, F, Q

    trends = (
        Exam.objects.filter(subject=exam.subject)
        .annotate(
            n=Count(
                "result",
                filter=Q(result__approved__isnull=False, result__development=""),
            ),
            low=Min(
                "result__marks",
                filter=Q(result__approved__isnull=False, result__development=""),
            ),
            high=Max(
                "result__marks",
                filter=Q(result__approved__isnull=False, result__development=""),
            ),
            mean=Avg(
                "result__marks",
                filter=Q(result__approved__isnull=False, result__development=""),
            ),
            passed=Count(
                "result",
                filter=Q(
                    result__approved__isnull=False,
                    result__development="",
                    result__marks__gte=F("passing"),
                ),
            ),
        )
        .order_by("date")
    )
    due = balances([e.student_id for e in roster]) if office else {}
    rubrics = list(Rubric.objects.all()) if teacher else []
    from .models import Domain

    domains = (
        list(Domain.objects.filter(active=True)) if teacher and preschool(room) else []
    )
    rows = []
    new = []
    invalid = False
    for e in roster:
        result = results.get(e.pk)
        form = None
        if teacher and not result:
            form = forms.Form(
                request.POST if request.method == "POST" else None, prefix=str(e.pk)
            )
            form.fields.update(fields(False, rubrics=rubrics, domains=domains))
            from .locale import translate_form

            translate_form(form)
            if form.is_bound:
                if not form.is_valid():
                    invalid = True
                elif any(v not in (None, "") for v in form.cleaned_data.values()):
                    try:
                        new.append(build(e, exam, **form.cleaned_data))
                    except ValueError as err:
                        form.add_error(None, str(err))
                        invalid = True
        rows.append((e, result, form, due.get(e.student_id, 0)))
    if request.method == "POST":
        if not teacher:
            return HttpResponseForbidden()
        if not invalid and new:
            try:
                with transaction.atomic():
                    draft = request.POST.get("save_as") == "Draft"
                    if draft:
                        for row in new:
                            row.stage = "Draft"
                    Result.objects.bulk_create(new)
                    from .progress import record

                    for pupil_result in new:
                        record(pupil_result, request.user, "Initial marks")
                    Audit.objects.create(
                        actor=request.user,
                        action=f"Exam {pk} {new[0].stage} {[r.pk for r in new]}"[:150],
                    )
                messages.success(request, f"{len(new)} saved · {new[0].stage}")
                return redirect(request.path)
            except IntegrityError:
                invalid = True
        messages.error(
            request,
            "No rows saved. Check your entries and reload if already submitted.",
        )
    return render(request, "academics.html", locals())


@login_required
@never_cache
def cards(request, pk, kind):
    if not request.user.groups.filter(name__in=["principal", "admin"]).exists():
        return HttpResponseForbidden()
    if kind not in ("report", "admit"):
        return HttpResponseBadRequest()
    exam = get_object_or_404(Exam, pk=pk)
    room = exam.subject.room
    exams = (
        Exam.objects.filter(
            **(
                {"termexam__term": exam.termexam.term}
                if hasattr(exam, "termexam")
                else {"pk": exam.pk}
            )
        )
        .select_related("subject")
        .order_by("date", "start")
    )
    pupils = (
        Enrollment.objects.filter(room=room, current=True, student__status="Active")
        .select_related("student")
        .order_by("roll")
    )
    published = {}
    for result in Result.objects.filter(
        exam__in=exams, approved__isnull=False
    ).select_related("exam__subject"):
        published.setdefault(result.enrollment_id, []).append(result)
    rows = [(e, published.get(e.pk, [])) for e in pupils]
    return render(request, "cards.html", locals())
