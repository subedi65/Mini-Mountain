from .academics import fields, build
from datetime import date
import csv
from decimal import Decimal
import nepali_datetime
from django import forms
from .security import throttle
from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from .models import *


from .security import SignIn


class Login(LoginView):
    authentication_form = SignIn
    template_name = "login.html"

    def get_form(self, form_class=None):
        return translate_form(super().get_form(form_class))

    def post(self, request, *args, **kwargs):
        if limited(request, "auth"):
            return HttpResponse("Try again in a minute", status=429)
        return super().post(request, *args, **kwargs)


def limited(request, key):
    return throttle(request, key, 20)


class Apply(forms.ModelForm):
    class Meta:
        model = Application
        fields = ["name", "level", "guardian", "email", "inquiry"]


def home(request, pk=None):
    from .content import Contact

    pages = Page.objects.filter(published=True).defer("photo").order_by("pk")
    page = get_object_or_404(pages, pk=pk) if pk else None
    if request.session.get("np"):
        for record in list(pages) + ([page] if page else []):
            record.name = record.name_ne or record.name
            record.body = record.body_ne or record.body
    form = None
    events = sorted(
        [p for p in pages if p.kind in ["Event", "Holiday"]], key=lambda p: p.event_date
    )
    notices = [p for p in pages if p.kind == "Notice"][::-1]
    gallery = [p for p in pages if p.kind == "Gallery"]
    if page and page.pk in (3, 14):
        form = translate_form(
            (Apply if page.pk == 3 else Contact)(request.POST or None)
        )
        if page.pk == 14:
            form.instance.category = "Contact"
        if request.method == "POST":
            if limited(request, "apply"):
                return HttpResponse(status=429)
            if form.is_valid():
                form.save()
                messages.success(request, "Application received for demo review.")
                return redirect(request.path)
    if not page or page.pk == 8:
        active = Enrollment.objects.filter(current=True, student__status="Active")
        figures = active.aggregate(
            pupils=Count("student_id", distinct=True),
            classes=Count("room_id", distinct=True),
        )
        figures["teachers"] = User.objects.filter(
            groups__name="teacher", is_active=True
        ).count()
    if page and page.pk in (8, 9):
        from .content import render_facts

        render_facts(page, request.LANGUAGE_CODE)
    return render(request, "home.html", locals())


def choice(qs):
    return forms.ModelChoiceField(qs)


class Guardian(forms.CharField):
    def clean(self, value):
        key = super().clean(value)
        parents = User.objects.filter(groups__name="parent", is_active=True)
        if key.isdecimal() and len(key) < 19:
            person = parents.filter(pk=int(key)).first()
        else:
            person = parents.filter(username=key).first()
        if not person:
            raise forms.ValidationError(
                "Enter an active parent username or account ID."
            )
        return person


def money():
    return forms.DecimalField(
        min_value=Decimal("0.01"), decimal_places=2, max_digits=10
    )


def short():
    return forms.CharField(max_length=80)


from .locale import SchoolDate as day, translate_form


def kinds(values):
    return forms.ChoiceField(choices=[(v, v) for v in values.split()])


from .finance import post, invoice, balances, bill


