"""Regular, fixed-origin hexagons in a local projected CRS (metres)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any

from pyproj import CRS, Transformer
from shapely import prepared, transform
from shapely.errors import GEOSException
from shapely.geometry import GeometryCollection, MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from .boundary import Boundary, checked_polygon
from .errors import GridError

GRID_SCHEME = "flat-top-v1"


@dataclass(frozen=True)
class GridSpec:
    """Size is the distance between opposite parallel sides, not edge length."""

    city_id: str
    city_name: str = ""
    cell_size_m: float = 500.0
    target_crs: str | int | CRS | None = None
    origin_e_m: float = 0.0
    origin_n_m: float = 0.0
    max_candidates: int = 250_000

    def __post_init__(self) -> None:
        if not isinstance(self.city_id, str) or not re.fullmatch(
            r"[a-z][a-z0-9_-]{0,47}", self.city_id
        ):
            raise GridError(
                "city_id: используйте 1–48 символов a-z, 0-9, _ или -, начиная с буквы."
            )
        if not isinstance(self.city_name, str):
            raise GridError("city_name должен быть строкой.")
        for name in ("cell_size_m", "origin_e_m", "origin_n_m"):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise GridError(f"{name}: требуется конечное число.")
        if self.cell_size_m <= 0:
            raise GridError("cell_size_m должен быть больше нуля.")
        if (
            isinstance(self.max_candidates, bool)
            or not isinstance(self.max_candidates, int)
            or self.max_candidates < 1
        ):
            raise GridError("max_candidates должен быть положительным целым числом.")


@dataclass(frozen=True)
class HexCell:
    full: Polygon
    city: MultiPolygon
    center: Point
    properties: dict[str, Any]


@dataclass(frozen=True)
class GridResult:
    boundary: Polygon | MultiPolygon
    crs: CRS
    spec: GridSpec
    grid_id: str
    cells: tuple[HexCell, ...]
    source: dict[str, Any]
    validation: dict[str, Any]

    @property
    def summary(self) -> dict[str, Any]:
        size = self.spec.cell_size_m
        return {
            "city_id": self.spec.city_id,
            "city_name": self.spec.city_name,
            "grid_id": self.grid_id,
            "target_crs": self.crs.to_string(),
            "cell_size_m": size,
            "side_length_m": size / math.sqrt(3),
            "vertex_width_m": 2 * size / math.sqrt(3),
            "nominal_cell_area_m2": math.sqrt(3) * size**2 / 2,
            "boundary_area_km2": self.boundary.area / 1_000_000,
            "hex_count": len(self.cells),
            "boundary_hex_count": sum(c.properties["edge_cell"] for c in self.cells),
            "centers_outside_city": sum(1 - c.properties["center_in_city"] for c in self.cells),
        }


def _target_crs(boundary: Boundary, spec: GridSpec) -> CRS:
    if spec.target_crs is not None:
        try:
            crs = CRS.from_user_input(spec.target_crs)
        except Exception as error:
            raise GridError(f"Неизвестная целевая CRS: {spec.target_crs}") from error
    else:
        wgs = transform(
            boundary.geometry,
            Transformer.from_crs(boundary.crs, 4326, always_xy=True).transform,
            interleaved=False,
        )
        west, south, east, north = wgs.bounds
        if not all(math.isfinite(x) for x in (west, south, east, north)):
            raise GridError("Не удалось преобразовать границу в WGS 84.")
        if not (-180 <= west <= east <= 180 and -90 <= south <= north <= 90):
            raise GridError("Координаты не соответствуют исходной CRS; проверьте input_crs.")
        if south < -80 or north > 84 or east - west > 6 or north - south > 4 or south < 0 < north:
            raise GridError(
                "Авто-UTM предназначена для компактного города в одном полушарии между 80° ю.ш. и 84° с.ш. Для этой границы укажите target_crs явно."
            )
        lon = (west + east) / 2
        zone = min(60, max(1, int(math.floor((lon + 180) / 6)) + 1))
        crs = CRS.from_epsg((32600 if (south + north) / 2 >= 0 else 32700) + zone)
    if (
        not crs.is_projected
        or len(crs.axis_info) < 2
        or any(
            not math.isclose(axis.unit_conversion_factor, 1.0, abs_tol=1e-12)
            for axis in crs.axis_info[:2]
        )
    ):
        raise GridError("Нужна проекционная CRS с линейными единицами в метрах.")
    if crs.to_epsg() in {3857, 3395}:
        raise GridError(
            "Мировая проекция Меркатора не используется для этой метровой сетки; выберите локальную метрическую CRS."
        )
    return crs


def _polygon_parts(geometry: Any) -> list[Polygon]:
    if isinstance(geometry, Polygon):
        return [geometry] if geometry.area > 0 else []
    if isinstance(geometry, (MultiPolygon, GeometryCollection)):
        return [polygon for part in geometry.geoms for polygon in _polygon_parts(part)]
    return []


def build_hex_grid(boundary: Boundary, spec: GridSpec) -> GridResult:
    """Build full/clipped cells; holes/islands are preserved, point touches excluded.

    No network calls, QGIS imports, global CRS state, or city-specific paths.
    A fixed lattice makes IDs independent of the current boundary envelope.
    """
    source_geometry = checked_polygon(boundary.geometry)
    crs = _target_crs(boundary, spec)
    projected = checked_polygon(
        transform(
            source_geometry,
            Transformer.from_crs(boundary.crs, crs, always_xy=True).transform,
            interleaved=False,
        ),
        "Граница после перепроецирования",
    )
    size = spec.cell_size_m
    side = size / math.sqrt(3)
    pitch = math.sqrt(3) * size / 2
    west, south, east, north = projected.bounds
    ox, oy = spec.origin_e_m, spec.origin_n_m
    col_min = math.floor((west - ox - 2 * side) / pitch) - 1
    col_max = math.ceil((east - ox) / pitch) + 1
    row_floor = math.floor((south - oy - size / 2) / size) - 1
    row_ceil = math.ceil((north - oy + size) / size) + 1
    estimate = (col_max - col_min + 1) * (row_ceil - row_floor + 1)
    if estimate > spec.max_candidates:
        raise GridError(
            f"Охват требует около {estimate:,} кандидатов, лимит {spec.max_candidates:,}. Увеличьте ячейку, сократите охват или явно измените max_candidates."
        )
    definition = {
        "scheme": GRID_SCHEME,
        "crs": crs.to_string(),
        "size_m": float(size),
        "origin_e_m": float(ox),
        "origin_n_m": float(oy),
    }
    fingerprint = hashlib.sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()[:16]
    grid_id = f"{GRID_SCHEME}-{fingerprint}"
    prepared_boundary = prepared.prep(projected)
    cells = []
    for col in range(col_min, col_max + 1):
        x = ox + side + pitch * col
        shift = size / 2 * (col % 2)
        row_min = math.floor((south - oy - size / 2 + shift) / size) - 1
        row_max = math.ceil((north - oy + size / 2 + shift) / size) + 1
        for row in range(row_min, row_max + 1):
            y = oy + size * row - shift
            full = Polygon(
                [
                    (x - side, y),
                    (x - side / 2, y + size / 2),
                    (x + side / 2, y + size / 2),
                    (x + side, y),
                    (x + side / 2, y - size / 2),
                    (x - side / 2, y - size / 2),
                ]
            )
            if not prepared_boundary.intersects(full):
                continue
            try:
                clipped = full.intersection(projected)
            except GEOSException as error:
                raise GridError(f"Ошибка пересечения c{col}/r{row}: {error}") from error
            parts = _polygon_parts(clipped)
            if not parts:
                continue
            city = MultiPolygon(parts)
            if city.is_empty or not city.is_valid:
                raise GridError(f"Невалидная обрезанная ячейка c{col}/r{row}.")
            af, ac = full.area, city.area
            center = Point(x, y)
            attributes = {
                "hex_id": f"{spec.city_id}_{fingerprint}_c{col}_r{row}",
                "city_id": spec.city_id,
                "grid_id": grid_id,
                "grid_col": col,
                "grid_row": row,
                "size_m": float(size),
                "area_full_m2": af,
                "area_city_m2": ac,
                "share_city": max(0.0, min(1.0, ac / af)),
                "edge_cell": int(af - ac > 0.01),
                "center_e": x,
                "center_n": y,
                "center_in_city": int(projected.covers(center)),
            }
            cells.append(HexCell(full, city, center, attributes))
    if not cells:
        raise GridError("Не удалось получить ни одной ячейки положительной площади.")
    union = unary_union([cell.city for cell in cells])
    sum_area = sum(cell.city.area for cell in cells)
    tolerance = max(0.0001, projected.area * 1e-10)
    gap, outside = projected.difference(union).area, union.difference(projected).area
    overlap = abs(sum_area - union.area)
    if max(gap, outside, overlap) > tolerance:
        raise GridError(
            f"Проверка покрытия не пройдена: gap={gap}, outside={outside}, overlap={overlap} м²."
        )
    validation = {
        "geometries_valid": True,
        "ids_unique": len({cell.properties["hex_id"] for cell in cells}) == len(cells),
        "coverage_gap_m2": gap,
        "outside_area_m2": outside,
        "overlap_or_roundoff_m2": overlap,
        "tolerance_m2": tolerance,
        "candidate_budget_estimate": estimate,
    }
    return GridResult(
        projected, crs, spec, grid_id, tuple(cells), dict(boundary.source), validation
    )
