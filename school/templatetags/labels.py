from django import template
from django.utils.translation import gettext as _
import nepali_datetime

register = template.Library()


@register.simple_tag
def label(key):
    return _(key)


@register.filter
def bs(value):
    try:
        return str(nepali_datetime.date.from_datetime_date(value)) + " BS"
    except (TypeError, OverflowError, ValueError, IndexError, KeyError):
        return ""
