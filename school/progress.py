"""A pending revision never replaces the family-visible snapshot before publication."""

from collections import defaultdict
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.cache import never_cache
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django import forms
from .models import Result, ReviewLog, Audit, Exam, Preparation, Enrollment
from .academics import fields, build
from .exports import export


def snapshot(r):
    return dict(
        marks=r.written,
        internal=r.internal,
        practical=r.practical,
        feedback=r.feedback,
        development=r.development,
        domains=r.domains,
    )


def record(result, actor, note):
    ReviewLog.objects.create(
        actor=actor,
        result=result,
        stage=result.stage,
        note=note,
        data=result.proposed or snapshot(result),
    )


@login_required
@never_cache
@transaction.atomic
def workflow(request, pk):
    result = get_object_or_404(Result.objects.select_for_update(), pk=pk)
    roles = set(request.user.groups.values_list("name", flat=True))
    principal = "principal" in roles
    teacher = (
        "teacher" in roles
        and result.exam.subject.teacher == request.user
        and result.enrollment.current
    )
    if not (principal or teacher):
        raise PermissionDenied
    actions = []
    edit = teacher and result.stage in ["Rejected", "Published", "Draft"]
    if edit:
        actions = ["Draft", "Submitted"]
    if principal:
        actions += {
            "Submitted": ["Verified", "Rejected"],
            "Verified": ["Approved", "Rejected"],
            "Approved": ["Published", "Rejected"],
        }.get(result.stage, [])
    form = forms.Form(
        request.POST if request.method == "POST" else None,
        initial=result.proposed or snapshot(result),
    )
    if edit:
        from .academics import preschool
        from .models import Domain

        domains = (
            list(Domain.objects.filter(active=True))
            if preschool(result.enrollment.room)
            else []
        )
        form.fields.update(fields(False, domains=domains))
        for domain in domains:
            form.initial[f"domain_{domain.pk}"] = (
                form.initial.get("domains") or {}
            ).get(domain.name, "")
    form.fields["note"] = forms.CharField(
        max_length=150, label="Review or correction reason"
    )
    if request.method == "POST":
        stage = request.POST.get("stage")
        if stage not in actions:
            raise PermissionDenied
        if form.is_valid():
            note = form.cleaned_data.pop("note")
            try:
                if stage in ("Draft", "Submitted"):
                    draft = build(
                        result.enrollment,
                        result.exam,
                        **form.cleaned_data,
                        existing=result,
                    )
                    if (
                        result.stage == "Published"
                        and not result.reviewlog_set.exists()
                    ):
                        record(result, result.approved, "Prior published version")
                    result.proposed = snapshot(draft)
                if stage == "Published":
                    if result.proposed:
                        draft = build(
                            result.enrollment,
                            result.exam,
                            **result.proposed,
                            existing=result,
                        )
                        for attr in (
                            "marks",
                            "internal",
                            "practical",
                            "development",
                            "feedback",
                            "domains",
                        ):
                            setattr(result, attr, getattr(draft, attr))
                        result.proposed = {}
                    result.approved = request.user
                result.stage = stage
                result.save()
                record(result, request.user, note)
                Audit.objects.create(
                    actor=request.user, action=f"Result {pk} · {stage}"
                )
                messages.success(request, stage)
                return redirect(request.path)
            except ValueError as exc:
                form.add_error(None, str(exc))
    from .locale import translate_form

    translate_form(form)
    events = result.reviewlog_set.select_related("actor").order_by("-id")
    return render(request, "workflow.html", locals())


def annual(enrollment):
    room = enrollment.room
    subjects = set(room.subject_set.values_list("pk", flat=True))
    configured = list(
        Exam.objects.filter(subject__room=room).values_list(
            "subject_id", "termexam__term__slot"
        )
    )
    terms = {1, 2, 3, 4}
    complete = bool(subjects) and all(
        {name for subject, name in configured if subject == pk} == terms
        for pk in subjects
    )
    expected = max(len(configured), 4 * len(subjects))
    results = list(
        enrollment.result_set.filter(approved__isnull=False)
        .select_related("exam__subject")
        .order_by("exam__date")
    )
    groups = defaultdict(list)
    for r in results:
        groups[r.exam.subject.name].append(r)
    analysis = []
    for name, items in groups.items():
        scores = [i.percent for i in items if not i.development]
        analysis.append(
            (name, items, round(sum(scores) / len(scores), 1) if scores else None)
        )
    ready = (
        complete
        and len(set(configured)) == len(configured)
        and all(r.stage == "Published" for r in results)
        and expected == len(results)
        and not any(r.development for r in results)
    )
    earned = sum(r.marks for r in results)
    full = sum(r.exam.full for r in results)
    eligible = (
        ready
        and earned * 100 >= room.promotion_percent * full
        and (not room.require_pass or all(r.marks >= r.exam.passing for r in results))
    )
    return dict(
        analysis=analysis,
        expected=expected,
        reported=len(results),
        average=round(100 * earned / full, 2) if ready else None,
        decision=("Eligible" if eligible else "Review")
        if ready
        else "Incomplete or developmental",
        practice=Preparation.objects.filter(enrollment__student=enrollment.student)
        .select_related("enrollment__room")
        .order_by("-date"),
    )


@login_required
@never_cache
def history_csv(request, pk):
    from .access import family_or_office

    student = family_or_office(request.user, pk)
    rows = (
        Result.objects.filter(enrollment__student=student, approved__isnull=False)
        .select_related("exam__subject__room", "exam__termexam")
        .order_by("exam__date")
    )
    return export(
        "history",
        [
            "Class",
            "Exam",
            "Date",
            "Total",
            "Full",
            "Grade",
            "Feedback",
            "Term ID",
            "Domains",
        ],
        (
            (
                r.exam.subject.room,
                r.exam,
                r.exam.date,
                "" if r.development else r.marks,
                r.exam.full,
                r.grade,
                r.feedback,
                r.exam.termexam.term_id if hasattr(r.exam, "termexam") else "",
                str(r.domains or ""),
            )
            for r in rows
        ),
    )


def check_progression(enrollment, destination, actor):
    """Preserve ordinary transfers. A grade jump or failed annual review needs sign-off."""
    from .models import ProgressionPermit

    grades = ["Nursery", "LKG", "UKG", *map(str, range(1, 11))]
    before = enrollment.room.name.split()[0]
    after = destination.name.split()[0]
    jump = (
        before in grades
        and after in grades
        and grades.index(after) - grades.index(before) not in (0, 1)
    )
    if jump or (before != after and annual(enrollment)["decision"] == "Review"):
        permit = (
            ProgressionPermit.objects.filter(
                enrollment=enrollment, destination=destination
            )
            .exclude(actor=actor)
            .first()
        )
        if not permit:
            raise ValueError("A principal must authorize this progression exception.")
        Audit.objects.create(
            actor=actor, action=f"Applied progression permit {permit.pk}"
        )
