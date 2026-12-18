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


@register.filter
def npr(number):
    from django.utils.translation import get_language

    text = f"{number:,.2f}"
    if get_language() == "ne":
        return "रु " + text.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
    return "NPR " + text
