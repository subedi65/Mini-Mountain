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
    registration = m.CharField(max_length=40, blank=True)
    capacity = m.PositiveSmallIntegerField(
        default=40, validators=[MinValueValidator(1)]
    )
    driver = m.CharField(max_length=80, blank=True)
    assistant = m.CharField(max_length=80, blank=True)
    driver_notes = m.CharField(max_length=120, blank=True)
    assistant_notes = m.CharField(max_length=120, blank=True)

    def clean(self):
        if self.pk and self.capacity:
            if (
                self.student_set.filter(status="Active")
                .values("run")
                .annotate(n=m.Count("id"))
                .filter(n__gt=self.capacity)
                .exists()
            ):
                raise ValidationError("Current riders exceed the proposed capacity.")

    route = m.CharField(max_length=150)


class Room(Named):
    promotion_percent = m.PositiveSmallIntegerField(
        default=40, validators=[MaxValueValidator(100)]
    )
    require_pass = m.BooleanField(default=True)
    session = m.CharField(max_length=12)

    def __str__(self):
        return f"{self.name} · {self.session}"


class Student(Named):
    stop = link("Stop", null=True, blank=True)
    run = m.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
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
        if "entry_set" in getattr(self, "_prefetched_objects_cache", {}):
            return sum(r.amount for r in self.entry_set.all() if r.kind not in HELD)
        return sum(
            self.entry_set.exclude(kind__in=HELD).values_list("amount", flat=True)
        )


class Enrollment(m.Model):
    def __str__(self):
        return f"{self.room} · {self.student}"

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
    bs = m.BooleanField(default=False, verbose_name="Bill by BS calendar")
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
        constraints = [
            m.CheckConstraint(
                condition=m.Q(interval__gte=1, amount__gt=0), name="valid_fee"
            )
        ]

    def __str__(self):
        return f"{self.room} · {self.name} · NPR {self.amount}"


class Close(m.Model):
    day = m.DateField(unique=True)
    actor = link(User)
    counted = m.DecimalField(max_digits=14, decimal_places=2)
    expected = m.DecimalField(max_digits=14, decimal_places=2)
    note = m.CharField(max_length=150)

    @property
    def variance(self):
        return self.counted - self.expected


class Journal(m.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Post a reversal instead.")

    def delete(self):
        raise ValidationError("Post a reversal instead.")


class Entry(m.Model):
    targets = m.JSONField(default=list, blank=True)
    expense = link("Account", null=True)
    policy = link("Rate", null=True)
    objects = Journal.as_manager()

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["source"], condition=m.Q(kind="Reversal"), name="one_reversal"
            ),
            m.CheckConstraint(
                condition=m.Q(amount__lt=0)
                | ~m.Q(kind__in=["Payment", "Deposit received"]),
                name="collection_sign",
            ),
            m.CheckConstraint(
                condition=m.Q(amount__gt=0)
                | ~m.Q(kind__in=["Expense", "Salary", "Refund", "Deposit return"]),
                name="outflow_sign",
            ),
        ]

    source = link("self", null=True, blank=True, related_name="adjustments")

    from django.db import transaction

    @transaction.atomic
    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Post a reversal instead.")
        from .ledger import guard
        from .chart import pair

        guard()
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)
        pair(self)
        from .billing_history import allocate

        allocate(self)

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
    created = m.DateTimeField(auto_now_add=True, db_index=True)


class Subject(Named):
    room = link(Room)
    teacher = link(User)

    def __str__(self):
        return f"{self.room} / {self.name}"


def bands():
    return {
        "90": "A+",
        "80": "A",
        "70": "B+",
        "60": "B",
        "50": "C+",
        "40": "C",
        "0": "D",
    }


