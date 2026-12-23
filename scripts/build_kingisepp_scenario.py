"""Group the stored Kingisepp cells for application scenario 4A.

No route, project effect, or citywide territory ranking is inferred.
Run from any directory; only Python's standard library is needed.
"""
import json
from pathlib import Path


def build(features):
    groups = {"P_L_O": [], "P_O_without_L": [], "P_without_O": []}
    for feature in features:
        p = feature["properties"]
        if not p["P"]:
            continue
        if not p["in_framework"]:
            raise ValueError("This scenario covers existing framework cells only")
        if p["potential_roles"] != "Связующая ячейка исходного каркаса":
            raise ValueError("Review the changed basis of potential before grouping")
        if not p["O"]:
            group = "P_without_O"
        elif p["M"]:
            group = "P_L_O"
        else:
            group = "P_O_without_L"
        groups[group].append(p["map_no"])
    return {
        "scope": "Existing framework only; no external territory ranking",
        "source_cells": len(features),
        "groups": {key: sorted(value) for key, value in groups.items()},
        "counts": {key: len(value) for key, value in groups.items()},
        "local_code": "M in stored data corresponds to Л in the report",
        "limitations": [
            "O concerns a dated seasonal action; current applicability is unknown",
            "No measured pedestrian flows, new routes, or project effects",
            "Repeated local-place respondents must not be summed across cells",
        ],
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    data = root / "data/research/Кингисепп/cards.json"
    result = build(json.loads(data.read_text(encoding="utf-8"))["features"])
    destination = root / "validation/kingisepp_scenario.json"
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["counts"], ensure_ascii=False))
