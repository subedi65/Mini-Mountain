import base64, io, time, secrets
import pyotp, qrcode
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from django.contrib.auth.views import (
    PasswordChangeView,
    PasswordResetView,
    PasswordResetConfirmView,
)
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from datetime import timedelta
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.conf import settings
from django.utils.cache import add_never_cache_headers
from .models import AttemptWindow
from django.core.paginator import Paginator
from django.dispatch import receiver
from django.shortcuts import get_object_or_404, redirect, render
from django.http import HttpResponse, JsonResponse
from django.db import connection, DatabaseError
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django import forms
from .models import AccessState, AuthEvent, Audit, User
from .access import require, employees
from .locale import digits

ROLES = "admin founder principal accountant teacher parent student".split()


def state(user):
    return AccessState.objects.get_or_create(user=user)[0]


@transaction.atomic
def throttle(request, area, limit=15):
    now = timezone.now()
    key = salted_hmac(
        area, request.META.get("REMOTE_ADDR", "-"), algorithm="sha256"
    ).hexdigest()
    window, new = AttemptWindow.objects.select_for_update().get_or_create(
        key=key, defaults={"expires": now + timedelta(minutes=1)}
    )
    if window.expires <= now:
        window.expires = now + timedelta(minutes=1)
        window.hits = 0
    if window.hits >= limit:
        return True
    window.hits += 1
    window.save()
    if new:
        AttemptWindow.objects.filter(expires__lt=now).delete()
    return False


@receiver(user_logged_in)
def logged_in(sender, user, request, **kwargs):
    if request:
        request.session["epoch"] = state(user).epoch
        request.session["issued"] = int(time.time())
    AuthEvent.objects.create(username=user.username, event="Login")


@receiver(user_logged_out)
def logged_out(sender, user, **kwargs):
    if user:
        AuthEvent.objects.create(username=user.username, event="Logout")


@receiver(user_login_failed)
def failed(sender, credentials, **kwargs):
    AuthEvent.objects.create(
        username=str(credentials.get("username", ""))[:150], event="Login failed"
    )


def account_guard(get_response):
    def middleware(request):
        if request.path_info == "/assets/school.css":
            return get_response(request)
        if request.user.is_authenticated:
            profile = state(request.user)
            if (
                request.session.get("epoch") != profile.epoch
                or time.time() - request.session.get("issued", 0)
                >= settings.SESSION_MAX_LIFETIME
            ):
                AuthEvent.objects.create(
                    username=request.user.username, event="Session expired or revoked"
                )
                logout(request)
                return redirect("/login/")
            if profile.temporary and request.path not in ("/password/", "/logout/"):
                return redirect("/password/")
        response = get_response(request)
        if request.user.is_authenticated:
            add_never_cache_headers(response)
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response

    return middleware


def code_ok(key, code):
    return (
        pyotp.TOTP(key).verify(digits(code.strip()))
        if code and digits(code.strip()).isascii()
        else False
    )


class SignIn(AuthenticationForm):
    code = forms.CharField(
        required=False, max_length=6, label="Authenticator code (if enabled)"
    )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        profile = state(user)
        if profile.otp:
            step = int(time.time()) // 30
            if not code_ok(
                profile.otp, self.cleaned_data.get("code")
            ) or not AccessState.objects.filter(pk=profile.pk, counter__lt=step).update(
                counter=step
            ):
                AuthEvent.objects.create(
                    username=user.username, event="Second factor rejected"
                )
                raise forms.ValidationError(
                    "Check your sign-in details and use a fresh code."
                )


class Change(PasswordChangeView):
    template_name = "password.html"
    success_url = "/desk/"

    def form_valid(self, form):
        response = super().form_valid(form)
        AccessState.objects.filter(user=self.request.user).update(temporary=False)
        AuthEvent.objects.create(
            username=self.request.user.username, event="Password changed"
        )
        messages.success(self.request, "Password changed.")
        return response


class Reset(PasswordResetView):
    def dispatch(self, request, *args, **kwargs):
        if not settings.DEMO:
            return HttpResponse(
                "Recovery delivery disabled. Contact the account administrator.",
                status=503,
            )
        return super().dispatch(request, *args, **kwargs)

    template_name = "password.html"
    email_template_name = "reset_email.txt"
    success_url = "/login/"

    def post(self, request, *args, **kwargs):
        if throttle(request, "reset", 5):
            return HttpResponse(status=429)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        messages.info(
            self.request,
            "If a matching account exists, a private reset link has been sent.",
        )
        AuthEvent.objects.create(username="", event="Reset requested")
        return super().form_valid(form)


class Confirm(PasswordResetConfirmView):
    template_name = "password.html"
    success_url = "/login/"

    def form_valid(self, form):
        response = super().form_valid(form)
        AccessState.objects.filter(user=self.user).update(temporary=False)
        AuthEvent.objects.create(username=self.user.username, event="Reset completed")
        return response


