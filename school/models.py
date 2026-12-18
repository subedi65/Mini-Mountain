from django.db import models as m
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.contrib.auth.models import User


def link(model, **kwargs):
    return m.ForeignKey(model, on_delete=m.PROTECT, **kwargs)


class Named(m.Model):
    name = m.CharField(max_length=100)

    def __str__(self):
        return self.name

    class Meta:
        abstract = True


class Bus(Named):
    route = m.CharField(max_length=150)


class Room(Named):
    session = m.CharField(max_length=12)

    def __str__(self):
        return f"{self.name} · {self.session}"


class Student(Named):
    guardian = link(User, related_name="children")
    account = m.OneToOneField(User, on_delete=m.PROTECT, null=True, blank=True)
    bus = link(Bus, null=True, blank=True)
    status = m.CharField(
        max_length=12,
        default="Active",
        choices=[(s, s) for s in ["Active", "Transferred", "Graduated"]],
    )

    def __str__(self):
        return f"MM-{self.pk} {self.name}"

    scholarship = m.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(100)]
    )
    sibling = m.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(100)]
    )

    def held(self):
        return -sum(
            self.entry_set.filter(kind__in=HELD).values_list("amount", flat=True)
        )

    def balance(self):
        return sum(
            self.entry_set.exclude(kind__in=HELD).values_list("amount", flat=True)
        )


class Enrollment(m.Model):
    student = link(Student)
    room = link(Room)
    roll = m.PositiveSmallIntegerField()
    current = m.BooleanField(default=True)

    class Meta:
        unique_together = [("room", "roll"), ("student", "room")]
        constraints = [
            m.UniqueConstraint(
                fields=["student"], condition=m.Q(current=True), name="one_room"
            )
        ]


HELD = ("Deposit received", "Deposit return")


class Fee(Named):
    starts = m.DateField(
        null=True,
        blank=True,
        help_text="First recurring month, inclusive. Leave blank for manual charges.",
    )
    ends = m.DateField(null=True, blank=True)
    interval = m.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    aid = m.BooleanField(
        default=False, help_text="Apply scholarship and eligible sibling percentages"
    )

    def clean(self):
        if self.ends and (not self.starts or self.ends < self.starts):
            raise ValidationError("Check billing dates.")
        if self.amount is not None and self.amount <= 0:
            raise ValidationError("Enter a positive rate.")

    room = link(Room)
    amount = m.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = [("room", "name")]

    def __str__(self):
        return f"{self.name} · NPR {self.amount}"


class Close(m.Model):
    day = m.DateField(unique=True)
    actor = link(User)
    counted = m.DecimalField(max_digits=14, decimal_places=2)
    expected = m.DecimalField(max_digits=14, decimal_places=2)
    note = m.CharField(max_length=150)

    @property
    def variance(self):
        return self.counted - self.expected


class Entry(m.Model):
    source = link("self", null=True, blank=True, related_name="adjustments")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Post a reversal instead.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Post a reversal instead.")

    def __str__(self):
        return f"{self.reference} · {self.kind} · {self.amount}"

    student = link(Student, null=True, blank=True)
    actor = link(User)
    kind = m.CharField(max_length=20)
    reference = m.CharField(max_length=150, unique=True)
    note = m.CharField(max_length=150)
    amount = m.DecimalField(max_digits=12, decimal_places=2)
    created = m.DateTimeField(auto_now_add=True)


class Subject(Named):
    room = link(Room)
    teacher = link(User)

    def __str__(self):
        return f"{self.room} / {self.name}"


class Exam(Named):
    subject = link(Subject)
    date = m.DateField()
    full = m.PositiveSmallIntegerField(default=100)
    passing = m.PositiveSmallIntegerField(default=40)

    def __str__(self):
        return f"{self.name} · {self.subject}"


class Result(m.Model):
    enrollment = link(Enrollment)
    exam = link(Exam)
    marks = m.PositiveSmallIntegerField()
    feedback = m.CharField(max_length=150, blank=True)
    approved = link(User, null=True, blank=True)

    class Meta:
        unique_together = [("enrollment", "exam")]


class Attendance(m.Model):
    enrollment = link(Enrollment)
    date = m.DateField()
    present = m.BooleanField(default=True)

    class Meta:
        unique_together = [("enrollment", "date")]


class Page(Named):
    body = m.TextField()


class Application(Named):
    level = m.CharField(max_length=30)
    guardian = m.CharField(max_length=80)


class Audit(m.Model):
    actor = link(User)
    action = m.CharField(max_length=150)
    created = m.DateTimeField(auto_now_add=True)


class Lesson(Named):
    subject = link(Subject)
    kind = m.CharField(
        max_length=12, choices=[(v, v) for v in ["Routine", "Homework", "Material"]]
    )
    date = m.DateField()
    body = m.TextField(max_length=2000)


class Message(m.Model):
    enrollment = link(Enrollment)
    sender = link(User)
    body = m.TextField(max_length=1000)
    created = m.DateTimeField(auto_now_add=True)


class Stock(Named):
    category = m.CharField(
        max_length=10, choices=[("Book", "Book"), ("Equipment", "Equipment")]
    )
    asset_code = m.CharField(max_length=30, unique=True)
    borrower = link(Student, null=True, blank=True)
    due = m.DateField(null=True, blank=True)


class StaffDay(m.Model):
    staff = link(User)
    date = m.DateField()
    status = m.CharField(
        max_length=10, choices=[(v, v) for v in ["Present", "Absent", "Leave"]]
    )

    class Meta:
        unique_together = [("staff", "date")]


class Leave(m.Model):
    applicant = link(User)
    date = m.DateField()
    reason = m.CharField(max_length=150)
    approved = m.BooleanField(default=False)
