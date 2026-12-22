from django.db.models import Count, Q
from .models import (
    Result,
    Attendance,
    Request,
    Application,
    Enrollment,
    Entry,
    Lesson,
    Message,
)
from .access import family


def overview(user, roles, assigned, today):
    if "admin" in roles:
        return [
            (
                "Admissions",
                Application.objects.filter(status="New", category="Admission").count(),
                "/admissions/",
            ),
            (
                "Active classes",
                Enrollment.objects.filter(current=True, student__status="Active")
                .values("room")
                .distinct()
                .count(),
                "/registry/",
            ),
            (
                "Transport",
                Enrollment.objects.filter(
                    current=True, student__status="Active", student__bus__isnull=False
                ).count(),
                "/transport/",
            ),
        ]
    if "principal" in roles:
        return [
            (
                "Awaiting review",
                Result.objects.filter(
                    stage__in=["Submitted", "Verified", "Approved"]
                ).count(),
                "/exams/",
            ),
            (
                "Published",
                Result.objects.filter(approved__isnull=False).count(),
                "/exams/",
            ),
            (
                "Today’s attendance",
                Attendance.objects.filter(date=today).count(),
                "/roll/",
            ),
        ]
    if "teacher" in roles:
        return [
            ("My classes", assigned.values("room").distinct().count(), "/roll/"),
            ("My subjects", assigned.count(), "/exams/"),
            (
                "Submitted",
                Result.objects.filter(
                    exam__subject__in=assigned, stage="Submitted"
                ).count(),
                "/exams/",
            ),
        ]
    if roles & {"founder", "accountant"}:
        return [
            (
                "Pending decisions",
                Request.objects.filter(checker=None).count(),
                "/books/",
            ),
            (
                "Payments today",
                Entry.objects.filter(kind="Payment", created__date=today).count(),
                "/finance/",
            ),
        ]
    return []


def family_overview(user):
    from django.db.models import OuterRef, Subquery, Prefetch
    from .models import HELD

    # Use one row per linked pupil. The number of round trips stays constant.
    days = Attendance.objects.filter(enrollment=OuterRef("pk")).order_by("-date")
    notes = Message.objects.filter(enrollment=OuterRef("pk")).order_by("-pk")
    tasks = Lesson.objects.filter(subject__room=OuterRef("room_id")).order_by(
        "-date", "-pk"
    )
    cards = []
    rows = (
        Enrollment.objects.filter(current=True, student__in=family(user))
        .select_related("student", "room")
        .annotate(
            latest_day=Subquery(days.values("pk")[:1]),
            latest_note=Subquery(notes.values("body")[:1]),
            activity=Subquery(tasks.values("name")[:1]),
            activity_type=Subquery(tasks.values("kind")[:1]),
            published=Count("result", filter=Q(result__approved__isnull=False)),
        )
        .prefetch_related(
            Prefetch(
                "student__entry_set",
                queryset=Entry.objects.exclude(kind__in=HELD).only(
                    "student_id", "amount", "kind"
                ),
            )
        )
        .order_by("student_id")
    )
    attendance = Attendance.objects.in_bulk(
        [e.latest_day for e in rows if e.latest_day]
    )
    for row in rows:
        cards.append(
            dict(
                child=row.student,
                room=row.room,
                attendance=attendance.get(row.latest_day),
                count=row.published,
                message=row.latest_note,
                homework=row.activity,
                kind=row.activity_type,
            )
        )
    return cards
