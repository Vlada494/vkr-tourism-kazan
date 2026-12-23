"""Пересчёт сводок по сохранённой классификации, без повторного кодирования анкет."""

import argparse
import json
from collections import Counter
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform, unary_union

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/research"
ZONES = ("influence", "potential", "local", "conflict", "restriction")


def calculate():
    features = json.loads((DATA / "Казань/cells_versions.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    ids = [f["properties"]["hex_id"] for f in features]
    if len(set(ids)) != len(ids):
        raise ValueError("Повторяющиеся идентификаторы ячеек")
    invalid = [f["properties"]["hex_id"] for f in features if not shape(f["geometry"]).is_valid]
    if invalid:
        raise ValueError(f"Некорректная геометрия: {invalid}")
    groups = {
        "inside": [f for f in features if f["properties"]["in_framework"]],
        "outside": [f for f in features if not f["properties"]["in_framework"]],
    }
    versions = {}
    for version in ("20261210", "20261211"):
        key = "zones_" + version
        counts = {}
        for name, fs in {"all": features, **groups}.items():
            counter = Counter(z for f in fs for z in f["properties"][key])
            counts[name] = {z: counter[z] for z in ZONES}
            counts[name]["any"] = sum(bool(f["properties"][key]) for f in fs)
            counts[name]["none"] = sum(not f["properties"][key] for f in fs)
        versions[version] = counts
    projected = Transformer.from_crs(4326, 32639, always_xy=True).transform
    union = unary_union([transform(projected, shape(f["geometry"])) for f in groups["inside"]])
    boundary_fs = json.loads((DATA / "Казань/boundary.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    boundary = unary_union([transform(projected, shape(f["geometry"])) for f in boundary_fs])
    overlaps = {}
    for name, fs in {"all": features, **groups}.items():
        overlaps[name] = sum(
            {"influence", "local"}.issubset(f["properties"]["zones_20261211"]) for f in fs
        )
    king = json.loads((DATA / "Кингисепп/gis/Гексагоны_зоны.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    return {
        "scope": "Сводки сохранённых признаков; первичная смысловая разметка не пересоздаётся",
        "kazan": {
            "cells": len(features),
            "inside": len(groups["inside"]),
            "outside": len(groups["outside"]),
            "versions": versions,
            "tourism_local_overlap": overlaps,
            "frame_area_m2": union.area,
            "frame_components": len(union.geoms) if hasattr(union, "geoms") else 1,
            "boundary_symmetric_difference_m2": union.symmetric_difference(boundary).area,
        },
        "kingisepp": {
            "cells": len(king),
            "zones": {z: sum(bool(f["properties"][z]) for f in king) for z in "TPMKO"},
            "tourism_local_overlap": sum(
                bool(f["properties"]["T"] and f["properties"]["M"]) for f in king
            ),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runs/summary.json")
    args = parser.parse_args()
    result = calculate()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
