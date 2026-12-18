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
    return {
        "brand": Branding.objects.first(),
        "public_nav": set(
            Page.objects.filter(published=True, pk__in=[2, 3, 4]).values_list(
                "pk", flat=True
            )
        ),
    }
