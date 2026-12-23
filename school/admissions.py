"""Office-only review. No passwords, uploaded evidence or real identities."""

import unicodedata
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Count, OuterRef, Subquery, Value, Q
from django.db.models.functions import Coalesce
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from .access import require
from .finance import invoice
from .locale import translate_form, month_parts
from .models import (
    Application,
    AdmissionEvent,
    Admission,
    Student,
    User,
    Enrollment,
    Fee,
    Room,
    Audit,
)

DOCUMENTS = [
    "Identity checked",
    "Guardian consent",
    "Prior school record or first admission",
]


def identity(a):
    normalized = "\x1f".join(
        " ".join(unicodedata.normalize("NFKC", v).casefold().split())
        for v in (a.name, a.guardian)
    )

    # Unicode normalization can expand beyond the database column.
    if len(normalized) > 500:
        from hashlib import sha256

        return sha256(normalized.encode()).hexdigest()
    return normalized


class Review(forms.Form):
    documents = forms.MultipleChoiceField(
        choices=[(x, x) for x in DOCUMENTS],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    note = forms.CharField(max_length=150)
    decision = forms.ChoiceField(
        choices=[(x, x) for x in ["Reviewing", "Approved", "Rejected"]]
    )

    def clean(self):
        d = super().clean()
        if d.get("decision") == "Approved" and set(d.get("documents", [])) != set(
            DOCUMENTS
        ):
            raise forms.ValidationError("Complete the checklist before approval.")
        return d


class Convert(forms.Form):
    room = forms.ModelChoiceField(Room.objects.order_by("id"))
    roll = forms.IntegerField(min_value=1, max_value=32767)
    guardian = forms.CharField(
        label="Guardian username",
        max_length=150,
        validators=[UnicodeUsernameValidator()],
    )
    create = forms.BooleanField(
        required=False, label="Create a new parent account with sign-in disabled"
    )
    confirm = forms.BooleanField(label="Guardian and requested class verified")

    def clean_guardian(self):
        return User.normalize_username(self.cleaned_data["guardian"])


def convert(actor, a, data):
    room = data["room"]
    fee = Fee.objects.filter(room=room, name="Admission").first()
    if not fee:
        raise ValueError("Configure an Admission fee for this class first.")
    username = data["guardian"]
    if data["create"]:
        if User.objects.filter(username__iexact=username).exists():
            raise ValueError("Username already in use.")
        parent = User.objects.create_user(username, first_name=a.guardian)
        parent.groups.add(Group.objects.get(name="parent"))
    else:
        parent = (
            User.objects.select_for_update()
            .filter(username=username, is_active=True)
            .first()
        )
        if (
            not parent
            or set(parent.groups.values_list("name", flat=True)) != {"parent"}
            or parent.is_superuser
            or parent.is_staff
        ):
            raise ValueError("Choose an active parent account.")
    if Student.objects.filter(guardian=parent, name__iexact=a.name).exists():
        raise ValueError("This family already has a matching student.")
    student = Student.objects.create(name=a.name, guardian=parent)
    Enrollment.objects.create(student=student, room=room, roll=data["roll"])
    y, m, _ = month_parts(timezone.localdate(), fee.bs)
    charge, _ = invoice(
        actor, student, fee, ("BS " if fee.bs else "") + f"{y:04}-{m:02}"
    )
    Admission.objects.create(applicant=a, student=student, invoice=charge)
    return f"Student MM-{student.pk} · Invoice {charge.pk}"


@login_required
@never_cache
def admissions(request, pk=None):
    require(request.user, "admin")
    applicants = Application.objects.filter(category="Admission")
    latest = AdmissionEvent.objects.filter(applicant=OuterRef("pk")).order_by("-pk")
    if not pk:
        queue = applicants.annotate(
            stage=Coalesce(Subquery(latest.values("stage")[:1]), Value("New"))
        )
        counts = queue.values("stage").annotate(total=Count("id")).order_by("stage")
        stage = request.GET.get("stage", "")
        q = request.GET.get("q", "").strip()[:80]
        if stage:
            queue = queue.filter(stage=stage)
        rows = Paginator(
            queue.filter(Q(name__icontains=q) | Q(guardian__icontains=q)).order_by(
                "-pk"
            ),
            20,
        ).get_page(request.GET.get("p"))
        return render(request, "admissions.html", locals())
    with transaction.atomic():
        a = get_object_or_404(applicants.select_for_update(), pk=pk)
        events = a.reviews.select_related("actor").order_by("-pk")
        last = events.first()
        stage = last.stage if last else "New"
        matches = [
            item
            for item in applicants.only("name", "guardian").exclude(pk=a.pk)
            if identity(a) == identity(item)
        ]
        form = None
        if stage == "Approved":
            form = Convert(request.POST or None)
            fees = Fee.objects.filter(name="Admission").select_related("room")
        elif stage not in ("Converted", "Rejected"):
            form = Review(
                request.POST or None,
                initial={"documents": last.documents if last else []},
            )
        if form is not None:
            translate_form(form)
        if form and form.is_valid():
            try:
                with transaction.atomic():
                    data = form.cleaned_data
                    if stage == "Approved":
                        note = convert(request.user, a, data)
                        decision = "Converted"
                        documents = last.documents
                    else:
                        decision = data["decision"]
                        note = data["note"]
                        documents = data["documents"]
                        if (
                            decision == "Approved"
                            and AdmissionEvent.objects.filter(
                                identity=identity(a), stage="Approved"
                            ).exists()
                        ):
                            raise ValueError(
                                "A matching applicant was already approved."
                            )
                    AdmissionEvent.objects.create(
                        actor=request.user,
                        applicant=a,
                        stage=decision,
                        note=note,
                        documents=documents,
                        identity=identity(a),
                    )
                    a.status = (
                        "Closed"
                        if decision in ("Converted", "Rejected")
                        else "Reviewing"
                    )
                    a.save(update_fields=["status"])
                    Audit.objects.create(
                        actor=request.user, action=f"Admission {pk} · {decision}"
                    )
                messages.success(request, decision)
                return redirect(request.path)
            except (IntegrityError, ValueError) as exc:
                form.add_error(
                    None,
                    str(exc)
                    if isinstance(exc, ValueError)
                    else "Duplicate applicant, account or roll. Nothing saved.",
                )
        return render(request, "admissions.html", locals())
