import json
from pathlib import Path

import pytest
from pyproj import CRS
from shapely.geometry import box, mapping

from tourism_framework.boundary import Boundary


@pytest.fixture
def boundary():
    return Boundary(box(500000, 6000000, 502000, 6001500), CRS.from_epsg(32639))


@pytest.fixture
def project_root():
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def geojson_path(tmp_path):
    path = tmp_path / "boundary.geojson"
    path.write_text(
        json.dumps(
            {"type": "Feature", "geometry": mapping(box(49, 55.7, 49.02, 55.72)), "properties": {}}
        ),
        encoding="utf-8",
    )
    return path
