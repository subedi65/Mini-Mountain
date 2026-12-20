from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.db.models import Q
from .models import Student, User


def require(user, *roles):
    if not user.is_active or not user.groups.filter(name__in=roles).exists():
        raise PermissionDenied


def family(user):
    return Student.objects.filter(
        Q(guardianlink__parent=user, guardianlink__parent__groups__name="parent")
        | Q(guardian=user, guardian__groups__name="parent")
        | Q(account=user, account__groups__name="student")
    ).distinct()


def family_or_office(user, pk):
    pupils = (
        Student.objects.all()
        if user.groups.filter(name__in=["admin", "principal"]).exists()
        else family(user)
    )
    return get_object_or_404(pupils, pk=pk)


def employees():
    return User.objects.filter(
        groups__name__in=["founder", "principal", "admin", "teacher", "accountant"]
    ).distinct()
