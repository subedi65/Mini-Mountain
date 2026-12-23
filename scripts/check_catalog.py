"""Validate the compiled Nepali catalogue without installing system gettext in CI."""

from gettext import GNUTranslations
from pathlib import Path
import re
import polib

root = Path(__file__).resolve().parents[1] / "school"
base = root / "locale/ne/LC_MESSAGES/django"
po = polib.pofile(str(base.with_suffix(".po")), check_for_duplicates=True)
with base.with_suffix(".mo").open("rb") as f:
    messages = GNUTranslations(f)
keys = set()
for entry in po:
    if entry.obsolete:
        continue
    if not entry.translated() or messages.gettext(entry.msgid) != entry.msgstr:
        raise SystemExit(f"Missing or stale translation for {entry.msgid!r}")
    keys.add(entry.msgid)
labels = set()
for path in (root / "templates").glob("*.html"):
    labels.update(
        re.findall(r"""{%\s*label\s+["']([^"']+)["']\s*%}""", path.read_text())
    )
missing = labels - keys - {"RequestLeave"}
if missing:
    raise SystemExit(f"Missing static labels {sorted(missing)}")
print(f"Validated {len(keys)} translations and {len(labels)} literal labels")
