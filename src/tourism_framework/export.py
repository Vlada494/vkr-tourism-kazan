"""Transactional, non-overwriting GIS bundles and an offline map preview."""

from __future__ import annotations

import html
import json
import shutil
import tempfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import pyproj
import shapely
from pyproj import Transformer
from shapely import transform
from shapely.geometry import MultiPolygon, Polygon, mapping
from shapely.geometry.polygon import orient

from .errors import OutputError
from .grid import GRID_SCHEME, GridResult

FIELDS = {
    "hex_id": "str",
    "city_id": "str",
    "grid_id": "str",
    "grid_col": "int",
    "grid_row": "int",
    "size_m": "float",
    "area_full_m2": "float",
    "area_city_m2": "float",
    "share_city": "float",
    "edge_cell": "int",
    "center_e": "float",
    "center_n": "float",
    "center_in_city": "int",
}


def _oriented(geometry: Any) -> Any:
    if isinstance(geometry, Polygon):
        return orient(geometry, sign=1.0)
    if isinstance(geometry, MultiPolygon):
        return MultiPolygon([orient(part, sign=1.0) for part in geometry.geoms])
    return geometry


def _features(result: GridResult, layer: str):
    if layer == "boundary":
        boundary = result.boundary
        if isinstance(boundary, Polygon):
            boundary = MultiPolygon([boundary])
        yield boundary, {"city_id": result.spec.city_id, "city_name": result.spec.city_name}
    else:
        attribute = {"hex_full": "full", "hex_city": "city", "hex_centers": "center"}[layer]
        for cell in result.cells:
            yield getattr(cell, attribute), cell.properties


def _write_geojson(result: GridResult, folder: Path) -> None:
    project = Transformer.from_crs(result.crs, 4326, always_xy=True).transform
    for layer in ("boundary", "hex_full", "hex_city", "hex_centers"):
        features = [
            {
                "type": "Feature",
                "geometry": mapping(_oriented(transform(geometry, project, interleaved=False))),
                "properties": attributes,
            }
            for geometry, attributes in _features(result, layer)
        ]
        (folder / f"{layer}.geojson").write_text(
            json.dumps(
                {"type": "FeatureCollection", "features": features},
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )


def _write_gpkg(result: GridResult, folder: Path) -> None:
    import fiona

    for layer, geometry_type in (
        ("boundary", "MultiPolygon"),
        ("hex_full", "Polygon"),
        ("hex_city", "MultiPolygon"),
        ("hex_centers", "Point"),
    ):
        fields = {"city_id": "str", "city_name": "str"} if layer == "boundary" else FIELDS
        with fiona.open(
            folder / "grid.gpkg",
            mode="w",
            driver="GPKG",
            layer=layer,
            crs_wkt=result.crs.to_wkt(),
            schema={"geometry": geometry_type, "properties": fields},
            encoding="UTF-8",
            SPATIAL_INDEX="YES",
        ) as collection:
            collection.writerecords(
                {"geometry": mapping(geometry), "properties": attributes}
                for geometry, attributes in _features(result, layer)
            )


def _write_preview(result: GridResult, folder: Path) -> None:
    west, south, east, north = result.boundary.bounds
    margin = max(east - west, north - south) * 0.03

    # Shift to a small SVG coordinate range; north is at the top.
    def path(geometry):
        parts = [geometry] if isinstance(geometry, Polygon) else geometry.geoms
        commands = []
        for polygon in parts:
            for ring in (polygon.exterior, *polygon.interiors):
                points = [f"{x - west:.3f},{north - y:.3f}" for x, y in ring.coords]
                commands.append("M" + "L".join(points) + "Z")
        return " ".join(commands)

    width, height = east - west, north - south
    stroke = max(width, height) / 1800
    title = html.escape(
        f"{result.spec.city_name or result.spec.city_id}: {len(result.cells)} ячеек, {result.spec.cell_size_m:g} м"
    )
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-margin} {-margin} {width + 2 * margin} {height + 2 * margin}" width="900" height="900" role="img">',
        f"<title>{title}</title>",
        f'<rect x="{-margin}" y="{-margin}" width="{width + 2 * margin}" height="{height + 2 * margin}" fill="#faf8f1"/>',
        f'<g fill="#d8e8d9" stroke="#517564" stroke-width="{stroke}" fill-rule="evenodd">',
    ]
    lines.extend(f'<path d="{path(cell.city)}"/>' for cell in result.cells)
    lines.extend(
        [
            "</g>",
            f'<path d="{path(result.boundary)}" fill="none" stroke="#be552c" stroke-width="{stroke * 2}"/>',
            "</svg>",
        ]
    )
    (folder / "preview.svg").write_text("\n".join(lines), encoding="utf-8")


def export_grid(result: GridResult, output_dir: str | Path, *, format: str = "geojson") -> Path:
    """Write a new directory atomically. Existing paths are never overwritten.

    GeoJSON coordinates are WGS 84 (RFC 7946); GeoPackage coordinates are in
    ``result.crs``. Area/centre attributes always refer to the metric grid.
    """
    if format not in {"geojson", "gpkg", "both"}:
        raise OutputError("format должен быть geojson, gpkg или both.")
    destination = Path(output_dir).resolve()
    if destination.exists():
        raise OutputError(f"Папка результата уже существует: {destination}. Укажите новую папку.")
    if format in {"gpkg", "both"}:
        try:
            import fiona  # noqa: F401
        except ImportError as error:
            raise OutputError("Для GeoPackage установите: pip install '.[io]'.") from error
    scratch = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        scratch = Path(tempfile.mkdtemp(prefix=f".{destination.name}-", dir=destination.parent))
        if format in {"geojson", "both"}:
            _write_geojson(result, scratch)
        if format in {"gpkg", "both"}:
            _write_gpkg(result, scratch)
        _write_preview(result, scratch)
        try:
            package_version = version("urban-tourism-framework")
        except PackageNotFoundError:
            package_version = "0.1.0"
        manifest = {
            "schema_version": "1.0",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "package_version": package_version,
            "engines": {
                "shapely": shapely.__version__,
                "geos": shapely.geos_version_string,
                "pyproj": pyproj.__version__,
                "proj": pyproj.proj_version_str,
            },
            "source": result.source,
            "grid": result.summary,
            "parameters": {
                "scheme": GRID_SCHEME,
                "origin_e_m": result.spec.origin_e_m,
                "origin_n_m": result.spec.origin_n_m,
                "max_candidates": result.spec.max_candidates,
            },
            "target_crs_wkt": result.crs.to_wkt(),
            "validation": result.validation,
            "output": {
                "format": format,
                "geojson_crs": "EPSG:4326" if format != "gpkg" else None,
                "gpkg_crs": result.crs.to_string() if format != "geojson" else None,
                "area_and_center_attributes_crs": result.crs.to_string(),
                "files": sorted(p.name for p in scratch.iterdir()) + ["manifest.json"],
            },
        }
        (scratch / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8"
        )
        # A non-empty competing destination cannot be replaced by rename.
        if destination.exists():
            raise OutputError("Папка результата появилась во время расчета; запись отменена.")
        scratch.rename(destination)
        scratch = None
        return destination
    except OutputError:
        raise
    except Exception as error:
        raise OutputError(f"Не удалось записать результат: {error}") from error
    finally:
        if scratch is not None and scratch.exists():
            shutil.rmtree(scratch)