@never_cache
@login_required
def desk(request, pk=None, receipt=None):
    user = request.user
    roles = set(user.groups.values_list("name", flat=True))
    admin = "admin" in roles
    principal = "principal" in roles
    cash = "accountant" in roles
    founder = "founder" in roles
    office = admin or principal or cash
    rooms = Room.objects.order_by("pk")
    from .access import family as linked_pupils

    assigned = (
        Subject.objects.filter(teacher=user)
        if "teacher" in roles
        else Subject.objects.none()
    )
    is_family = bool(roles & {"parent", "student"})
    pupils = linked_pupils(user) if is_family else Student.objects.none()
    teaching = Q(enrollment__current=True, enrollment__room__subject__in=assigned)
    students = Student.objects.all()
    if not office:
        students = students.filter(Q(pk__in=pupils) | teaching).distinct()
        rooms = rooms.filter(
            enrollment__current=True, enrollment__student__in=students
        ).distinct()
    notices = (
        Page.objects.filter(published=True, kind__in=["Notice", "Holiday", "Event"])
        .defer("photo")
        .order_by("-id")[:4]
    )
    today = timezone.localdate()
    bs = nepali_datetime.date.from_datetime_date(today)
    forms_by_name = {}
    action = request.POST.get("action")

    def add(label, **fields):
        form = forms.Form(
            request.POST if action == label else None,
            auto_id=label.replace(" ", "_") + "_id_%s",
        )
        form.fields.update(fields)
        forms_by_name[label] = translate_form(form)

    enroll = dict(
        room=choice(rooms), roll=forms.IntegerField(min_value=1, max_value=32767)
    )
    if pk:
        s = get_object_or_404(students, pk=pk)
        family = is_family and pupils.filter(pk=pk).exists()
        finance = office or family
        academic = admin or principal or family
        history = s.enrollment_set.select_related("room")
        e = get_object_or_404(history, current=True)
        can_teach = assigned.filter(room=e.room).exists() and s.status == "Active"
        exams = Exam.objects.filter(subject__in=assigned, subject__room=e.room)
        if receipt:
            if not finance:
                return HttpResponseForbidden()
            item = get_object_or_404(
                s.entry_set,
                pk=receipt,
                kind__in=["Payment", "Invoice", *HELD, "Refund"],
            )
            from .ledger import settle

            movements = (
                Allocation.objects.filter(
                    Q(credit=item) | Q(charge=item) | Q(event=item),
                    event__student=s,
                    charge__student=s,
                    credit__student=s,
                )
                .select_related("event", "credit", "charge")
                .order_by("pk")
            )
            account_row = next(
                row for row in settle(s.entry_set.order_by("pk")) if row.pk == item.pk
            )
            if request.GET.get("download"):
                response = render(request, "receipt_download.html", locals())
                response["Content-Disposition"] = (
                    f'attachment; filename="Mini-Mountain-{item.pk}.html"'
                )
                return response
            return render(request, "receipt.html", locals())
        if finance:
            from .ledger import settle

            entries = settle(s.entry_set.select_related("source").order_by("id"))[::-1]
        results = Result.objects.filter(enrollment__student=s).select_related(
            "exam__subject__room"
        )
        results = results.order_by("exam__date", "pk")
        days = Attendance.objects.filter(enrollment__student=s).order_by("-date")
        if not academic:
            history = history.filter(
                current=True, room__subject__in=assigned
            ).distinct()
            days = days.filter(enrollment__in=history)
        if not (principal or admin):
            results = results.filter(
                Q(approved__isnull=False)
                if family
                else Q(pk=None) | Q(exam__in=exams, enrollment=e)
            )
        previous = {}
        for result in results:
            if not result.development:
                subject = result.exam.subject.name
                if subject in previous:
                    result.change = round(result.percent - previous[subject], 1)
                previous[subject] = result.percent
        subjects = Subject.objects.filter(room=e.room)
        if not academic:
            subjects = subjects.filter(pk__in=assigned)
        class_slots = (
            ClassSlot.objects.filter(subject__in=subjects)
            .select_related("subject")
            .order_by("date", "start")
        )
        lessons = (
            Lesson.objects.filter(subject__in=subjects)
            .select_related("subject__room")
            .order_by("-date")
        )
        schedule = (
            Exam.objects.filter(subject__in=subjects)
            .select_related("subject__room")
            .order_by("date")
        )
        if family or can_teach:
            thread = (
                Message.objects.filter(enrollment=e)
                .select_related("sender")
                .order_by("-created")
            )
            add("Message", body=forms.CharField(widget=forms.Textarea, max_length=1000))
        if principal and s.status == "Active":
            add(
                "Authorize",
                destination=choice(rooms.exclude(pk=e.room_id)),
                note=short(),
            )
        if admin:
            if s.status == "Active":
                add("Promote", **enroll)
            add(
                "Aid",
                scholarship=forms.IntegerField(
                    initial=s.scholarship,
                    min_value=0,
                    max_value=100,
                    label="Scholarship %",
                ),
                sibling=forms.IntegerField(
                    initial=s.sibling,
                    min_value=0,
                    max_value=100,
                    label="Sibling % (requires another active child)",
                ),
            )
            add(
                "Update",
                stop=forms.ModelChoiceField(
                    Stop.objects.select_related("bus"), required=False, initial=s.stop
                ),
                run=forms.IntegerField(
                    min_value=1, max_value=32767, required=False, initial=s.run
                ),
                status=forms.ChoiceField(
                    choices=Student._meta.get_field("status").choices, initial=s.status
                ),
                bus=forms.ModelChoiceField(
                    Bus.objects.all(), required=False, initial=s.bus
                ),
            )
        if admin or cash:
            add(
                "Invoice",
                fee=choice(
                    Fee.objects.filter(room__enrollment__student=s).select_related(
                        "room"
                    )
                ),
                month=forms.RegexField(
                    r"^(BS )?\d{4}-\d{2}$", label="Month (YYYY-MM or BS YYYY-MM)"
                ),
            )
        if cash:
            add(
                "Record",
                kind=forms.ChoiceField(
                    choices=[
                        (v, v)
                        for v in [
                            "Payment",
                            "Refund",
                            "Discount",
                            "Scholarship",
                            "Credit",
                            "Debit",
                            "Deposit received",
                            "Deposit return",
                            "Reversal",
                        ]
                    ]
                ),
                confirm_repeat=forms.BooleanField(
                    required=False,
                    label="Confirm a separate payment of the same amount today",
                ),
                targets=forms.ModelMultipleChoiceField(
                    s.entry_set.filter(kind="Invoice"),
                    required=False,
                    label="Apply payment here first (then oldest outstanding)",
                    widget=forms.CheckboxSelectMultiple,
                ),
                source=forms.ModelChoiceField(
                    s.entry_set.filter(source=None),
                    required=False,
                    label="Original for refund, deposit return or full reversal",
                ),
                amount=money(),
                reference=short(),
                note=short(),
            )
        if can_teach:
            add("Attendance", date=day(), status=kinds("Present Absent"))
            add(
                "Marks",
                exam=choice(exams),
                draft=forms.BooleanField(required=False, label="Save draft"),
                **fields(
                    False,
                    domains=Domain.objects.filter(active=True)
                    if e.room.name.startswith(("Nursery", "LKG", "UKG"))
                    else (),
                ),
            )
        if family:
            siblings = pupils.exclude(pk=s.pk)
            add(
                "Absence",
                absence=choice(days.filter(present=False)),
                explanation=forms.CharField(max_length=200),
            )
            add("RequestLeave", date=day(), reason=short())
            child_leaves = Leave.objects.filter(child=s)
        if academic:
            from .progress import annual

            annual_data = annual(e)
    else:
        from .dashboard import overview, family_overview

        overdue = (
            Loan.objects.filter(
                Q(staff=user) | Q(student__in=pupils), returned=None, due__lt=today
            )
            .select_related("copy", "student")
            .order_by("due")
        )
        quick = overview(user, roles, assigned, today)
        if is_family:
            family_cards = family_overview(user)
        if assigned.exists():
            add(
                "Lesson",
                subject=choice(assigned),
                kind=kinds("Homework Routine Material"),
                date=day(),
                name=short(),
                body=forms.CharField(widget=forms.Textarea, max_length=2000),
            )
        if roles & {"admin", "founder", "principal", "accountant", "teacher"}:
            add("Leave", date=day(), reason=short())
            leaves = Leave.objects.filter(applicant=user)
        if admin:
            add(
                "Register",
                name=short(),
                guardian=Guardian(
                    label="Parent username or account ID", max_length=150
                ),
                **enroll,
            )
        if cash:
            add(
                "Expense",
                category=kinds("Expense Salary Reversal"),
                expense=forms.ModelChoiceField(
                    Account.objects.filter(category="Expense"),
                    required=False,
                    label="Expense account (optional)",
                ),
                source=forms.ModelChoiceField(
                    Entry.objects.filter(student=None, source=None),
                    required=False,
                    label="Original expense for full reversal",
                ),
                amount=money(),
                reference=short(),
                note=short(),
            )
            add(
                "Bill",
                confirm=forms.BooleanField(
                    label="Generate this month’s scheduled invoices for all active classes"
                ),
            )
        if founder or cash or admin:
            total = Student.objects.count()
            bars = Room.objects.annotate(
                n=Count("enrollment", filter=Q(enrollment__current=True))
            )
            bars = list(bars)
            largest_class = max([r.n for r in bars] + [1])
            ledger = Entry.objects.all()
            from .finance import summarize

            totals, net = summarize(ledger)
            income = -totals.get("Payment", 0) - totals.get("Refund", 0)
            expenses = totals.get("Expense", 0) + totals.get("Salary", 0)
            daily_totals, _ = summarize(ledger.filter(created__date=today))
            daily = [
                dict(kind=kind, net=amount)
                for kind, amount in sorted(daily_totals.items())
            ]
            due = balances()
            outstanding = sum(due.values())
            if founder or cash:
                by_class = {}
                for student_id, name, year in Enrollment.objects.filter(
                    current=True, student_id__in=due
                ).values_list("student_id", "room__name", "room__session"):
                    level = f"{name} · {year}"
                    by_class[level] = by_class.get(level, 0) + due[student_id]
                ranking = sorted(by_class.items(), key=lambda pair: -pair[1])[:6]
                maximum = ranking[0][1] if ranking else 1
        if principal:
            queue = Result.objects.filter(
                stage__in=["Submitted", "Verified", "Approved"]
            ).select_related("enrollment__student", "exam__subject__room")[:10]
        from .locale import digits

        show_directory = office or "teacher" in roles
        q = digits(request.GET.get("q", "").strip()[:80])
        pupil_id = q.upper().removeprefix("MM-").strip()
        status = request.GET.get("status", "")
        if status in {"Active", "Transferred", "Graduated"}:
            students = students.filter(status=status)
        statuses = Student._meta.get_field("status").choices
        sessions = (
            rooms.order_by("session").values_list("session", flat=True).distinct()
        )
        academic_year = request.GET.get("session", "")[:12]
        if academic_year:
            students = students.filter(
                enrollment__room__session=academic_year, enrollment__current=True
            )
            rooms = rooms.filter(session=academic_year)
        room = request.GET.get("room", "")
        if room.isdecimal() and len(room) < 9:
            students = students.filter(
                enrollment__room_id=int(room), enrollment__current=True
            )
        students = students.filter(
            Q(name__icontains=q)
            | Q(pk=int(pupil_id) if pupil_id.isdecimal() and len(pupil_id) < 10 else -1)
        )
        if cash and request.GET.get("due"):
            students = students.filter(pk__in=due)
        students = (
            students.order_by("pk")
            if request.GET.get("sort") == "id"
            else students.order_by("name", "pk")
            if request.GET.get("sort")
            else students.order_by("-id")
        )
        if admin and request.GET.get("export") and request.method == "GET":
            response = HttpResponse(
                content_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="students.csv"'},
            )
            writer = csv.writer(response)
            writer.writerow(["ID", "Name", "Status", "Room ID", "Roll", "Guardian"])

            from .exports import safe

            for pupil in students.select_related("guardian").prefetch_related(
                "enrollment_set"
            ):
                active = next(
                    (x for x in pupil.enrollment_set.all() if x.current), None
                )
                writer.writerow(
                    [
                        pupil.pk,
                        safe(pupil.name),
                        pupil.status,
                        active.room_id if active else "",
                        active.roll if active else "",
                        safe(pupil.guardian.username),
                    ]
                )
            return response
        if cash:
            students = students.prefetch_related("entry_set")
        if show_directory:
            from django.db.models import Prefetch

            students = students.prefetch_related(
                Prefetch(
                    "enrollment_set",
                    queryset=Enrollment.objects.filter(current=True).select_related(
                        "room"
                    ),
                    to_attr="roster",
                )
            )
            rows = Paginator(students, 15).get_page(request.GET.get("p"))
    if request.method == "POST":
        if action not in forms_by_name:
            return HttpResponseForbidden()
        form = forms_by_name[action]
        if form.is_valid():
            d = form.cleaned_data
            target = request.path
            try:
                with transaction.atomic():
                    if action == "Absence":
                        item = d["absence"]
                        item.explanation = d["explanation"]
                        item.save(update_fields=["explanation"])
                    elif action == "RequestLeave":
                        Leave.objects.create(applicant=user, child=s, **d)
                    elif action == "Lesson":
                        Lesson.objects.create(**d)
                    elif action == "Message":
                        Message.objects.create(enrollment=e, sender=user, **d)
                    elif action == "Leave":
                        Leave.objects.create(applicant=user, **d)
                    elif action == "Register":
                        s = Student.objects.create(
                            name=d.pop("name"), guardian=d.pop("guardian")
                        )
                        Enrollment.objects.create(student=s, **d)
                        target = f"/desk/{s.pk}/"
                    elif action == "Authorize":
                        current = (
                            Enrollment.objects.select_for_update()
                            .filter(pk=e.pk, current=True, student__status="Active")
                            .first()
                        )
                        if not current:
                            raise ValueError("Check the current enrollment.")
                        ProgressionPermit.objects.create(
                            actor=user, enrollment=current, **d
                        )
                    elif action == "Promote":
                        current = Student.objects.select_for_update().get(pk=s.pk)
                        if (
                            current.status != "Active"
                            or not history.filter(current=True, pk=e.pk).exists()
                        ):
                            raise ValueError(
                                "Only a current, active enrollment can progress."
                            )
                        destination = d["room"]
                        if (
                            destination.session.isdecimal()
                            and e.room.session.isdecimal()
                            and int(destination.session) < int(e.room.session)
                        ):
                            raise ValueError("Choose the current or a later session.")
                        if history.filter(room=destination).exists():
                            raise ValueError("Choose a new class.")
                        from .progress import check_progression

                        check_progression(e, destination, user)
                        history.filter(current=True).update(current=False)
                        Enrollment.objects.create(student=current, **d)
                        Audit.objects.create(
                            actor=user,
                            action=f"Student {s.pk} · room {e.room_id} to {destination.pk}",
                        )
                    elif action == "Update":
                        from .operations import assign

                        assign(s, **d)
                    elif action == "Invoice":
                        if not invoice(user, s, d["fee"], d["month"])[1]:
                            raise ValueError("This invoice already exists.")
                    elif action == "Aid":
                        if sum(d.values()) > 100:
                            raise ValueError("Total aid cannot exceed 100%.")
                        from uuid import uuid4

                        Request.objects.create(
                            maker=user,
                            student=s,
                            kind="Aid terms",
                            reference="AID-" + uuid4().hex,
                            amount=0,
                            note=f"{d['scholarship']}/{d['sibling']}",
                        )
                        messages.info(
                            request,
                            "Scholarship / sibling percentages submitted for founder approval.",
                        )
                    elif action == "Bill":
                        count = bill(user, today)
                        messages.info(request, f"{count} invoices created.")
                    elif action in ("Expense", "Record"):
                        repeat = d.pop("confirm_repeat", False)
                        if d.get("kind") == "Payment":
                            from .ledger import lock

                            lock("journal")
                            if (
                                not repeat
                                and s.entry_set.filter(
                                    kind="Payment",
                                    amount=-d["amount"],
                                    created__date=today,
                                )
                                .exclude(reference=d["reference"].strip().upper())
                                .exists()
                            ):
                                raise ValueError(
                                    "Possible duplicate payment. Check today’s receipts and confirm a separate payment to continue."
                                )
                        if action == "Expense":
                            d["kind"] = d.pop("category")
                        if "targets" in d:
                            d["targets"] = [t.pk for t in d["targets"].order_by("pk")]
                        item = post(user, s if pk else None, **d)
                        if isinstance(item, Request):
                            messages.info(
                                request,
                                "Pending independent founder approval. No posting yet.",
                            )
                        if item.kind == "Payment":
                            target += f"receipt/{item.pk}/"
                    elif action == "Attendance":
                        from .terms import working

                        if not working(d["date"]):
                            raise ValueError("School is closed on this date.")
                        Attendance.objects.create(
                            enrollment=e,
                            date=d["date"],
                            present=d["status"] == "Present",
                        )
                    elif action == "Marks":
                        from .progress import record

                        draft = d.pop("draft")
                        result = build(e, **d)
                        if draft:
                            result.stage = "Draft"
                        result.save()
                        record(result, user, "Initial marks")
                    Audit.objects.create(actor=user, action=f"{target} {action}")
                messages.success(request, "Saved · " + action)
                return redirect(target)
            except IntegrityError:
                form.add_error(
                    None, "Duplicate record, roll or reference. Nothing saved."
                )
            except ValueError as err:
                form.add_error(None, str(err))
    return render(request, "desk.html", locals())


from django.views.decorators.http import require_POST


@require_POST
def language(request):
    request.session["np"] = not request.session.get("np")
    from django.utils.http import url_has_allowed_host_and_scheme

    target = request.POST.get("next", "/")
    return redirect(
        target
        if target.startswith("/")
        and url_has_allowed_host_and_scheme(target, {request.get_host()})
        else "/"
    )
