from django.urls import path
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from school.academics import academics, cards
from school.registry import registry
from school.progress import workflow, history_csv
from school.attendance import roll, personnel
from school.books import books
from school.finance import statement
from school.views import home, desk, Login, language

urlpatterns = [
    path("exams/", academics),
    path("exams/<int:pk>/", academics),
    path("exams/<int:pk>/<str:kind>/", cards),
    path("registry/", registry),
    path("registry/<int:pk>/", registry),
    path("review/<int:pk>/", workflow),
    path("history/<int:pk>/", history_csv),
    path("roll/", roll),
    path("personnel/", personnel),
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

urlpatterns += [re_path(r"^static/(?P<path>admin/.*)$", serve, {"insecure": True})]
