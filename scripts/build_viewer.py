"""Build the self-contained Leaflet viewer from packaged, sanitized data and assets."""

import gzip
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web/viewer"
html = (SRC / "index.html").read_text(encoding="utf-8")
for name in ["vendor/leaflet.css", "style.css"]:
    html = html.replace(
        f'<link rel="stylesheet" href="{name}">',
        "<style>" + (SRC / name).read_text(encoding="utf-8") + "</style>",
    )
with gzip.open(ROOT / "data/viewer/payload.json.gz", "rt", encoding="utf-8") as f:
    payload = f.read()
html = html.replace(
    '<script src="data.js"></script>',
    "<script>window.RESIDENT_ZONES=" + payload.replace("</", "<\\/") + ";</script>",
)
for name in ["vendor/leaflet.js", "app.js"]:
    html = html.replace(
        f'<script src="{name}"></script>',
        "<script>"
        + (SRC / name).read_text(encoding="utf-8").replace("</script", "<\\/script")
        + "</script>",
    )
(ROOT / "docs/map.html").write_text(html, encoding="utf-8")
print("Built docs/map.html with local libraries, data, and three cached raster mosaics")
