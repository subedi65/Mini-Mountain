from django.urls import path
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from school.academics import academics, cards
from school.registry import registry
from school.progress import workflow, history_csv
from school.attendance import roll, personnel
from school import security
from school.operations import resources
from school.content import photo
from school.books import books
from school.finance import statement
from school.views import home, desk, Login, language

urlpatterns = [
    path(area + "/", resources, {"area": area})
    for area in ["library", "transport", "inventory"]
] + [
    path("exams/", academics),
    path("exams/<int:pk>/", academics),
    path("exams/<int:pk>/<str:kind>/", cards),
    path("registry/", registry),
    path("registry/<int:pk>/", registry),
    path("review/<int:pk>/", workflow),
    path("history/<int:pk>/", history_csv),
    path("roll/", roll),
    path("personnel/", personnel),
    path("accounts/", security.accounts),
    path("accounts/<int:pk>/", security.accounts),
    path("factor/", security.factor),
    path("password/", security.Change.as_view()),
    path("reset/", security.Reset.as_view()),
    path(
        "recover/<uidb64>/<token>/",
        security.Confirm.as_view(),
        name="password_reset_confirm",
    ),
    path("health/", security.health),
    path("photo/<int:pk>/", photo),
    path("books/", books),
    path("finance/", statement),
    path("language/", language),
    path("", home),
    path("page/<int:pk>/", home),
    path("login/", Login.as_view()),
    path("logout/", LogoutView.as_view()),
    path("manage/", admin.site.urls),
    path("desk/", desk),
    path("desk/<int:pk>/", desk),
    path("desk/<int:pk>/receipt/<int:receipt>/", desk),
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
