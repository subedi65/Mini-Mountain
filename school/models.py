from django.db import models as m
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

    def balance(self):
        return sum(self.entry_set.values_list("amount", flat=True))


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


class Fee(Named):
    room = link(Room)
    amount = m.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = [("room", "name")]

    def __str__(self):
        return f"{self.name} · NPR {self.amount}"


class Entry(m.Model):
    student = link(Student, null=True, blank=True)
    actor = link(User)
    kind = m.CharField(max_length=20)
    reference = m.CharField(max_length=100, unique=True)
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
