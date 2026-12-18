from django.contrib import admin
from .models import *

admin.site.register([Page, Application, Bus, Room])

from django.shortcuts import redirect

admin.site.login = lambda request, **kwargs: redirect("/login/?next=/manage/")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("asset_code", "name", "category", "borrower", "due")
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
            else ()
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
            ("room", "name", "amount", "aid", "bs")
            if obj and obj.rate_set.exists()
            else (("room", "name") if obj else ())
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
