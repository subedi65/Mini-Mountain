import csv
from io import StringIO
from django import forms
from django.core.management.base import CommandError
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.views.decorators.cache import never_cache
from django.contrib import messages
from .management.commands.import_students import import_rows
from .models import User, StaffProfile, Audit, Room, Subject, Enrollment


class Upload(forms.Form):
    roster = forms.FileField(label="UTF-8 CSV, at most 256 KiB")


class Profile(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["salary"].required = False

    def clean_salary(self):
        value = self.cleaned_data.get("salary")
        return self.instance.salary if value is None else value

    class Meta:
        model = StaffProfile
        fields = ["display_name", "position", "joined", "contract", "ended", "salary"]
        widgets = {"joined": forms.DateInput(attrs={"type": "date"})}


@login_required
@never_cache
def registry(request, pk=None):
    if not request.user.groups.filter(name="admin").exists():
        return HttpResponseForbidden()
    staff = (
        User.objects.filter(
            groups__name__in=["admin", "teacher", "principal", "accountant", "founder"]
        )
        .distinct()
        .select_related("staffprofile")
        .prefetch_related("groups")
        .order_by("username")
    )
    if pk:
        member = get_object_or_404(staff, pk=pk)
        assignments = Subject.objects.filter(teacher=member).select_related("room")
        profile = Profile(
            request.POST or None,
            instance=getattr(member, "staffprofile", None),
            initial={}
            if hasattr(member, "staffprofile")
            else {
                "display_name": member.get_full_name() or member.username,
                "position": member.groups.first().name,
            },
        )
        if profile.is_valid():
            with transaction.atomic():
                record = profile.save(commit=False)
                record.user = member
                record.save()
                Audit.objects.create(actor=request.user, action=f"Staff profile {pk}")
            messages.success(request, "Staff profile saved.")
            return redirect("/registry/")
    else:
        rooms = Room.objects.order_by("id")
        upload = Upload(request.POST or None, request.FILES or None)
        if upload.is_valid():
            file = upload.cleaned_data["roster"]
            try:
                if file.size > 262144:
                    raise CommandError("File too large.")
                with transaction.atomic():
                    count = import_rows(
                        StringIO(file.read().decode("utf-8-sig"), newline="")
                    )
                    Audit.objects.create(
                        actor=request.user, action=f"CSV intake {count}"
                    )
                messages.success(request, f"{count} students registered.")
                return redirect("/desk/")
            except (CommandError, UnicodeError, csv.Error) as exc:
                upload.add_error("roster", str(exc))
    return render(request, "registry.html", locals())
