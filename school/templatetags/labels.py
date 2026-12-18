from django import template

register = template.Library()
NEPALI = {
    "About": "परिचय",
    "Academics": "शिक्षा",
    "Admissions": "भर्ना",
    "Portal login": "लगइन",
    "Dashboard": "ड्यासबोर्ड",
    "Sign out": "बाहिरिनुहोस्",
    "Overview": "अवलोकन",
    "Attendance": "हाजिरी",
    "Fees": "शुल्क",
    "Results": "नतिजा",
    "Search": "खोज्नुहोस्",
    "Report card": "प्रगति विवरण",
    "Students": "विद्यार्थीहरू",
}


@register.simple_tag(takes_context=True)
def label(context, key):
    return NEPALI.get(key, key) if context["request"].session.get("np") else key