@never_cache
@login_required
@sensitive_post_parameters()
def factor(request):
    require(request.user, *ROLES[:5])
    profile = state(request.user)
    if not profile.otp:
        key = request.session.setdefault("setup", pyotp.random_base32())
        buffer = io.BytesIO()
        qrcode.make(
            pyotp.TOTP(key).provisioning_uri(
                request.user.username, issuer_name="Mini Mountain Demo"
            )
        ).save(buffer, format="PNG")
        qr = base64.b64encode(buffer.getvalue()).decode()
    if request.method == "POST":
        if throttle(request, "factor", 6):
            return HttpResponse(status=429)
        step = int(time.time()) // 30
        if (
            request.user.check_password(request.POST.get("password", ""))
            and profile.counter < step
            and code_ok(profile.otp or key, request.POST.get("code", ""))
        ):
            profile.otp = "" if profile.otp else key
            profile.epoch += 1
            profile.counter = step
            if not AccessState.objects.filter(
                pk=profile.pk, epoch=profile.epoch - 1, counter__lt=step
            ).update(otp=profile.otp, epoch=profile.epoch, counter=step):
                return HttpResponse("Use a fresh code.", status=409)
            request.session.cycle_key()
            request.session.pop("setup", None)
            request.session["epoch"] = profile.epoch
            AuthEvent.objects.create(
                username=request.user.username, event="Second factor changed"
            )
            return redirect("/desk/")
        messages.error(request, "Check your password and code.")
    return render(
        request,
        "account.html",
        dict(factor=True, enabled=bool(profile.otp), qr=locals().get("qr")),
    )


class NewIdentity(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username"]


class AccessForm(forms.Form):
    roles = forms.MultipleChoiceField(
        choices=[(v, v.title()) for v in ROLES],
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    active = forms.BooleanField(required=False)
    email = forms.EmailField(required=False)
    temporary = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        strip=False,
        label="New temporary password (optional)",
    )


@never_cache
@login_required
@sensitive_post_parameters("temporary")
@transaction.atomic
def accounts(request, pk=None):
    require(request.user, "admin")
    users = User.objects.exclude(pk=request.user.pk).exclude(is_superuser=True)
    if pk:
        person = get_object_or_404(users.select_for_update(), pk=pk)
        roles = list(person.groups.values_list("name", flat=True))
        form = AccessForm(
            request.POST or None,
            initial=dict(roles=roles, active=person.is_active, email=person.email),
        )
        from .models import Student

        if not hasattr(person, "student"):
            form.fields["student"] = forms.ModelChoiceField(
                Student.objects.filter(account=None),
                required=False,
                label="For new student login only · link pupil",
            )
        if form.is_valid():
            d = form.cleaned_data
            try:
                if d.get("student") and d["roles"] != ["student"]:
                    raise forms.ValidationError(
                        "Select only the student role to link this pupil."
                    )
                if d["temporary"]:
                    validate_password(d["temporary"], person)
                if (
                    d["email"]
                    and User.objects.exclude(pk=pk)
                    .filter(email__iexact=d["email"])
                    .exists()
                ):
                    raise forms.ValidationError("Email already assigned.")
                if set(d["roles"]) & {"parent", "student"} and len(d["roles"]) > 1:
                    raise forms.ValidationError(
                        "Family accounts must have one role only."
                    )
            except forms.ValidationError as exc:
                form.add_error(None, exc)
            else:
                if d.get("student"):
                    if not Student.objects.filter(
                        pk=d["student"].pk, account=None
                    ).update(account=person):
                        messages.error(request, "Pupil already linked.")
                        return redirect(request.path)
                profile = state(person)
                profile.epoch += 1
                if d["temporary"]:
                    person.set_password(d["temporary"])
                    profile.temporary = True
                profile.save()
                person.email = d["email"]
                person.is_staff = "admin" in d["roles"]
                person.is_active = d["active"]
                person.groups.set(Group.objects.filter(name__in=d["roles"]))
                person.save()
                Audit.objects.create(
                    actor=request.user,
                    action=f"Access {pk} active={person.is_active} {roles} → {d['roles']} issued={bool(d['temporary'])}"[
                        :150
                    ],
                )
                messages.success(request, "Access updated. Existing sessions revoked.")
                return redirect("/accounts/")
    else:
        create = NewIdentity(request.POST or None)
        if create.is_valid():
            new = create.save(commit=False)
            new.set_unusable_password()
            new.is_active = False
            new.save()
            Audit.objects.create(
                actor=request.user, action=f"Provisioned inactive account {new.pk}"
            )
            return redirect(f"/accounts/{new.pk}/")
        q = request.GET.get("q", "")[:100]
        rows = Paginator(
            users.filter(username__icontains=q)
            .order_by("id")
            .prefetch_related("groups"),
            20,
        ).get_page(request.GET.get("p"))
        events = AuthEvent.objects.order_by("-id")[:20]
    return render(request, "account.html", locals())


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok"})
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
