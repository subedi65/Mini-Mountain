from django.core.exceptions import ValidationError
from django.db import models as m
from .models import Named, Room, User, Subject, Enrollment, Result, Exam, link
from .ledger import Frozen


class ReviewLog(Frozen):
    result = link(Result)
    actor = link(User)
    stage = m.CharField(max_length=20)
    data = m.JSONField()
    note = m.CharField(max_length=150)
    created = m.DateTimeField(auto_now_add=True)


class Rubric(Named):
    description = m.CharField(max_length=160)

    def clean(self):
        if len(self.name) > 20:
            raise ValidationError("Maximum 20 characters.")


class Preparation(m.Model):
    enrollment = link(Enrollment)
    date = m.DateField()
    track = m.CharField(
        max_length=3, choices=[("BLE", "BLE practice"), ("SEE", "SEE practice")]
    )
    subject = m.CharField(max_length=60)
    notes = m.TextField(max_length=500)

    def clean(self):
        if self.enrollment_id and self.enrollment.room.name.split()[0] != dict(
            BLE="8", SEE="10"
        ).get(self.track):
            raise ValidationError(
                "BLE practice is for Class 8 and SEE practice for Class 10."
            )


class ClassSlot(m.Model):
    subject = link(Subject)
    date = m.DateField()
    start = m.TimeField()
    end = m.TimeField()
    venue = m.CharField(max_length=60)

    def clean(self):
        conflict(self)


def conflict(item):
    from .terms import working

    if item.date and not working(item.date):
        raise ValidationError("School is closed on this date.")
    if item.end and not item.start:
        raise ValidationError("Provide a start time.")
    if not item.start or not item.subject_id or not item.date:
        return
    if not item.end or item.end <= item.start:
        raise ValidationError("Provide an end time after the start.")
    criteria = m.Q(subject__room=item.subject.room) | m.Q(
        subject__teacher=item.subject.teacher
    )
    if item.venue:
        criteria |= m.Q(venue__iexact=item.venue)
    for model in (Exam, ClassSlot):
        qs = model.objects.filter(
            criteria, date=item.date, start__lt=item.end, end__gt=item.start
        )
        if isinstance(item, model):
            qs = qs.exclude(pk=item.pk)
        if qs.exists():
            raise ValidationError(
                "Overlapping exam or lesson for the room, teacher or venue."
            )
