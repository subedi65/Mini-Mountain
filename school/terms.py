from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Exam, Term, TermExam, Room, Weekday, CalendarException

NAMES = ["First Terminal", "Second Terminal", "Third Terminal", "Final Terminal"]


@receiver(post_save, sender=Room)
def create_terms(instance, raw=False, created=False, **kwargs):
    if created and not raw:
        Term.objects.bulk_create([Term(room=instance, slot=n) for n in range(1, 5)])


@receiver(post_save, sender=Exam)
def attach_term(instance, raw=False, created=False, **kwargs):
    if created and not raw and instance.name in NAMES:
        term = Term.objects.get(
            room=instance.subject.room, slot=NAMES.index(instance.name) + 1
        )
        TermExam.objects.create(exam=instance, subject=instance.subject, term=term)


def working(day):
    exception = CalendarException.objects.filter(day=day).first()
    if exception:
        return exception.working
    return not Weekday.objects.filter(weekday=day.weekday(), working=False).exists()
