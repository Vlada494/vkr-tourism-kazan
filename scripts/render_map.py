"""Отрисовка сохранённых геоданных; не повторное тематическое кодирование."""

import argparse
import html
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely.geometry import box, shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/research"
COLORS = {
    "influence": "#72B7E5",
    "potential": "#6BCDB0",
    "local": "#F2C45E",
    "conflict": "#F39A91",
    "restriction": "#B3A5DE",
}
LABELS = {
    "influence": "Туристское использование и восприятие",
    "potential": "Зона потенциала",
    "local": "Значимые места горожан",
    "conflict": "Конфликты и затруднения",
    "restriction": "Зона ограничений",
}
KING = {"T": "influence", "P": "potential", "M": "local", "K": "conflict", "O": "restriction"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--city", choices=["Казань", "Кингисепп"], default="Казань")
    ap.add_argument("--version", choices=["20261210", "20261211"], default="20261211")
    ap.add_argument("--layers", default="all")
    ap.add_argument("--place")
    ap.add_argument("--hex-id")
    ap.add_argument("--bbox", nargs=4, type=float, metavar=("W", "S", "E", "N"))
    ap.add_argument("--width", type=int, default=2000)
    ap.add_argument("--out", type=Path, default=ROOT / "runs/map.png")
    args = ap.parse_args()
    layers = set(COLORS) | {"boundary"} if args.layers == "all" else set(args.layers.split(","))
    if layers - (set(COLORS) | {"boundary"}):
        ap.error("Неизвестный слой")
    if not 600 <= args.width <= 8000:
        ap.error("Ширина должна быть от 600 до 8000 пикселей")
    if args.out.suffix.lower() not in {".png", ".svg", ".pdf"}:
        ap.error("Поддерживаются PNG, SVG и PDF")
    is_kazan = args.city == "Казань"
    if not is_kazan and args.version != "20261211":
        ap.error("Для Кингисеппа доступен только сохранённый результат 11.12.2026")
    fs = load(
        DATA
        / ("Казань/cells_versions.geojson" if is_kazan else "Кингисепп/gis/Гексагоны_зоны.geojson")
    )
    boundary = load(
        DATA / ("Казань/boundary.geojson" if is_kazan else "Кингисепп/gis/Исходный_каркас.geojson")
    )
    if args.hex_id:
        fs = [f for f in fs if f["properties"]["hex_id"] == args.hex_id]
    if args.place:
        if not is_kazan:
            ap.error("Именованный поиск доступен только для Казани; используйте --hex-id")
        matches = [
            f
            for f in load(DATA / "Казань/places.geojson")
            if args.place.casefold().replace("ё", "е")
            in f["properties"]["name"].casefold().replace("ё", "е")
        ]
        if not matches:
            ap.error("Место не найдено")
        ids = {i for m in matches for i in m["properties"]["hexes"]}
        fs = [f for f in fs if f["properties"]["hex_id"] in ids]
    if not fs:
        ap.error("Пустой результат фильтра")
    if args.bbox:
        w, s, e, n = args.bbox
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            ap.error("Некорректная рамка W S E N")
    else:
        bounds = [shape(f["geometry"]).bounds for f in fs]
        w, s, e, n = (
            min(b[0] for b in bounds),
            min(b[1] for b in bounds),
            max(b[2] for b in bounds),
            max(b[3] for b in bounds),
        )
    clip = box(w, s, e, n)
    fs = [f for f in fs if shape(f["geometry"]).intersects(clip)]
    if not fs:
        ap.error("В указанной рамке нет выбранных ячеек")
    epsg = 32639 if is_kazan else 32635
    project = Transformer.from_crs(4326, epsg, always_xy=True).transform
    minx, miny, maxx, maxy = transform(project, clip).bounds
    pad = max(maxx - minx, maxy - miny) * 0.04
    minx -= pad
    miny -= pad
    maxx += pad
    maxy += pad
    width = args.width
    height = round(width * 0.76)
    top = 70
    bottom = height - 230
    scale = min((width - 100) / (maxx - minx), (bottom - top) / (maxy - miny))
    sx = (width - (maxx - minx) * scale) / 2

    def screen(x, y):
        return sx + (x - minx) * scale, bottom - (y - miny) * scale

    im = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(im)
    fontfile = next(
        (
            p
            for p in [
                Path("C:/Windows/Fonts/arial.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            ]
            if p.exists()
        ),
        None,
    )
    font = (
        ImageFont.truetype(str(fontfile), max(14, width // 85))
        if fontfile
        else ImageFont.load_default(size=max(14, width // 85))
    )
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><rect width="100%" height="100%" fill="white"/>'
    ]

    def paint(g, fill="none", stroke="#d7dee1", line_width=1):
        if g.is_empty:
            return
        if g.geom_type in {"MultiPolygon", "MultiLineString", "GeometryCollection"}:
            for part in g.geoms:
                paint(part, fill, stroke, line_width)
        elif g.geom_type == "Polygon":
            rings = [g.exterior, *g.interiors]
            paths = []
            for index, ring in enumerate(rings):
                pts = [screen(x, y) for x, y, *_ in ring.coords]
                paths.append("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z")
                if fill != "none":
                    draw.polygon(pts, fill=fill if index == 0 else "white")
                draw.line(pts, fill=stroke, width=line_width)
            svg.append(
                f'<path d="{" ".join(paths)}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="{line_width}"/>'
            )
        elif g.geom_type == "LineString":
            pts = [screen(x, y) for x, y, *_ in g.coords]
            if len(pts) > 1:
                draw.line(pts, fill=stroke, width=line_width)
                svg.append(
                    f'<polyline points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in pts)}" fill="none" stroke="{stroke}"/>'
                )

    def geometry(feature):
        return transform(project, shape(feature["geometry"]).intersection(clip))

    if is_kazan:
        for name, color in [("water.geojson", "#eef3f6"), ("roads_context.geojson", "none")]:
            for f in load(DATA / "Казань" / name):
                if shape(f["geometry"]).intersects(clip):
                    paint(geometry(f), color)
    counts = {z: 0 for z in COLORS}
    for f in fs:
        p = f["properties"]
        zones = (
            p["zones_" + args.version]
            if is_kazan
            else [name for key, name in KING.items() if p[key]]
        )
        zs = [z for z in COLORS if z in zones and z in layers]
        for z in zs:
            counts[z] += 1
        if not zs:
            continue
        g = geometry(f)
        if len(zs) == 1:
            paint(g, COLORS[zs[0]], "white")
        else:
            # Равные угловые секторы обозначают наличие признаков, а не доли людей.
            c = g.centroid
            radius = max(maxx - minx, maxy - miny) * 2
            for i, z in enumerate(zs):
                start = 2 * math.pi * i / len(zs)
                end = 2 * math.pi * (i + 1) / len(zs)
                arc = [
                    (
                        c.x + radius * math.cos(start + (end - start) * j / 40),
                        c.y + radius * math.sin(start + (end - start) * j / 40),
                    )
                    for j in range(41)
                ]
                from shapely.geometry import Polygon

                sector = Polygon([(c.x, c.y), *arc, (c.x, c.y)])
                paint(g.intersection(sector), COLORS[z], "white")
    if "boundary" in layers:
        for f in boundary:
            paint(geometry(f), stroke="#274d48", line_width=3)

    def text(x, y, t):
        draw.text((x, y), t, font=font, fill="black")
        svg.append(
            f'<text x="{x}" y="{y + font.size}" font-size="{font.size}" font-family="Arial,DejaVu Sans,sans-serif">{html.escape(t)}</text>'
        )

    text(35, 20, f"{args.city}. Диагностические признаки. {args.version}")
    y = height - 205
    for z in COLORS:
        if z in layers:
            draw.rectangle((35, y + 3, 60, y + 20), fill=COLORS[z])
            svg.append(f'<rect x="35" y="{y + 3}" width="25" height="17" fill="{COLORS[z]}"/>')
            text(75, y, LABELS[z] + f" — {counts[z]}")
            y += 28
    text(
        35, height - 40, "© OpenStreetMap contributors. Сектора — наличие признаков, не доли людей."
    )
    svg.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out.with_suffix(".png"))
    args.out.with_suffix(".svg").write_text("\n".join(svg), encoding="utf-8")
    if args.out.suffix == ".pdf":
        from reportlab.pdfgen.canvas import Canvas

        c = Canvas(str(args.out), pagesize=(width / 2, height / 2))
        c.drawImage(str(args.out.with_suffix(".png")), 0, 0, width / 2, height / 2)
        c.save()
    args.out.with_suffix(".json").write_text(
        json.dumps(
            {
                "city": args.city,
                "version": args.version,
                "epsg": epsg,
                "visible_cells": len(fs),
                "hex_ids": [f["properties"]["hex_id"] for f in fs],
                "zone_counts": counts,
                "limitations": "Сохранённая классификация; полная смысловая и полевая проверка не выполняется",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(args.out)


if __name__ == "__main__":
    main()
