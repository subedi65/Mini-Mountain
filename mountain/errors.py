"""Render recovery links without touching a failed database or echoing request data."""

from django.http import HttpResponse


def error_page(status, title, ne):
    def render(request, exception=None):
        return HttpResponse(
            f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{status} · Mini Mountain</title>
<main style="font:1.15rem/1.65 system-ui;max-width:36rem;margin:10vh auto;padding:2rem;color:#12344b">
<strong>Mini Mountain · Independent demonstration</strong><h1>{status} · {title}</h1>
<p lang="ne">{ne}</p><a href="/">Home / गृहपृष्ठ</a> · <a href="/desk/">Dashboard / ड्यासबोर्ड</a></main></html>""",
            status=status,
            headers={"Cache-Control": "no-store"},
        )

    return render


bad_request = error_page(400, "Check your request", "अनुरोध जाँच गर्नुहोस्।")
denied = error_page(403, "Access denied", "पहुँच अनुमति छैन।")
missing = error_page(404, "Page unavailable", "पृष्ठ फेला परेन।")
failed = error_page(500, "Unable to complete the request", "अनुरोध पूरा गर्न सकिएन।")
