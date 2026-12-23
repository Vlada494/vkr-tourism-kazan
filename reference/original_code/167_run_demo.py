"""Run from any working directory after installing the package; writes to a new folder."""

import tempfile
from pathlib import Path

from tourism_framework import GridSpec, build_hex_grid, export_grid, load_boundary

root = Path(__file__).resolve().parents[1]
destination = Path(tempfile.mkdtemp(prefix="tourism-framework-")) / "kazan_500"
boundary = load_boundary(root / "data/examples/kazan_boundary.geojson")
result = build_hex_grid(boundary, GridSpec(city_id="kazan", city_name="Казань"))
export_grid(result, destination, format="geojson")
print(result.summary)
print(f"Результат: {destination}")
