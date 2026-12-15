"""Refresh both static fallbacks from the same snapshot used by the browser."""
from datetime import date
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def pages():
    stats = json.loads((ROOT / "assets/data/scholar.json").read_text(encoding="utf-8"))
    updated = date.fromisoformat(stats["updated"]).isoformat()
    values = {"cites": stats["citations"], "h": stats["h_index"], "i10": stats["i10_index"]}
    if not all(type(v) is int and v >= 0 for v in values.values()):
        raise ValueError("Invalid Scholar metrics")
    for path in ["index.html", "publications/index.html"]:
        html = (ROOT / path).read_text(encoding="utf-8")
        for key, value in values.items():
            html, count = re.subn(rf'(?<=id="stat-{key}">)\d+(?=</strong>)', str(value), html)
            if count != 1:
                raise ValueError(f"{path}: expected one stat-{key}")
        if path == "index.html":
            pattern, note = r'(?<=id="stats-note">)[^<]*(?=</p>)', f"Scholar metrics updated · {updated}"
        else:
            pattern, note = r'(?<=id="stats-note">Updated: <strong>)[^<]+', updated
        html, count = re.subn(pattern, note, html)
        if count != 1:
            raise ValueError(f"{path}: missing date")
        yield path, html


if __name__ == "__main__":
    for path, html in dict(pages()).items():
        file = ROOT / path
        if html != file.read_text(encoding="utf-8"):
            if "--check" in sys.argv:
                sys.exit(f"Stale metrics in {path}")
            file.write_text(html, encoding="utf-8", newline="\n")
