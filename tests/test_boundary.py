import json

import pytest
from shapely.geometry import Polygon, box, mapping

from tourism_framework import BoundaryError, load_boundary


def test_geojson_default_crs_hash_and_no_source_changes(geojson_path):
    before = geojson_path.read_bytes()
    boundary = load_boundary(geojson_path)
    assert boundary.crs.to_epsg() == 4326
    assert len(boundary.source["sha256"]) == 64
    assert boundary.source["filename"] == geojson_path.name
    assert boundary.source["feature_count"] == 1
    assert geojson_path.read_bytes() == before


def test_explicit_crs_overrides_invalid_legacy_member(geojson_path):
    document = json.loads(geojson_path.read_text())
    document["crs"] = {"type": "unsupported"}
    geojson_path.write_text(json.dumps(document))
    with pytest.raises(BoundaryError):
        load_boundary(geojson_path)
    assert load_boundary(geojson_path, input_crs="EPSG:4326").crs.to_epsg() == 4326


def test_multiple_features_are_dissolved(tmp_path):
    path = tmp_path / "two.geojson"
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {"type": "Feature", "properties": {}, "geometry": mapping(g)}
                    for g in (box(0, 0, 2, 2), box(1, 0, 3, 2))
                ],
            }
        )
    )
    boundary = load_boundary(path)
    assert boundary.geometry.area == 6
    assert boundary.source["feature_count"] == 2


@pytest.mark.parametrize(
    "geometry",
    [
        None,
        {"type": "Point", "coordinates": [49, 55]},
        mapping(Polygon([(0, 0), (1, 1), (0, 1), (1, 0), (0, 0)])),
    ],
)
def test_rejects_bad_geometry(tmp_path, geometry):
    path = tmp_path / "bad.geojson"
    path.write_text(json.dumps({"type": "Feature", "geometry": geometry, "properties": {}}))
    with pytest.raises(BoundaryError):
        load_boundary(path)


def test_missing_file_and_empty_geojson(tmp_path):
    with pytest.raises(BoundaryError):
        load_boundary(tmp_path / "absent.geojson")
    path = tmp_path / "empty.geojson"
    path.write_text('{"type":"FeatureCollection","features":[]}')
    with pytest.raises(BoundaryError):
        load_boundary(path)


def test_reject_invalid_input_crs(geojson_path):
    with pytest.raises(BoundaryError):
        load_boundary(geojson_path, input_crs="invalid")


def test_shapefile_input_and_corrupt_vector(tmp_path):
    fiona = pytest.importorskip("fiona")
    path = tmp_path / "mask.shp"
    with fiona.open(
        path,
        mode="w",
        driver="ESRI Shapefile",
        crs="EPSG:32639",
        schema={"geometry": "Polygon", "properties": {"name": "str"}},
    ) as output:
        output.write(
            {
                "geometry": mapping(box(500000, 6000000, 501000, 6001000)),
                "properties": {"name": "test"},
            }
        )
    boundary = load_boundary(path)
    assert boundary.crs.to_epsg() == 32639
    assert boundary.geometry.area == pytest.approx(1_000_000)
    broken = tmp_path / "broken.gpkg"
    broken.write_text("this is not a GeoPackage")
    with pytest.raises(BoundaryError):
        load_boundary(broken)
