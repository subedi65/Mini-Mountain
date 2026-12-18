import csv
from django.http import HttpResponse


def safe(value):
    value = str(value)
    return (
        "'" + value
        if value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
        or value.startswith(("\t", "\r", "\n"))
        else value
    )


def export(name, header, rows):
    response = HttpResponse(
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
    )
    writer = csv.writer(response)
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe(v) for v in row])
    return response
