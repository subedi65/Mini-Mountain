from django.contrib import admin
from .models import *

admin.site.register([Page, Application, Bus, Room, Fee, Subject, Exam])

from django.shortcuts import redirect

admin.site.login = lambda request, **kwargs: redirect("/login/?next=/manage/")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("asset_code", "name", "category", "borrower", "due")
    list_filter = ("category",)
    search_fields = ("name", "asset_code")


@admin.register(Leave)
class LeaveAdmin(admin.ModelAdmin):
    list_display = ("applicant", "date", "reason", "approved")
    readonly_fields = ("applicant", "date", "reason")


@admin.register(StaffDay)
class DayAdmin(admin.ModelAdmin):
    list_display = ("staff", "date", "status")
    list_filter = ("date", "status")
