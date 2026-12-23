import json
import os
import subprocess
import sys

import pytest
from pyproj import CRS
from shapely.geometry import shape

from tourism_framework import GridSpec, OutputError, build_hex_grid, export_grid, load_boundary


def test_geojson_export_and_manifest(boundary, tmp_path):
    result = build_hex_grid(boundary, GridSpec("city"))
    destination = export_grid(result, tmp_path / "output")
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["grid"]["hex_count"] == len(result.cells)
    assert manifest["output"]["geojson_crs"] == "EPSG:4326"
    assert manifest["validation"]["ids_unique"]
    assert (destination / "preview.svg").read_text(encoding="utf-8").count("<svg") == 1
    keys = []
    for layer in ("hex_full", "hex_city", "hex_centers"):
        data = json.loads((destination / f"{layer}.geojson").read_text(encoding="utf-8"))
        keys.append({f["properties"]["hex_id"] for f in data["features"]})
        for feature in data["features"]:
            west, south, east, north = shape(feature["geometry"]).bounds
            assert -180 <= west <= east <= 180
            assert -90 <= south <= north <= 90
    assert keys[0] == keys[1] == keys[2]
    with pytest.raises(OutputError, match="существует"):
        export_grid(result, destination)


def test_gpkg_roundtrip_and_multilayer_input(boundary, tmp_path):
    fiona = pytest.importorskip("fiona")
    result = build_hex_grid(boundary, GridSpec("city"))
    destination = export_grid(result, tmp_path / "gpkg", format="both")
    path = destination / "grid.gpkg"
    assert set(fiona.listlayers(path)) == {"boundary", "hex_full", "hex_city", "hex_centers"}
    for layer in ("hex_full", "hex_city", "hex_centers"):
        with fiona.open(path, layer=layer) as source:
            assert CRS(source.crs_wkt) == result.crs
            records = list(source)
            assert {r["properties"]["hex_id"] for r in records} == {
                c.properties["hex_id"] for c in result.cells
            }
            assert all(shape(r["geometry"]).is_valid for r in records)
    recovered = load_boundary(path, layer="boundary")
    assert recovered.geometry.symmetric_difference(result.boundary).area < 1e-4
    assert recovered.source["layer"] == "boundary"
    with pytest.raises(ValueError, match="слой"):
        load_boundary(path)


def test_failed_export_cleans_temporary_output(boundary, tmp_path, monkeypatch):
    import tourism_framework.export as module

    result = build_hex_grid(boundary, GridSpec("city"))

    def fail(*args):
        raise OSError("simulated write failure")

    monkeypatch.setattr(module, "_write_preview", fail)
    with pytest.raises(OutputError):
        export_grid(result, tmp_path / "failed")
    assert list(tmp_path.iterdir()) == []


def test_cli_config_relative_paths_and_override(geojson_path, tmp_path):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config = config_dir / "city.json"
    config.write_text(
        json.dumps(
            {
                "boundary": "../boundary.geojson",
                "output": "../run",
                "city_id": "demo",
                "cell_size_m": 500,
            }
        )
    )
    command = [
        sys.executable,
        "-m",
        "tourism_framework",
        "grid",
        "--config",
        str(config),
        "--cell-size",
        "250",
    ]
    run = subprocess.run(command, cwd=config_dir, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    manifest = json.loads((tmp_path / "run/manifest.json").read_text(encoding="utf-8"))
    assert manifest["grid"]["cell_size_m"] == 250
    repeated = subprocess.run(command, cwd=config_dir, capture_output=True, text=True)
    assert repeated.returncode == 2
    assert "Traceback" not in repeated.stderr


def test_cli_rejects_unknown_config_keys(geojson_path, tmp_path):
    config = tmp_path / "typo.json"
    config.write_text(
        json.dumps(
            {
                "boundary": str(geojson_path),
                "output": str(tmp_path / "no"),
                "city_id": "demo",
                "cel_size": 100,
            }
        )
    )
    run = subprocess.run(
        [sys.executable, "-m", "tourism_framework", "grid", "--config", str(config)],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 2
    assert not (tmp_path / "no").exists()


def test_console_entrypoint_help():
    run = subprocess.run(
        [sys.executable, "-m", "tourism_framework", "grid", "--help"],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONIOENCODING": "ascii"},
    )
    assert run.returncode == 0
    assert "--boundary" in run.stdout
