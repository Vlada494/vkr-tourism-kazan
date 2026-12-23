import math

import pytest
from pyproj import CRS
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.ops import unary_union

from tourism_framework import GridError, GridSpec, build_hex_grid, load_boundary
from tourism_framework.boundary import Boundary


def test_regular_geometry_and_exact_coverage(boundary):
    result = build_hex_grid(boundary, GridSpec("test", cell_size_m=500))
    expected = math.sqrt(3) * 500**2 / 2
    for cell in result.cells:
        vertices = list(cell.full.exterior.coords)
        assert len(vertices) == 7
        edges = [math.dist(a, b) for a, b in zip(vertices[:-1], vertices[1:], strict=True)]
        assert edges == pytest.approx([500 / math.sqrt(3)] * 6, abs=1e-8)
        assert cell.full.area == pytest.approx(expected, abs=1e-5)
        assert cell.city.area > 0
        assert cell.full.covers(cell.center)
        assert cell.city.is_valid
    union = unary_union([c.city for c in result.cells])
    assert union.symmetric_difference(boundary.geometry).area < 1e-4
    assert sum(c.city.area for c in result.cells) - union.area < 1e-4
    assert result.validation["ids_unique"]


def test_holes_islands_and_disconnected_clip():
    first = Polygon(
        [(500000, 6000000), (501000, 6000000), (501000, 6001000), (500000, 6001000)],
        holes=[[(500200, 6000200), (500800, 6000200), (500800, 6000800), (500200, 6000800)]],
    )
    island = box(502000, 6000000, 502050, 6000050)
    boundary = Boundary(MultiPolygon([first, island]), CRS.from_epsg(32639))
    result = build_hex_grid(boundary, GridSpec("islands", cell_size_m=500))
    union = unary_union([c.city for c in result.cells])
    assert union.symmetric_difference(boundary.geometry).area < 1e-4
    assert union.intersection(box(500300, 6000300, 500700, 6000700)).area == 0
    assert union.intersection(island).area == pytest.approx(island.area)


def test_ids_stable_when_boundary_grows(boundary):
    spec = GridSpec("test")
    small = build_hex_grid(boundary, spec)
    large = build_hex_grid(Boundary(boundary.geometry.buffer(1000), boundary.crs), spec)
    small_ids = {c.properties["hex_id"] for c in small.cells}
    large_ids = {c.properties["hex_id"] for c in large.cells}
    assert small_ids < large_ids
    assert small.grid_id == large.grid_id
    assert small.grid_id == build_hex_grid(boundary, GridSpec("other")).grid_id


@pytest.mark.parametrize(
    "change",
    [{"cell_size_m": 250}, {"origin_e_m": 1}, {"origin_n_m": 1}, {"target_crs": "EPSG:32638"}],
)
def test_changed_grid_definition_changes_id(boundary, change):
    assert (
        build_hex_grid(boundary, GridSpec("test")).grid_id
        != build_hex_grid(boundary, GridSpec("test", **change)).grid_id
    )


@pytest.mark.parametrize("latitude,epsg", [(55.7, 32639), (-33.9, 32739)])
def test_auto_utm_in_both_hemispheres(latitude, epsg):
    boundary = Boundary(box(49, latitude, 49.02, latitude + 0.02), CRS.from_epsg(4326))
    assert build_hex_grid(boundary, GridSpec("city")).crs.to_epsg() == epsg


@pytest.mark.parametrize(
    "geometry",
    [
        box(49, 84.1, 49.01, 84.2),
        box(10, 40, 20, 40.1),
        box(49, -0.01, 49.01, 0.01),
        box(181, 55, 182, 56),
    ],
)
def test_auto_utm_rejects_unsuitable_extent(geometry):
    with pytest.raises(GridError):
        build_hex_grid(Boundary(geometry, CRS.from_epsg(4326)), GridSpec("city"))


@pytest.mark.parametrize("crs", ["EPSG:4326", "EPSG:3857", "EPSG:3395", "EPSG:2263", "not-a-crs"])
def test_rejects_nonmetric_or_unsuitable_crs(boundary, crs):
    with pytest.raises(GridError):
        build_hex_grid(boundary, GridSpec("city", target_crs=crs))


@pytest.mark.parametrize("size", [0, -10, float("inf"), float("nan"), True, "500"])
def test_size_validation(size):
    with pytest.raises(GridError):
        GridSpec("city", cell_size_m=size)


def test_budget_guard(boundary):
    with pytest.raises(GridError, match="лимит"):
        build_hex_grid(boundary, GridSpec("city", cell_size_m=1, max_candidates=100))


@pytest.mark.parametrize("city,epsg,count", [("kazan", 32639, 3018), ("kingisepp", 32635, None)])
def test_real_city_examples(project_root, city, epsg, count):
    boundary = load_boundary(project_root / f"data/examples/{city}_boundary.geojson")
    result = build_hex_grid(boundary, GridSpec(city))
    assert result.crs.to_epsg() == epsg
    assert result.validation["coverage_gap_m2"] <= result.validation["tolerance_m2"]
    assert len(result.cells) > 1
    if count:
        assert len(result.cells) == count
