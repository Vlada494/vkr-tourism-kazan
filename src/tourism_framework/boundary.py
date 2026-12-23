"""Read polygon boundaries without editing the source file or requiring QGIS."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pyproj import CRS
from pyproj.exceptions import CRSError
from shapely import force_2d, get_coordinates
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import unary_union
from shapely.validation import explain_validity

from .errors import BoundaryError


@dataclass(frozen=True)
class Boundary:
    geometry: Polygon | MultiPolygon
    crs: CRS
    source: dict[str, Any] = field(default_factory=dict)


def checked_polygon(geometry: Any, label: str = "Граница") -> Polygon | MultiPolygon:
    if not isinstance(geometry, (Polygon, MultiPolygon)):
        raise BoundaryError(f"{label}: нужна Polygon или MultiPolygon.")
    geometry = force_2d(geometry)
    coordinates = get_coordinates(geometry)
    if (
        geometry.is_empty
        or not len(coordinates)
        or not all(math.isfinite(v) for xy in coordinates for v in xy)
    ):
        raise BoundaryError(f"{label}: пустая геометрия или нечисловые координаты.")
    if not geometry.is_valid:
        raise BoundaryError(f"{label}: невалидная геометрия — {explain_validity(geometry)}.")
    if geometry.area <= 0:
        raise BoundaryError(f"{label}: площадь должна быть положительной.")
    return geometry


def _read_geojson(path: Path, override: bool = False) -> tuple[list[Any], Any, str]:
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    kind = document.get("type")
    if kind == "FeatureCollection":
        raw = [feature.get("geometry") for feature in document.get("features", [])]
    elif kind == "Feature":
        raw = [document.get("geometry")]
    else:
        raw = [document]
    if not raw or any(geometry is None for geometry in raw):
        raise BoundaryError("GeoJSON не содержит полигонов либо содержит null-геометрию.")
    geometries = [shape(geometry) for geometry in raw]
    # RFC 7946: GeoJSON without an explicit CRS is longitude/latitude WGS 84.
    legacy_crs = document.get("crs")
    if legacy_crs and not override:
        if legacy_crs.get("type") != "name" or not legacy_crs.get("properties", {}).get("name"):
            raise BoundaryError("Неизвестное описание CRS GeoJSON; укажите input_crs явно.")
        detected = legacy_crs["properties"]["name"]
        origin = "GeoJSON crs member"
    else:
        detected = "EPSG:4326"
        origin = "GeoJSON RFC 7946 default"
    return geometries, detected, origin


def _read_vector(path: Path, layer: str | None) -> tuple[list[Any], Any, str]:
    try:
        import fiona
    except ImportError as error:
        raise BoundaryError("Для GPKG/SHP установите дополнение: pip install '.[io]'.") from error
    try:
        layers = fiona.listlayers(path)
        if layer is None and len(layers) != 1:
            raise BoundaryError(f"Укажите слой --layer. Доступные слои: {layers}")
        selected = layer or layers[0]
        if selected not in layers:
            raise BoundaryError(f"Слой {selected!r} не найден. Доступные слои: {layers}")
        with fiona.open(path, layer=selected) as collection:
            geometries = []
            for record in collection:
                if record["geometry"] is None:
                    raise BoundaryError("Найдена null-геометрия в слое границы.")
                geometries.append(shape(record["geometry"]))
            detected = collection.crs_wkt or collection.crs
        return geometries, detected, selected
    except fiona.errors.FionaError as error:
        raise BoundaryError(f"Не удалось прочитать векторный файл: {error}") from error


def load_boundary(
    path: str | Path,
    *,
    input_crs: str | int | CRS | None = None,
    layer: str | None = None,
) -> Boundary:
    """Load/dissolve polygons; invalid/null/non-polygon records fail explicitly.

    GeoJSON is supported by the core package. GPKG and Shapefile require the
    ``io`` extra. Source attributes do not become grid indicators.
    """
    path = Path(path)
    selected = None
    try:
        if not path.is_file():
            raise BoundaryError(f"Файл границы не найден: {path}")
        if path.suffix.lower() in {".json", ".geojson"}:
            if layer is not None:
                raise BoundaryError("Параметр layer не используется для GeoJSON.")
            geometries, detected, crs_origin = _read_geojson(path, input_crs is not None)
        else:
            geometries, detected, selected = _read_vector(path, layer)
            crs_origin = "vector layer metadata"
        if not geometries:
            raise BoundaryError("Слой границы пуст.")
        polygons = [checked_polygon(g, f"Объект {i + 1}") for i, g in enumerate(geometries)]
        merged = checked_polygon(unary_union(polygons))
        value = input_crs if input_crs is not None else detected
        if not value:
            raise BoundaryError("CRS отсутствует; задайте --input-crs.")
        crs = CRS.from_user_input(value)
        with path.open("rb") as source_file:
            digest = hashlib.file_digest(source_file, "sha256").hexdigest()
        return Boundary(
            merged,
            crs,
            {
                "filename": path.name,
                "sha256": digest,
                "layer": selected,
                "feature_count": len(polygons),
                "input_crs": crs.to_string(),
                "crs_origin": "explicit input_crs" if input_crs is not None else crs_origin,
                "z_ignored": any(g.has_z for g in geometries),
            },
        )
    except BoundaryError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError, CRSError) as error:
        raise BoundaryError(f"Не удалось прочитать границу: {error}") from error
