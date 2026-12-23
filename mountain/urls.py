from django.urls import path, register_converter


class RecordId:
    regex = r"[1-9][0-9]{0,18}"

    def to_python(self, value):
        number = int(value)
        if number >= 2**63:
            raise ValueError()
        return number

    def to_url(self, value):
        return str(value)


register_converter(RecordId, "record")
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from school.academics import academics, cards
from school.registry import registry
from school.admissions import admissions
from school.progress import workflow, history_csv
from school.attendance import roll, personnel
from school import security
from school.operations import resources
from school.content import photo, stylesheet
from school.search import search
from school.books import books
from school.finance import statement
from school.views import home, desk, Login, language

urlpatterns = [
    path(area + "/", resources, {"area": area})
    for area in ["library", "transport", "inventory"]
] + [
    path("assets/school.css", stylesheet),
    path("search/", search),
    path("exams/", academics),
    path("exams/<record:pk>/", academics),
    path("exams/<record:pk>/<str:kind>/", cards),
    path("admissions/", admissions),
    path("admissions/<record:pk>/", admissions),
    path("registry/", registry),
    path("registry/<record:pk>/", registry),
    path("review/<record:pk>/", workflow),
    path("history/<record:pk>/", history_csv),
    path("roll/", roll),
    path("personnel/", personnel),
    path("accounts/", security.accounts),
    path("accounts/<record:pk>/", security.accounts),
    path("factor/", security.factor),
    path("password/", security.Change.as_view()),
    path("reset/", security.Reset.as_view()),
    path(
        "recover/<uidb64>/<token>/",
        security.Confirm.as_view(),
        name="password_reset_confirm",
    ),
    path("health/", security.health),
    path("photo/<record:pk>/", photo),
    path("books/", books),
    path("finance/", statement),
    path("language/", language),
    path("", home),
    path("page/<record:pk>/", home),
    path("login/", Login.as_view()),
    path("logout/", LogoutView.as_view()),
    path("manage/", admin.site.urls),
    path("desk/", desk),
    path("desk/<record:pk>/", desk),
    path("desk/<record:pk>/receipt/<record:receipt>/", desk),
]

# Serve bundled admin CSS/JS only for the loopback demo with DEBUG disabled.
from django.contrib.staticfiles.views import serve
from django.urls import re_path

from django.conf import settings

if settings.DEMO:
    urlpatterns += [re_path(r"^static/(?P<path>admin/.*)$", serve, {"insecure": True})]

handler400 = "mountain.errors.bad_request"
handler403 = "mountain.errors.denied"
handler404 = "mountain.errors.missing"
handler500 = "mountain.errors.failed"