class Exam(Named):
    end = m.TimeField(null=True, blank=True)
    start = m.TimeField(null=True, blank=True)
    venue = m.CharField(max_length=60, blank=True)
    internal_max = m.PositiveSmallIntegerField(default=0)
    practical_max = m.PositiveSmallIntegerField(default=0)
    scale = m.JSONField(
        default=bands, help_text="Minimum percentage to grade, including zero."
    )

    @property
    def written_max(self):
        return self.full - self.internal_max - self.practical_max

    def clean(self):
        from .academic_models import conflict

        conflict(self)
        from .terms import NAMES

        if (
            self.subject_id
            and self.name in NAMES
            and TermExam.objects.filter(
                subject_id=self.subject_id, term__slot=NAMES.index(self.name) + 1
            )
            .exclude(exam_id=self.pk)
            .exists()
        ):
            raise ValidationError("This subject already has an exam for that term.")
        if None not in (self.full, self.passing, self.internal_max, self.practical_max):
            if not self.full or self.written_max < 0 or self.passing > self.full:
                raise ValidationError("Check total, pass and component marks.")
        if (
            not isinstance(self.scale, dict)
            or "0" not in self.scale
            or any(
                not k.isascii()
                or not k.isdigit()
                or len(k) > 3
                or int(k) > 100
                or str(int(k)) != k
                or not isinstance(v, str)
                or not v.strip()
                or len(v) > 20
                for k, v in self.scale.items()
            )
        ):
            raise ValidationError(
                "Grades need integer percentage thresholds 0–100 and short labels."
            )

    subject = link(Subject)
    date = m.DateField()
    full = m.PositiveSmallIntegerField(default=100)
    passing = m.PositiveSmallIntegerField(default=40)

    def __str__(self):
        return f"{self.name} · {self.subject}"


DEVELOPMENT = [(x, x) for x in ["Emerging", "Developing", "Independent"]]


class Result(m.Model):
    domains = m.JSONField(null=True, blank=True)
    stage = m.CharField(max_length=20, default="Submitted", db_index=True)
    proposed = m.JSONField(default=dict, blank=True)
    internal = m.PositiveSmallIntegerField(default=0)
    practical = m.PositiveSmallIntegerField(default=0)
    development = m.CharField(max_length=20, blank=True)

    @property
    def percent(self):
        return round(100 * self.marks / self.exam.full, 1) if self.exam.full else 0

    @property
    def grade(self):
        if self.development:
            return self.development
        return self.exam.scale[
            str(
                max(
                    int(k)
                    for k in self.exam.scale
                    if self.marks * 100 >= int(k) * self.exam.full
                )
            )
        ]

    @property
    def written(self):
        return self.marks - self.internal - self.practical

    def clean(self):
        if self.exam.subject.room_id != self.enrollment.room_id:
            raise ValidationError("Class mismatch.")
        if (
            not 0 <= self.written <= self.exam.written_max
            or not 0 <= self.internal <= self.exam.internal_max
            or not 0 <= self.practical <= self.exam.practical_max
        ):
            raise ValidationError("Marks exceed component limits.")
        if self.development and (not self.feedback or self.marks):
            raise ValidationError(
                "Use feedback without scores for developmental assessment."
            )

    enrollment = link(Enrollment)
    exam = link(Exam)
    marks = m.PositiveSmallIntegerField()
    feedback = m.CharField(max_length=150, blank=True)
    approved = link(User, null=True, blank=True)

    class Meta:
        indexes = [m.Index(fields=["exam", "stage"])]
        unique_together = [("enrollment", "exam")]


class Attendance(m.Model):
    def __str__(self):
        return f"{self.date} · {self.status}"

    detail = m.CharField(max_length=12, blank=True)
    explanation = m.CharField(max_length=200, blank=True)

    @property
    def status(self):
        return self.detail or ("Present" if self.present else "Absent")

    enrollment = link(Enrollment)
    date = m.DateField()
    present = m.BooleanField(default=True)

    class Meta:
        indexes = [m.Index(fields=["date", "enrollment"])]
        unique_together = [("enrollment", "date")]


class Page(Named):
    published = m.BooleanField(default=False, db_index=True)
    kind = m.CharField(
        max_length=16,
        choices=[(v, v) for v in ["Page", "Notice", "Event", "Holiday", "Gallery"]],
        default="Page",
    )
    event_date = m.DateField(null=True, blank=True)
    album = m.CharField(max_length=60, blank=True)
    alt = m.CharField(max_length=150, blank=True)
    photo = m.BinaryField(blank=True, null=True)

    def clean(self):
        if self.kind in ["Event", "Holiday"] and not self.event_date:
            raise ValidationError("Choose an event date.")
        if self.photo and not self.alt:
            raise ValidationError("Describe the image for accessibility.")

    name_ne = m.CharField(max_length=100, blank=True)
    body_ne = m.TextField(blank=True)
    body = m.TextField()


