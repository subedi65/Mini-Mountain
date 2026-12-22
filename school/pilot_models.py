"""Additional records for the school office. Existing journals remain untouched."""

from calendar import day_name
from django.core.exceptions import ValidationError
from django.db import models as m
from django.core.validators import MinValueValidator
from .models import (
    link,
    Student,
    Enrollment,
    Room,
    Exam,
    User,
    Fee,
    Entry,
    Application,
    Stock,
    Bus,
    Account,
    Subject,
)
from .ledger import Frozen


def options(*names):
    return [(n, n) for n in names]


class Event(Frozen):
    actor = link(User)
    created = m.DateTimeField(auto_now_add=True)
    note = m.CharField(max_length=150)

    class Meta:
        abstract = True


class AdmissionEvent(Event):
    applicant = link(Application, related_name="reviews")
    stage = m.CharField(
        max_length=15, choices=options("Reviewing", "Approved", "Rejected", "Converted")
    )
    documents = m.JSONField(default=list)
    identity = m.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["identity"],
                condition=m.Q(stage="Approved"),
                name="single_applicant_approval",
            )
        ]


class Admission(Frozen):
    applicant = m.OneToOneField(Application, on_delete=m.PROTECT)
    student = m.OneToOneField(Student, on_delete=m.PROTECT)
    invoice = m.OneToOneField(Entry, on_delete=m.PROTECT)


class Term(Frozen):
    room = link(Room)
    slot = m.PositiveSmallIntegerField(
        choices=list(enumerate(["First", "Second", "Third", "Final"], 1))
    )

    class Meta:
        unique_together = [("room", "slot")]

    def __str__(self):
        return f"{self.room} · {self.get_slot_display()}"


class TermExam(Frozen):
    exam = m.OneToOneField(Exam, on_delete=m.PROTECT)
    term = link(Term)
    subject = link(Subject)

    class Meta:
        unique_together = [("term", "subject")]

    def clean(self):
        if (
            self.exam_id
            and self.term_id
            and (
                self.exam.subject_id != self.subject_id
                or self.subject.room_id != self.term.room_id
            )
        ):
            raise ValidationError("Exam, subject and term must share a class.")


class ProgressionPermit(Event):
    enrollment = link(Enrollment)
    destination = link(Room)

    class Meta:
        unique_together = [("enrollment", "destination")]


class Weekday(m.Model):
    weekday = m.PositiveSmallIntegerField(
        unique=True, choices=list(enumerate(day_name))
    )
    working = m.BooleanField(default=True)

    def __str__(self):
        return f"{self.get_weekday_display()} · {self.working}"


class CalendarException(m.Model):
    day = m.DateField(unique=True)
    working = m.BooleanField(default=False)
    reason = m.CharField(max_length=120)

    def __str__(self):
        return f"{self.day} · {self.reason}"


class Domain(m.Model):
    name = m.CharField(max_length=60, unique=True)
    active = m.BooleanField(default=True)

    def __str__(self):
        return self.name


class Schedule(Frozen):
    fee = link(Fee)
    effective = m.DateField(help_text="First day of a billing month, in AD.")
    starts = m.DateField(
        null=True, blank=True, help_text="Leave empty for manual billing only."
    )
    ends = m.DateField(null=True, blank=True)
    interval = m.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    optional = m.BooleanField(
        default=False,
        help_text="Require individual opt-in. Activities always require opt-in.",
    )
    reason = m.CharField(max_length=120)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("fee", "effective")]
        constraints = [
            m.CheckConstraint(
                condition=m.Q(interval__gt=0)
                & (m.Q(ends=None) | m.Q(starts__isnull=False, ends__gte=m.F("starts"))),
                name="valid_schedule",
            )
        ]

    def clean(self):
        from .locale import month_parts, period_start

        if self.fee_id and self.effective:
            try:
                if month_parts(self.effective, self.fee.bs)[2] != 1:
                    raise ValidationError("Choose the first day of a billing month.")
            except ValueError as exc:
                raise ValidationError(str(exc))
            prior = Schedule.objects.filter(fee=self.fee).exclude(pk=self.pk)
            if prior.filter(effective__gte=self.effective).exists() or any(
                period_start(month) >= self.effective
                for month in self.fee.invoicebasis_set.values_list(
                    "period", flat=True
                ).distinct()
            ):
                raise ValidationError(
                    "Start after previous revisions and posted billing months."
                )


class ServicePeriod(Frozen):
    student = link(Student)
    fee = link(Fee)
    starts = m.DateField()
    ends = m.DateField()
    reason = m.CharField(max_length=120)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=m.Q(ends__gte=m.F("starts")), name="service_dates"
            )
        ]

    def clean(self):
        if self.student_id and self.fee_id:
            if not self.student.enrollment_set.filter(
                room_id=self.fee.room_id
            ).exists():
                raise ValidationError("Choose a fee for this pupil’s class.")
            if (
                self.starts
                and self.ends
                and ServicePeriod.objects.filter(
                    student=self.student,
                    fee=self.fee,
                    starts__lte=self.ends,
                    ends__gte=self.starts,
                )
                .exclude(pk=self.pk)
                .exists()
            ):
                raise ValidationError("Overlapping service periods.")


class StatementGroup(m.Model):
    account = m.OneToOneField(Account, on_delete=m.PROTECT)
    heading = m.CharField(max_length=60)

    def __str__(self):
        return f"{self.account} · {self.heading}"


class Crew(m.Model):
    bus = link(Bus)
    role = m.CharField(max_length=15, choices=options("Driver", "Assistant"))
    name = m.CharField(max_length=80)
    license_due = m.DateField(null=True, blank=True)
    notes = m.CharField(max_length=150, blank=True)

    class Meta:
        unique_together = [("bus", "role")]

    def __str__(self):
        return f"{self.bus} · {self.role} · {self.name}"


class VehicleDeadline(m.Model):
    bus = link(Bus)
    kind = m.CharField(
        max_length=20,
        choices=options(
            "Insurance", "Registration", "Inspection", "Maintenance", "Permit"
        ),
    )
    due = m.DateField()
    completed = m.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.bus} · {self.kind} · {self.due}"


class StockEvent(Event):
    item = link(Stock)
    holder = link(User, null=True, related_name="custody")
    kind = m.CharField(max_length=12, choices=options("Assign", "Release", "Count"))
    quantity = m.PositiveIntegerField()
    before = m.PositiveIntegerField()
    after = m.PositiveIntegerField()


class Stationery(m.Model):
    header = m.CharField(max_length=120)
    footer = m.CharField(max_length=150)

    def clean(self):
        if Stationery.objects.exclude(pk=self.pk).exists():
            raise ValidationError("Edit the existing stationery.")

    def __str__(self):
        return self.header


class Portrait(m.Model):
    student = m.OneToOneField(Student, on_delete=m.PROTECT)
    design = m.CharField(max_length=10, choices=options("Teal", "Indigo", "Ochre"))

    def __str__(self):
        return f"{self.student} · {self.design}"
