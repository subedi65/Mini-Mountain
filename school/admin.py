from django.contrib import admin
from .models import *

admin.site.register([Branding, Bus, Room])


@admin.register(GuardianLink)
class FamilyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return ("student",) if obj else ()


from django.shortcuts import redirect

admin.site.login = lambda request, **kwargs: redirect("/login/?next=/manage/")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = (
        "asset_code",
        "name",
        "category",
        "available",
        "condition",
        "service_due",
    )
    exclude = ("borrower", "due")

    def get_readonly_fields(self, request, obj=None):
        return ("available", "category", "asset_code") if obj else ("available",)

    list_filter = ("category",)
    search_fields = ("name", "asset_code")


@admin.register(Leave)
class LeaveAdmin(admin.ModelAdmin):
    list_display = ("applicant", "child", "date", "reason", "approved")
    readonly_fields = ("applicant", "child", "date", "reason")


@admin.register(StaffDay)
class DayAdmin(admin.ModelAdmin):
    list_display = ("staff", "date", "status")
    list_filter = ("date", "status")


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ("name", "subject", "date", "start", "venue", "full", "passing")
    list_filter = ("name", "subject__room")
    search_fields = ("subject__name", "name", "subject__room__name")

    def get_readonly_fields(self, request, obj=None):
        return (
            (
                "name",
                "subject",
                "full",
                "passing",
                "scale",
                "internal_max",
                "practical_max",
            )
            if obj and obj.result_set.exists()
            else (("subject",) if obj and hasattr(obj, "termexam") else ())
        )


@admin.register(Subject)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("room", "name", "teacher")
    list_filter = ("room", "teacher")

    def get_readonly_fields(self, request, obj=None):
        return ("room", "name") if obj and obj.exam_set.exists() else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "teacher":
            kwargs["queryset"] = User.objects.filter(groups__name="teacher")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Fee)
class FeeAdmin(admin.ModelAdmin):
    list_display = ("room", "name", "amount", "starts", "ends", "interval", "aid")
    list_filter = ("room", "name", "aid")

    def get_readonly_fields(self, request, obj=None):
        return (
            ("room", "name", "amount", "aid", "bs", "starts", "ends", "interval")
            if obj
            else ()
        )


@admin.register(Account)
class ChartAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "category")

    def get_readonly_fields(self, request, obj=None):
        return ("code", "category") if obj else ()


@admin.register(Rate)
class RateAdmin(admin.ModelAdmin):
    list_display = ("fee", "effective", "amount", "aid", "reason")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Preparation)
class PracticeAdmin(admin.ModelAdmin):
    list_display = ("track", "enrollment", "subject", "date")
    list_filter = ("track",)

    def formfield_for_foreignkey(self, field, request, **kwargs):
        if field.name == "enrollment":
            kwargs["queryset"] = Enrollment.objects.filter(
                m.Q(room__name__startswith="8 ") | m.Q(room__name__startswith="10 "),
                current=True,
            ).select_related("student", "room")
        return super().formfield_for_foreignkey(field, request, **kwargs)


@admin.register(ClassSlot)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ("subject", "date", "start", "end", "venue")
    list_filter = ("date", "subject__teacher")


admin.site.register(Rubric)

admin.site.register([Stop, Book])

from .content import EditPage


@admin.register(Page)
class Editor(admin.ModelAdmin):
    form = EditPage
    list_display = ("name", "kind", "published", "event_date", "album")
    list_filter = ("kind", "published")
    search_fields = ("name", "name_ne", "body")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("photo")


@admin.register(Application)
class Inbox(admin.ModelAdmin):
    list_display = ("name", "category", "status", "level")
    list_filter = ("category", "status")
    readonly_fields = ("category", "name", "level", "guardian", "inquiry", "email")

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if (
            obj.email
            and obj.email.endswith("@example.invalid")
            and obj.response
            and obj.status == "Responded"
            and {"status", "response"}.intersection(form.changed_data)
        ):
            from django.core.mail import send_mail
            from django.conf import settings

            if settings.DEMO:
                send_mail(
                    "Mini Mountain · demo enquiry", obj.response, None, [obj.email]
                )


admin.site.register(
    [
        Weekday,
        CalendarException,
        Domain,
        StatementGroup,
        Crew,
        VehicleDeadline,
        Stationery,
        Portrait,
    ]
)


class AppendOnly(admin.ModelAdmin):
    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TermExam)
class TermAdmin(AppendOnly):
    list_display = ("exam", "term", "subject")


@admin.register(Schedule)
class ScheduleAdminHistory(AppendOnly):
    list_display = (
        "fee",
        "effective",
        "starts",
        "ends",
        "interval",
        "optional",
        "reason",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("fee__room")

    def get_form(self, request, obj=None, **kwargs):
        if request.method == "POST":
            from .ledger import lock

            lock("journal")
        return super().get_form(request, obj, **kwargs)


@admin.register(ServicePeriod)
class ServiceAdmin(AppendOnly):
    list_display = ("student", "fee", "starts", "ends", "reason")
    search_fields = ("student__name", "fee__name")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("student", "fee__room")

    def get_form(self, request, obj=None, **kwargs):
        if request.method == "POST":
            from .ledger import lock

            lock("journal")
        return super().get_form(request, obj, **kwargs)