class Application(Named):
    category = m.CharField(max_length=20, default="Admission")
    email = m.EmailField(blank=True)
    inquiry = m.TextField(blank=True, max_length=1000)
    status = m.CharField(
        max_length=16,
        choices=[(v, v) for v in ["New", "Reviewing", "Responded", "Closed"]],
        default="New",
    )
    response = m.TextField(blank=True, max_length=1500)

    def clean(self):
        if self.email and not self.email.lower().endswith("@example.invalid"):
            raise ValidationError(
                {"email": "Use demo addresses ending in @example.invalid."}
            )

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
    title = link("Book", blank=True, null=True)
    department = m.CharField(max_length=60, blank=True, verbose_name="Asset category")
    available = m.PositiveIntegerField(default=0)
    condition = m.CharField(max_length=60, default="Good")
    service_due = m.DateField(blank=True, null=True)

    def __str__(self):
        return f"{self.asset_code} · {self.name}"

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
        max_length=10, choices=[(v, v) for v in ["Present", "Absent", "Late", "Leave"]]
    )

    class Meta:
        unique_together = [("staff", "date")]


class Leave(m.Model):
    child = link(Student, null=True, blank=True)
    applicant = link(User)
    date = m.DateField()
    reason = m.CharField(max_length=150)
    approved = m.BooleanField(default=False)


class StaffProfile(m.Model):
    contract = m.CharField(max_length=80, blank=True)
    ended = m.DateField(blank=True, null=True)
    salary = m.DecimalField(
        max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    def __str__(self):
        return self.display_name

    def clean(self):
        if self.joined and self.ended and self.ended < self.joined:
            raise ValidationError("Check contract dates.")

    user = m.OneToOneField(User, on_delete=m.PROTECT)
    display_name = m.CharField(max_length=100)
    position = m.CharField(max_length=100)
    joined = m.DateField(blank=True, null=True)


from .ledger import (
    Account,
    Rate,
    Voucher,
    Request,
    PeriodEvent,
    Mutex,
    Allocation,
    BillingState,
    InvoiceBasis,
)
from .academic_models import ReviewLog, Rubric, Preparation, ClassSlot


class Payslip(m.Model):
    staff = link(StaffProfile)
    month = m.DateField()
    basic = m.DecimalField(max_digits=10, decimal_places=2)
    allowance = m.DecimalField(max_digits=10, decimal_places=2)
    deduction = m.DecimalField(max_digits=10, decimal_places=2)
    entry = m.OneToOneField(Entry, on_delete=m.PROTECT)

    class Meta:
        unique_together = [("staff", "month")]


class RollChange(m.Model):
    attendance = link(Attendance)
    actor = link(User)
    before = m.CharField(max_length=12)
    after = m.CharField(max_length=12)
    reason = m.CharField(max_length=150)
    created = m.DateTimeField(auto_now_add=True)


class AccessState(m.Model):
    user = m.OneToOneField(User, on_delete=m.CASCADE)
    temporary = m.BooleanField(default=False)
    otp = m.CharField(blank=True, max_length=64)
    counter = m.BigIntegerField(default=-1)
    epoch = m.PositiveIntegerField(default=0)


class AuthEvent(m.Model):
    username = m.CharField(max_length=150)
    event = m.CharField(max_length=60)
    created = m.DateTimeField(auto_now_add=True, db_index=True)


from .resources import Stop, TransportLog, Book, Loan, Movement


class Branding(Named):
    headline = m.CharField(max_length=100, default="Small steps. Higher peaks.")
    introduction = m.TextField(max_length=500, blank=True)
    headline_ne = m.CharField(max_length=100, blank=True)
    introduction_ne = m.TextField(max_length=500, blank=True)
    locality = m.CharField(max_length=100, default="Jhapa, Nepal")
    description = m.CharField(max_length=160)

    def clean(self):
        if Branding.objects.exclude(pk=self.pk).exists():
            raise ValidationError("Edit the current profile.")


class GuardianLink(m.Model):
    student = link(Student)
    parent = link(User, limit_choices_to={"groups__name": "parent"})
    relationship = m.CharField(max_length=60)

    class Meta:
        unique_together = [("student", "parent")]


class AttemptWindow(m.Model):
    """Bounded shared sign-in and anonymous form counters, no raw addresses."""

    key = m.CharField(primary_key=True, max_length=64)
    expires = m.DateTimeField(db_index=True)
    hits = m.PositiveIntegerField(default=0)


from .pilot_models import (
    AdmissionEvent,
    Admission,
    Term,
    TermExam,
    ProgressionPermit,
    Weekday,
    CalendarException,
    Domain,
    Schedule,
    ServicePeriod,
    StatementGroup,
    Crew,
    VehicleDeadline,
    StockEvent,
    Stationery,
    Portrait,
)
