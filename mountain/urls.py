from django.urls import path
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from school.finance import statement
from school.views import home, desk, Login, language

urlpatterns = [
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
