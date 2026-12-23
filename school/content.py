import io
from PIL import Image, UnidentifiedImageError
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from .models import Page, Branding, Application


def clean_image(file):
    if file.size > 2 * 1024**2:
        raise ValidationError("Maximum 2 MiB.")
    try:
        with Image.open(io.BytesIO(file.read()), formats=["JPEG", "PNG"]) as source:
            if source.width * source.height > 6_000_000 or getattr(
                source, "is_animated", False
            ):
                raise ValidationError("Use a still image up to six megapixels.")
            source.thumbnail((1440, 1080))
            output = io.BytesIO()
            source.convert("RGB").save(output, "JPEG", quality=82)
            return output.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError, ValueError):
        raise ValidationError("Upload a valid JPEG or PNG.")


class EditPage(forms.ModelForm):
    upload = forms.FileField(required=False, label="Replace photo · JPEG or PNG")
    remove = forms.BooleanField(required=False, label="Remove photo")

    class Meta:
        model = Page
        fields = "__all__"

    def clean(self):
        data = super().clean()
        if data.get("remove"):
            self.instance.photo = None
        elif data.get("upload"):
            self.instance.photo = clean_image(data["upload"])
        return data


class Contact(forms.ModelForm):
    class Meta:
        model = Application
        fields = ["name", "email", "inquiry"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["inquiry"].required = True
        self.fields[
            "email"
        ].help_text = "Use a fictional address ending in @example.invalid."


def photo(request, pk):
    page = get_object_or_404(
        Page.objects.filter(published=True, photo__isnull=False), pk=pk
    )
    return HttpResponse(
        bytes(page.photo),
        content_type="image/jpeg",
        headers={
            "Content-Security-Policy": "default-src 'none'",
            "Cache-Control": "no-store",
        },
    )


def branding(request):
    from .models import Stationery

    return {
        "stationery": Stationery.objects.first()
        if request.user.is_authenticated
        else None,
        "brand": Branding.objects.first(),
        "public_nav": set(
            Page.objects.filter(published=True, pk__in=[2, 3, 4]).values_list(
                "pk", flat=True
            )
        ),
    }


def render_facts(page, language):
    # Only replace the original placeholder prose in memory. Preserve editorial copy.
    from .models import Bus

    defaults = {
        8: (
            "Explore a fictional team of 36 educators and four leadership and office roles in the demo.",
            "नमुनामा ३६ शिक्षक र कार्यालय तथा नेतृत्वका चार काल्पनिक भूमिका छन्।",
        ),
        9: (
            "Sample facilities include a reading room, computer lab and two bus routes.",
            "नमुना सुविधामा वाचनालय, कम्प्युटर प्रयोगशाला र दुई बस मार्ग छन्।",
        ),
    }
    descriptions = {
        8: (
            "Meet the teaching team through our classroom programmes.",
            "कक्षाका कार्यक्रममार्फत हाम्रो शिक्षक टोलीसँग परिचित हुनुहोस्।",
        ),
        9: (
            "Our sample facilities include a reading room and a computer lab.",
            "नमुना सुविधामा वाचनालय र कम्प्युटर प्रयोगशाला छन्।",
        ),
    }
    if page.body in defaults[page.pk]:
        page.body = descriptions[page.pk][int(language == "ne")]
    if page.pk == 9:
        page.buses = Bus.objects.count()


def stylesheet(request):
    # One public, static stylesheet. Do not pass request or session context.
    from django.template.loader import get_template
    from django.utils.cache import patch_cache_control

    response = HttpResponse(get_template("style.css").render(), content_type="text/css")
    patch_cache_control(response, public=True, max_age=86400)
    return response
