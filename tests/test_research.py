import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_saved_research_totals_and_geometry():
    spec = importlib.util.spec_from_file_location("summary", ROOT / "scripts/rebuild_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.calculate()
    k = result["kazan"]
    assert (k["cells"], k["inside"], k["outside"]) == (925, 352, 573)
    assert k["versions"]["20261211"]["all"] == {
        "influence": 325,
        "potential": 174,
        "local": 240,
        "conflict": 56,
        "restriction": 15,
        "any": 550,
        "none": 375,
    }
    assert k["versions"]["20261210"]["all"]["conflict"] == 100
    assert k["tourism_local_overlap"] == {"all": 196, "inside": 180, "outside": 16}
    assert k["boundary_symmetric_difference_m2"] < 0.01
    assert k["frame_components"] == 19
    assert result["kingisepp"]["zones"] == {"T": 18, "P": 8, "M": 20, "K": 0, "O": 17}


def test_renderer_old_version_all_layers(tmp_path):
    out = tmp_path / "old.png"
    run = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/render_map.py"),
            "--version",
            "20261210",
            "--width",
            "600",
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    report = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert report["zone_counts"]["conflict"] == 100
    assert out.stat().st_size > 10000


def test_renderer_kingisepp_filters_and_errors(tmp_path):
    out = tmp_path / "king.png"
    run = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/render_map.py"),
            "--city",
            "Кингисепп",
            "--hex-id",
            "KGS250_C2723_R26335",
            "--layers",
            "local,boundary",
            "--width",
            "600",
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    report = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert report["visible_cells"] == 1 and report["zone_counts"]["local"] == 1
    assert report["zone_counts"]["influence"] == 0
    bad = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/render_map.py"),
            "--layers",
            "typo",
            "--out",
            str(tmp_path / "bad.png"),
        ],
        capture_output=True,
        text=True,
    )
    assert bad.returncode != 0 and not (tmp_path / "bad.png").exists()
