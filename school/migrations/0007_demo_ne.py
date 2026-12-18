from django.db import migrations

COPY = """समाचार र सूचना|पारिवारिक पठन बिहान • फेब्रुअरी १२ मा पुस्तकालयमा मनपर्ने कथा ल्याउनुहोस्।
शैक्षिक कार्यक्रम|नर्सरी, एलकेजी र यूकेजीमा खेल्दै भाषा सिकिन्छ। कक्षा १ देखि १० सम्म भाषा, गणित, विज्ञान र सिर्जनात्मक परियोजना समावेश छन्।
भर्ना|कक्षा छानेर तल काल्पनिक विवरण पठाउनुहोस्। नमुना कार्यालयले आवेदन हेर्नेछ।
विद्यालय परिचय|बाह्रदशी–०६, झापाको अङ्ग्रेजी माध्यमको माध्यमिक विद्यालय समुदायको नमुना।
विद्यालयको इतिहास|प्रमाणित विवरण विद्यालयबाट प्राप्त हुन बाँकी छ।
संस्थापकको सन्देश|नमुना विषय • सिकाइ जिज्ञासाबाट सुरु हुन्छ।
प्रधानाध्यापकको सन्देश|नमुना विषय • घर र विद्यालयमा सँगै पढौँ।
शिक्षक र कर्मचारी|नमुनामा ३६ शिक्षक र कार्यालय तथा नेतृत्वका चार काल्पनिक भूमिका छन्।
सुविधा|नमुना सुविधामा वाचनालय, कम्प्युटर प्रयोगशाला र दुई बस मार्ग छन्।
विद्यालय गतिविधि|कथा समूह • हरेक साता ठूला र साना विद्यार्थी मिलेर कथा पढ्ने कार्यक्रम।
बिदा र पात्रो|नमुना पात्रो • पहिलो त्रैमासिक परीक्षा १ जुलाई २०२६ बाट। बिदाको मिति पुष्टि हुन बाँकी छ।
फोटो र भिडियो|तस्बिर र भिडियोका लागि अनुमति पर्खिँदैछ।
उपलब्धि|प्रमाणित उपलब्धि प्राप्त भएको छैन।
सम्पर्क|बाह्रदशी–०६, झापा, नेपाल • office@example.invalid"""


def populate(Page):
    names = [
        "News & announcements",
        "Academic programs",
        "Admissions",
        "About the school",
        "School history",
        "Founder’s message",
        "Principal’s message",
        "Faculty & staff",
        "Facilities",
        "School activities",
        "Holidays & calendar",
        "Photo & video gallery",
        "Achievements",
        "Contact",
    ]
    for name, line in zip(names, COPY.splitlines()):
        title, body = line.split("|")
        Page.objects.filter(name=name, name_ne="", body_ne="").update(
            name_ne=title, body_ne=body
        )


def forward(apps, editor):
    populate(apps.get_model("school", "Page"))


class Migration(migrations.Migration):
    dependencies = [("school", "0006_page_body_ne_page_name_ne_staffprofile")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
