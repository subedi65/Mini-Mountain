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
                Application.objects.filter(status="New").count(),
                "/manage/school/application/",
            ),
            (
                "Active classes",
                Enrollment.objects.filter(current=True)
                .values("room")
                .distinct()
                .count(),
                "/registry/",
            ),
            (
                "Transport",
                Enrollment.objects.filter(
                    current=True, student__bus__isnull=False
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
    children = family(user)
    cards = []
    for enrollment in Enrollment.objects.filter(
        current=True, student__in=children
    ).select_related("student", "room"):
        student = enrollment.student
        days = (
            Attendance.objects.filter(enrollment=enrollment).order_by("-date").first()
        )
        cards.append(
            dict(
                child=student,
                room=enrollment.room,
                attendance=days,
                count=Result.objects.filter(
                    enrollment=enrollment, approved__isnull=False
                ).count(),
                message=Message.objects.filter(enrollment=enrollment)
                .order_by("-id")
                .first(),
                homework=Lesson.objects.filter(subject__room=enrollment.room)
                .order_by("-date")
                .first(),
            )
        )
    return cards
