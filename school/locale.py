from django import forms
from django.utils import translation
from django.utils.translation import gettext as _
from django.utils import timezone
import nepali_datetime


def localized(get_response):
    def middleware(request):
        request.LANGUAGE_CODE = "ne" if request.session.get("np") else "en"
        with translation.override(request.LANGUAGE_CODE):
            response = get_response(request)
            response.setdefault("Content-Language", request.LANGUAGE_CODE)
            return response

    return middleware


def translate_form(form):
    for name, field in form.fields.items():
        field.label = _(field.label or name.replace("_", " ").capitalize())
        if isinstance(field, forms.ChoiceField) and not isinstance(
            field, forms.ModelChoiceField
        ):
            field.choices = [(k, _(v)) for k, v in field.choices]
    return form


class SchoolDate(forms.DateField):
    def __init__(self, **kwargs):
        super().__init__(
            initial=timezone.localdate,
            input_formats=["%Y-%m-%d"],
            help_text=_("YYYY-MM-DD or BS 2083-01-01"),
            **kwargs,
        )

    def to_python(self, value):
        if isinstance(value, str) and value.strip().upper().startswith("BS "):
            try:
                parts = value.strip()[3:].split("-")
                if len(parts) != 3:
                    raise ValueError()
                return nepali_datetime.date(*map(int, parts)).to_datetime_date()
            except (ValueError, TypeError, OverflowError, IndexError, KeyError):
                raise forms.ValidationError(_("Check the BS date."))
        return super().to_python(value)
