"""Command-line interface; configuration paths are relative to the JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .boundary import load_boundary
from .errors import GridError
from .export import export_grid
from .grid import GridSpec, build_hex_grid

OPTIONS = {
    "boundary",
    "output",
    "city_id",
    "city_name",
    "cell_size_m",
    "target_crs",
    "input_crs",
    "layer",
    "origin_e_m",
    "origin_n_m",
    "max_candidates",
    "format",
}
DEFAULTS = {
    "city_name": "",
    "cell_size_m": 500.0,
    "target_crs": None,
    "input_crs": None,
    "layer": None,
    "origin_e_m": 0.0,
    "origin_n_m": 0.0,
    "max_candidates": 250_000,
    "format": "geojson",
}


def main(argv: list[str] | None = None) -> int:
    # Redirected streams on English Windows may use an ANSI code page.
    # Preserve that encoding while keeping Russian help/errors printable.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="Пространственные модули туристского каркаса")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)
    grid = commands.add_parser("grid", help="Создать гексагональную сетку по границе города")
    grid.add_argument(
        "--config", type=Path, help="JSON с параметрами; пути относительно этого файла"
    )
    grid.add_argument("--boundary", help="GeoJSON, GPKG или SHP с границей")
    grid.add_argument("--output", help="Новая папка результатов")
    grid.add_argument("--city-id", help="Латинский идентификатор города, например kazan")
    grid.add_argument("--city-name", help="Название для метаданных")
    grid.add_argument(
        "--cell-size",
        dest="cell_size_m",
        type=float,
        help="Между параллельными сторонами, м; по умолчанию 500",
    )
    grid.add_argument(
        "--crs", dest="target_crs", help="Целевая метрическая CRS; по умолчанию авто-UTM"
    )
    grid.add_argument(
        "--input-crs", help="Явная исходная CRS, если метаданные отсутствуют/ошибочны"
    )
    grid.add_argument("--layer", help="Слой границы внутри многослойного файла")
    grid.add_argument(
        "--origin-e", dest="origin_e_m", type=float, help="Сдвиг начала сетки по E, м"
    )
    grid.add_argument(
        "--origin-n", dest="origin_n_m", type=float, help="Сдвиг начала сетки по N, м"
    )
    grid.add_argument("--max-candidates", type=int, help="Лимит кандидатов; по умолчанию 250000")
    grid.add_argument("--format", choices=["geojson", "gpkg", "both"], help="По умолчанию geojson")
    args = parser.parse_args(argv)
    try:
        values = dict(DEFAULTS)
        if args.config:
            config = json.loads(args.config.read_text(encoding="utf-8-sig"))
            if not isinstance(config, dict):
                raise GridError("Конфигурация должна быть JSON-объектом.")
            unknown = set(config) - OPTIONS
            if unknown:
                raise GridError(f"Неизвестные параметры конфигурации: {sorted(unknown)}")
            for name in ("boundary", "output"):
                if name in config:
                    config[name] = str((args.config.resolve().parent / config[name]).resolve())
            values.update(config)
        values.update(
            {name: getattr(args, name) for name in OPTIONS if getattr(args, name) is not None}
        )
        for name in ("boundary", "output", "city_id"):
            if not values.get(name):
                raise GridError(
                    f"Нужен параметр {name}: задайте его в --config или командной строке."
                )
        # Fail before building if the destination already exists.
        if Path(values["output"]).exists():
            raise GridError("Папка результата уже существует; укажите новую папку --output.")
        spec = GridSpec(
            **{
                key: values[key]
                for key in (
                    "city_id",
                    "city_name",
                    "cell_size_m",
                    "target_crs",
                    "origin_e_m",
                    "origin_n_m",
                    "max_candidates",
                )
            }
        )
        boundary = load_boundary(
            values["boundary"], input_crs=values["input_crs"], layer=values["layer"]
        )
        result = build_hex_grid(boundary, spec)
        destination = export_grid(result, values["output"], format=values["format"])
        print(
            json.dumps({**result.summary, "output": str(destination)}, ensure_ascii=False, indent=2)
        )
        return 0
    except (GridError, OSError, ValueError, TypeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
