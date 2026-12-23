# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 2.
# ТРИ ПРОСТРАНСТВЕННЫХ УРОВНЯ
# ОФИЦИАЛЬНОГО ТУРИСТСКОГО КАРКАСА КАЗАНИ
#
# Уровень 1 — центральное туристское ядро
# Уровень 2 — тематические расширения центрального ядра
# Уровень 3 — периферийные и природно-активные направления
#
# Карта оформлена в той же палитре, что и карта 1.
# ============================================================

from pathlib import Path
import csv
import json
import urllib.parse
import urllib.request

from qgis.core import (
    Qgis,
    QgsProject,
    QgsVectorLayer,
    QgsRasterLayer,
    QgsCoordinateReferenceSystem,
    QgsField,
    QgsFeature,
    QgsPointXY,
    QgsGeometry,
    QgsMarkerSymbol,
    QgsFillSymbol,
    QgsSingleSymbolRenderer,
    QgsCategorizedSymbolRenderer,
    QgsRendererCategory,
    QgsPrintLayout,
    QgsLayoutItemPage,
    QgsLayoutItemMap,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutExporter,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsUnitTypes,
    QgsPalLayerSettings,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsVectorLayerSimpleLabeling,
    QgsLegendStyle
)

from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont

import processing


# ============================================================
# 1. НАСТРОЙКИ
# ============================================================

BASE_DIR = Path(r"C:\GIS\Kazan_map_2_three_levels")
BASE_DIR.mkdir(parents=True, exist_ok=True)

TARGET_CRS = QgsCoordinateReferenceSystem("EPSG:32639")

OBJECTS_CSV = BASE_DIR / "three_levels_objects.csv"

OUT_PNG = str(BASE_DIR / "map_2_three_levels_official_framework.png")
OUT_PDF = str(BASE_DIR / "map_2_three_levels_official_framework.pdf")

OUT_NORMALIZED_CSV = BASE_DIR / "three_levels_objects_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"
DOWNLOAD_BOUNDARY_IF_MISSING = True

BOUNDARY_SEARCH_QUERIES = [
    "Казань, Республика Татарстан, Россия",
    "Kazan, Tatarstan, Russia"
]

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

USER_AGENT = (
    "Mozilla/5.0 VKR-Kazan-QGIS-Three-Levels-Map/1.0 "
    "(student research)"
)

# Если нужна подложка — можно поставить True.
# Но для единой цветовой гаммы лучше False.
USE_BASEMAP = False

# Минимальное число объектов на уровне, которые будут подписываться.
LABEL_ALL_OBJECTS = True


# ============================================================
# 2. ПАЛИТРА
# ============================================================

PALETTE = {
    "terracotta": "164,82,55",
    "olive": "107,111,61",
    "mustard": "197,143,58",
    "burnt_orange": "166,72,31",
    "teal": "28,78,80",
    "camel": "178,125,57",
    "chocolate": "57,30,20",
    "warm_beige": "221,190,134",
    "paper": "247,240,222",
}

MAP_BACKGROUND = PALETTE["paper"]
TEXT_COLOR = PALETTE["chocolate"]
BOUNDARY_COLOR = PALETTE["chocolate"]

LEVEL_COLORS = {
    "Уровень 1. Центральное туристское ядро": PALETTE["terracotta"],
    "Уровень 2. Тематические расширения центрального ядра": PALETTE["mustard"],
    "Уровень 3. Периферийные и природно-активные направления": PALETTE["teal"],
}

LEVEL_ORDER = [
    "Уровень 1. Центральное туристское ядро",
    "Уровень 2. Тематические расширения центрального ядра",
    "Уровень 3. Периферийные и природно-активные направления",
]


# ============================================================
# 3. ИСХОДНЫЕ ДАННЫЕ
# ============================================================

SAMPLE_OBJECTS = [
    # name, lon, lat, level_name, short_group, radius_m

    # -------------------------
    # УРОВЕНЬ 1
    # -------------------------
    {
        "name": "Казанский Кремль",
        "lon": 49.1064,
        "lat": 55.7985,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "историческое ядро",
        "radius_m": 700
    },
    {
        "name": "Мечеть Кул-Шариф",
        "lon": 49.1052,
        "lat": 55.7980,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "историческое ядро",
        "radius_m": 650
    },
    {
        "name": "Улица Баумана",
        "lon": 49.1160,
        "lat": 55.7895,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "пешеходный центр",
        "radius_m": 700
    },
    {
        "name": "Кремлёвская набережная",
        "lon": 49.1110,
        "lat": 55.8033,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "центральная набережная",
        "radius_m": 700
    },
    {
        "name": "Старо-Татарская слобода",
        "lon": 49.1158,
        "lat": 55.7808,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "историко-культурный район",
        "radius_m": 800
    },
    {
        "name": "Озеро Кабан",
        "lon": 49.1195,
        "lat": 55.7758,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "городское прогулочное ядро",
        "radius_m": 800
    },
    {
        "name": "Театр Камала",
        "lon": 49.1185,
        "lat": 55.7830,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "культурное ядро",
        "radius_m": 650
    },
    {
        "name": "Национальная библиотека",
        "lon": 49.1330,
        "lat": 55.7975,
        "level_name": "Уровень 1. Центральное туристское ядро",
        "short_group": "современное центральное ядро",
        "radius_m": 700
    },

    # -------------------------
    # УРОВЕНЬ 2
    # -------------------------
    {
        "name": "Центр семьи «Казан»",
        "lon": 49.1065,
        "lat": 55.8128,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "панорамно-семейный сценарий",
        "radius_m": 750
    },
    {
        "name": "Дворец земледельцев",
        "lon": 49.1116,
        "lat": 55.8007,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "историко-видовой сценарий",
        "radius_m": 650
    },
    {
        "name": "Туган Авылым",
        "lon": 49.1343,
        "lat": 55.7792,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "татарская культура",
        "radius_m": 700
    },
    {
        "name": "Музей чак-чака",
        "lon": 49.1145,
        "lat": 55.7793,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "гастрономия",
        "radius_m": 600
    },
    {
        "name": "Дом чая",
        "lon": 49.1160,
        "lat": 55.7880,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "гастрономия",
        "radius_m": 550
    },
    {
        "name": "Театр кукол «Экият»",
        "lon": 49.1366,
        "lat": 55.7790,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "семейный маршрут",
        "radius_m": 700
    },
    {
        "name": "Петропавловский собор",
        "lon": 49.1151,
        "lat": 55.7929,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "религиозный маршрут",
        "radius_m": 600
    },
    {
        "name": "Богоявленский собор",
        "lon": 49.1175,
        "lat": 55.7895,
        "level_name": "Уровень 2. Тематические расширения центрального ядра",
        "short_group": "религиозный маршрут",
        "radius_m": 600
    },

    # -------------------------
    # УРОВЕНЬ 3
    # -------------------------
    {
        "name": "Ак Барс Арена",
        "lon": 49.1601,
        "lat": 55.8215,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "спортивное направление",
        "radius_m": 900
    },
    {
        "name": "Аквапарк «Ривьера»",
        "lon": 49.1330,
        "lat": 55.8153,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "семейно-развлекательное направление",
        "radius_m": 850
    },
    {
        "name": "Горкинско-Ометьевский лес",
        "lon": 49.1760,
        "lat": 55.7585,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "зелёное направление",
        "radius_m": 1200
    },
    {
        "name": "Парк Горького",
        "lon": 49.1490,
        "lat": 55.7987,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "рекреационное направление",
        "radius_m": 900
    },
    {
        "name": "Урам",
        "lon": 49.1495,
        "lat": 55.8030,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "активный отдых",
        "radius_m": 850
    },
    {
        "name": "Колесо обозрения «Вокруг света»",
        "lon": 49.1325,
        "lat": 55.8167,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "панорамное направление",
        "radius_m": 800
    },
    {
        "name": "Казанский ипподром",
        "lon": 49.1895,
        "lat": 55.7755,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "специальный маршрут",
        "radius_m": 1000
    },
    {
        "name": "Казань Экспо",
        "lon": 49.2780,
        "lat": 55.6065,
        "level_name": "Уровень 3. Периферийные и природно-активные направления",
        "short_group": "периферийное специальное направление",
        "radius_m": 1300
    },
]


# ============================================================
# 4. ЗАПИСЬ ПРИМЕРНОГО CSV
# ============================================================

def write_csv_if_missing(path, rows, fieldnames):
    if path.exists():
        print(f"Используется существующий CSV: {path}")
        return

    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Создан пример CSV: {path}")


write_csv_if_missing(
    OBJECTS_CSV,
    SAMPLE_OBJECTS,
    ["name", "lon", "lat", "level_name", "short_group", "radius_m"]
)


# ============================================================
# 5. СЛУЖЕБНЫЕ ФУНКЦИИ
# ============================================================

def qcolor(rgb_string, alpha=None):
    parts = [int(p.strip()) for p in str(rgb_string).split(",")[:3]]

    if alpha is None:
        return QColor(parts[0], parts[1], parts[2])

    return QColor(parts[0], parts[1], parts[2], int(alpha))


def with_alpha(rgb_string, alpha):
    parts = [p.strip() for p in str(rgb_string).split(",")]

    if len(parts) >= 3:
        return f"{parts[0]},{parts[1]},{parts[2]},{alpha}"

    return rgb_string


def marker_without_outline(size, color):
    return QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": color,
        "outline_color": "0,0,0,0",
        "outline_width": "0",
        "outline_style": "no",
        "size": str(size)
    })


def set_label_placement_over_point(label_settings):
    try:
        label_settings.placement = Qgis.LabelPlacement.OverPoint
        return
    except Exception:
        pass

    try:
        label_settings.placement = QgsPalLayerSettings.OverPoint
        return
    except Exception:
        pass


def set_page_a3_landscape(page):
    try:
        page.setPageSize("A3", Qgis.PageOrientation.Landscape)
        return
    except Exception:
        pass

    try:
        page.setPageSize("A3", QgsLayoutItemPage.Landscape)
        return
    except Exception:
        pass

    try:
        page.setPageSize("A3", QgsLayoutItemPage.Orientation.Landscape)
        return
    except Exception:
        pass

    page.attemptResize(QgsLayoutSize(420, 297, QgsUnitTypes.LayoutMillimeters))


def set_scalebar_units_km(scalebar):
    try:
        scalebar.setUnits(Qgis.DistanceUnit.Kilometers)
        return
    except Exception:
        pass

    try:
        scalebar.setUnits(QgsUnitTypes.DistanceKilometers)
        return
    except Exception:
        pass


def set_layout_label_color(label, color_string):
    try:
        label.setFontColor(qcolor(color_string))
    except Exception:
        pass


def add_page_background(layout):
    page_bg = QgsLayoutItemShape(layout)
    page_bg.setShapeType(QgsLayoutItemShape.Rectangle)

    bg_symbol = QgsFillSymbol.createSimple({
        "color": MAP_BACKGROUND,
        "outline_color": MAP_BACKGROUND,
        "outline_width": "0"
    })

    page_bg.setSymbol(bg_symbol)
    layout.addLayoutItem(page_bg)

    page_bg.attemptMove(
        QgsLayoutPoint(0, 0, QgsUnitTypes.LayoutMillimeters)
    )

    page_bg.attemptResize(
        QgsLayoutSize(420, 297, QgsUnitTypes.LayoutMillimeters)
    )

    try:
        page_bg.sendToBack()
    except Exception:
        pass


def style_legend_palette(legend):
    try:
        legend.setBackgroundEnabled(False)
    except Exception:
        pass

    try:
        legend.setFrameEnabled(False)
    except Exception:
        pass

    try:
        legend.setFontColor(qcolor(TEXT_COLOR))
    except Exception:
        pass

    try:
        title_format = QgsTextFormat()
        title_format.setFont(QFont("Georgia", 10, QFont.Bold))
        title_format.setSize(10)
        title_format.setColor(qcolor(TEXT_COLOR))

        label_format = QgsTextFormat()
        label_format.setFont(QFont("Arial", 8))
        label_format.setSize(8)
        label_format.setColor(qcolor(TEXT_COLOR))

        legend.rstyle(QgsLegendStyle.Title).setTextFormat(title_format)
        legend.rstyle(QgsLegendStyle.Group).setTextFormat(label_format)
        legend.rstyle(QgsLegendStyle.Subgroup).setTextFormat(label_format)
        legend.rstyle(QgsLegendStyle.SymbolLabel).setTextFormat(label_format)
    except Exception:
        pass


def read_csv_rows(path):
    encodings = ["utf-8-sig", "utf-8", "cp1251"]

    for enc in encodings:
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                sample = f.read(4096)
                f.seek(0)

                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
                except Exception:
                    dialect = csv.excel
                    dialect.delimiter = ";"

                reader = csv.DictReader(f, dialect=dialect)
                rows = list(reader)

            if rows:
                return rows

        except Exception:
            continue

    raise RuntimeError(f"Не удалось прочитать CSV: {path}")


def parse_number(value, default=None):
    try:
        if value is None:
            return default

        text = str(value).replace(",", ".").replace(" ", "").strip()

        if text == "":
            return default

        return float(text)

    except Exception:
        return default


# ============================================================
# 6. ГРАНИЦА КАЗАНИ
# ============================================================

def download_kazan_boundary_geojson(out_file, search_queries):
    for query in search_queries:
        try:
            params = {
                "q": query,
                "format": "geojson",
                "polygon_geojson": 1,
                "limit": 10,
                "addressdetails": 1
            }

            url = (
                "https://nominatim.openstreetmap.org/search?"
                + urllib.parse.urlencode(params)
            )

            request = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT}
            )

            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))

            candidates = []

            for feature in data.get("features", []):
                geometry = feature.get("geometry", {})
                properties = feature.get("properties", {})

                geom_type = geometry.get("type", "")
                display_name = properties.get("display_name", "")
                category = properties.get("category", properties.get("class", ""))
                place_type = properties.get("type", "")
                osm_type = properties.get("osm_type", "")

                if geom_type not in ["Polygon", "MultiPolygon"]:
                    continue

                score = 0

                if category == "boundary":
                    score += 10

                if place_type == "administrative":
                    score += 10

                if osm_type == "relation":
                    score += 5

                if "Казань" in display_name or "Kazan" in display_name:
                    score += 5

                candidates.append((score, feature))

            if len(candidates) == 0:
                print(f"Граница не найдена по запросу: {query}")
                continue

            candidates.sort(key=lambda x: x[0], reverse=True)
            selected_feature = candidates[0][1]

            feature_collection = {
                "type": "FeatureCollection",
                "features": [selected_feature]
            }

            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(feature_collection, f, ensure_ascii=False)

            print(f"Граница Казани сохранена: {out_file}")
            return True

        except Exception as e:
            print(f"Не удалось скачать границу по запросу: {query}")
            print(str(e))

    return False


def prepare_city_boundary():
    if not BOUNDARY_FILE.exists() and DOWNLOAD_BOUNDARY_IF_MISSING:
        print("Файл границы Казани не найден. Выполняется попытка скачать GeoJSON...")
        download_kazan_boundary_geojson(BOUNDARY_FILE, BOUNDARY_SEARCH_QUERIES)

    if not BOUNDARY_FILE.exists():
        print("Граница города не подключена.")
        return None

    boundary_src = QgsVectorLayer(
        str(BOUNDARY_FILE),
        "Граница города Казани, исходная",
        "ogr"
    )

    if not boundary_src.isValid():
        print(f"Файл границы найден, но не загрузился: {BOUNDARY_FILE}")
        return None

    boundary_utm = processing.run(
        "native:reprojectlayer",
        {
            "INPUT": boundary_src,
            "TARGET_CRS": TARGET_CRS,
            "OUTPUT": "TEMPORARY_OUTPUT"
        }
    )["OUTPUT"]

    boundary_utm.setName("Граница города Казани")
    return boundary_utm


# ============================================================
# 7. СОЗДАНИЕ ТОЧЕК
# ============================================================

rows = read_csv_rows(OBJECTS_CSV)

points_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Объекты трёх уровней, WGS84",
    "memory"
)

provider = points_wgs.dataProvider()
provider.addAttributes([
    QgsField("name", QVariant.String),
    QgsField("level_name", QVariant.String),
    QgsField("short_group", QVariant.String),
    QgsField("radius_m", QVariant.Double),
])
points_wgs.updateFields()

normalized_rows = []

for row in rows:
    name = str(row.get("name", "")).strip()
    lon = parse_number(row.get("lon"), None)
    lat = parse_number(row.get("lat"), None)
    level_name = str(row.get("level_name", "")).strip()
    short_group = str(row.get("short_group", "")).strip()
    radius_m = parse_number(row.get("radius_m"), 700)

    if not name or lon is None or lat is None or not level_name:
        continue

    if level_name not in LEVEL_COLORS:
        continue

    feat = QgsFeature(points_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    feat.setAttributes([
        name,
        level_name,
        short_group,
        radius_m
    ])
    provider.addFeature(feat)

    normalized_rows.append({
        "name": name,
        "lon": lon,
        "lat": lat,
        "level_name": level_name,
        "short_group": short_group,
        "radius_m": radius_m
    })

points_wgs.updateExtents()

if points_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одной точки. Проверь CSV.")


with open(OUT_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["name", "lon", "lat", "level_name", "short_group", "radius_m"],
        delimiter=";"
    )
    writer.writeheader()
    writer.writerows(normalized_rows)

print(f"Нормализованный CSV сохранён: {OUT_NORMALIZED_CSV}")


# ============================================================
# 8. ПЕРЕПРОЕЦИРОВАНИЕ
# ============================================================

points_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": points_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
points_layer.setName("Объекты трёх уровней")


# ============================================================
# 9. СОЗДАНИЕ ЗОН ПО УРОВНЯМ
# ============================================================

# Для каждого объекта создаём буфер по radius_m.
buffers_layer = QgsVectorLayer(
    f"Polygon?crs={TARGET_CRS.authid()}",
    "Буферы объектов трёх уровней",
    "memory"
)

buffers_provider = buffers_layer.dataProvider()
buffers_provider.addAttributes(points_layer.fields())
buffers_layer.updateFields()

for f in points_layer.getFeatures():
    radius_m = float(f["radius_m"])
    geom = f.geometry().buffer(radius_m, 36)

    feat = QgsFeature(buffers_layer.fields())
    feat.setGeometry(geom)
    feat.setAttributes(f.attributes())
    buffers_provider.addFeature(feat)

buffers_layer.updateExtents()

# Растворяем буферы по level_name, чтобы получить 3 зоны.
zones_layer = processing.run(
    "native:dissolve",
    {
        "INPUT": buffers_layer,
        "FIELD": ["level_name"],
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]

zones_layer.setName("Три пространственных уровня туристского каркаса")


# ============================================================
# 10. СЛОЙ ПОДПИСЕЙ
# ============================================================

labels_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Подписи объектов трёх уровней, WGS84",
    "memory"
)

labels_provider = labels_wgs.dataProvider()
labels_provider.addAttributes([
    QgsField("name", QVariant.String),
    QgsField("level_name", QVariant.String),
])
labels_wgs.updateFields()

for row in normalized_rows:
    feat = QgsFeature(labels_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(row["lon"], row["lat"])))
    feat.setAttributes([
        row["name"],
        row["level_name"]
    ])
    labels_provider.addFeature(feat)

labels_wgs.updateExtents()

labels_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": labels_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
labels_layer.setName("Подписи объектов")


# ============================================================
# 11. СТИЛИЗАЦИЯ
# ============================================================

def style_zones(layer):
    categories = []

    existing_levels = set([
        f["level_name"]
        for f in layer.getFeatures()
        if f["level_name"] not in [None, ""]
    ])

    for level_name in LEVEL_ORDER:
        if level_name not in existing_levels:
            continue

        color = LEVEL_COLORS[level_name]

        symbol = QgsFillSymbol.createSimple({
            "color": with_alpha(color, 95),
            "outline_color": with_alpha(color, 180),
            "outline_width": "0.35"
        })

        categories.append(
            QgsRendererCategory(
                level_name,
                symbol,
                level_name
            )
        )

    renderer = QgsCategorizedSymbolRenderer("level_name", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_points(layer):
    categories = []

    existing_levels = set([
        f["level_name"]
        for f in layer.getFeatures()
        if f["level_name"] not in [None, ""]
    ])

    for level_name in LEVEL_ORDER:
        if level_name not in existing_levels:
            continue

        color = LEVEL_COLORS[level_name]

        symbol = marker_without_outline(
            size=4.5,
            color=with_alpha(color, 220)
        )

        categories.append(
            QgsRendererCategory(
                level_name,
                symbol,
                level_name
            )
        )

    renderer = QgsCategorizedSymbolRenderer("level_name", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_city_boundary(layer):
    symbol = QgsFillSymbol.createSimple({
        "style": "no",
        "outline_color": with_alpha(BOUNDARY_COLOR, 220),
        "outline_width": "0.75",
        "outline_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_labels(layer):
    invisible_symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": "0,0,0,0",
        "outline_color": "0,0,0,0",
        "outline_width": "0",
        "outline_style": "no",
        "size": "0"
    })

    layer.renderer().setSymbol(invisible_symbol)

    label_format = QgsTextFormat()
    label_format.setFont(QFont("Arial"))
    label_format.setSize(7.5)
    label_format.setColor(qcolor(TEXT_COLOR))

    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.1)
    buffer.setColor(qcolor(MAP_BACKGROUND))

    label_format.setBuffer(buffer)

    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "name"
    set_label_placement_over_point(label_settings)
    label_settings.setFormat(label_format)

    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


style_zones(zones_layer)
style_points(points_layer)
style_labels(labels_layer)


# ============================================================
# 12. ПРОЕКТ
# ============================================================

project = QgsProject.instance()

if CLEAR_PROJECT:
    project.clear()

project.setCrs(TARGET_CRS)

try:
    iface.mapCanvas().setCanvasColor(qcolor(MAP_BACKGROUND))
except Exception:
    pass

basemap = None

if USE_BASEMAP:
    osm_uri = (
        "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        "&zmax=19&zmin=0"
    )

    basemap = QgsRasterLayer(osm_uri, "OpenStreetMap", "wms")

    if basemap.isValid():
        basemap.setOpacity(0.22)
        project.addMapLayer(basemap)
    else:
        print("Предупреждение: подложка OpenStreetMap не загрузилась.")
else:
    print("Подложка отключена: карта будет в единой палитре.")

boundary_layer = prepare_city_boundary()

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(zones_layer)
project.addMapLayer(points_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 13. ЭКСТЕНТ
# ============================================================

if boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.combineExtentWith(zones_layer.extent())
else:
    extent = zones_layer.extent()

extent.grow(1500)

try:
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().refresh()
except Exception:
    pass


# ============================================================
# 14. МАКЕТ И ЭКСПОРТ
# ============================================================

if EXPORT_LAYOUT:
    layout_name = "Карта 2. Три пространственных уровня официального туристского каркаса"

    manager = project.layoutManager()
    old_layout = manager.layoutByName(layout_name)

    if old_layout is not None:
        manager.removeLayout(old_layout)

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(layout_name)
    manager.addLayout(layout)

    page = layout.pageCollection().pages()[0]
    set_page_a3_landscape(page)

    add_page_background(layout)

    # Заголовок
    title = QgsLayoutItemLabel(layout)
    title.setText("Карта 2. Три пространственных уровня официального туристского каркаса Казани")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    # Подзаголовок
    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Пространственная структура официальных маршрутов: центральное ядро, тематические расширения и периферийные направления"
    )
    subtitle.setFont(QFont("Arial", 9))
    set_layout_label_color(subtitle, TEXT_COLOR)
    subtitle.adjustSizeToText()
    layout.addLayoutItem(subtitle)
    subtitle.attemptMove(
        QgsLayoutPoint(10, 19, QgsUnitTypes.LayoutMillimeters)
    )

    # Карта
    map_item = QgsLayoutItemMap(layout)
    map_item.setRect(0, 0, 200, 100)
    map_item.setExtent(extent)
    layout.addLayoutItem(map_item)

    try:
        map_item.setBackgroundEnabled(True)
        map_item.setBackgroundColor(qcolor(MAP_BACKGROUND))
    except Exception:
        pass

    map_item.attemptMove(
        QgsLayoutPoint(10, 31, QgsUnitTypes.LayoutMillimeters)
    )

    map_item.attemptResize(
        QgsLayoutSize(300, 238, QgsUnitTypes.LayoutMillimeters)
    )

    # Легенда
    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Условные обозначения")
    legend.setLinkedMap(map_item)
    style_legend_palette(legend)
    layout.addLayoutItem(legend)

    legend.attemptMove(
        QgsLayoutPoint(315, 35, QgsUnitTypes.LayoutMillimeters)
    )

    legend.attemptResize(
        QgsLayoutSize(92, 130, QgsUnitTypes.LayoutMillimeters)
    )

    # Масштабная линейка
    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(map_item)
    set_scalebar_units_km(scalebar)

    scalebar.setNumberOfSegments(4)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(2)
    scalebar.setUnitLabel("км")
    scalebar.applyDefaultSize()

    try:
        scalebar.setFont(QFont("Arial", 8))
        scalebar.setFontColor(qcolor(TEXT_COLOR))
    except Exception:
        pass

    layout.addLayoutItem(scalebar)
    scalebar.attemptMove(
        QgsLayoutPoint(315, 185, QgsUnitTypes.LayoutMillimeters)
    )

    # Методическая подпись
    level_1_count = sum(1 for r in normalized_rows if r["level_name"] == LEVEL_ORDER[0])
    level_2_count = sum(1 for r in normalized_rows if r["level_name"] == LEVEL_ORDER[1])
    level_3_count = sum(1 for r in normalized_rows if r["level_name"] == LEVEL_ORDER[2])

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: по результатам анализа официальных туристских маршрутов выделены три пространственных уровня. "
        f"Уровень 1 — {level_1_count} объектов; "
        f"уровень 2 — {level_2_count} объектов; "
        f"уровень 3 — {level_3_count} объектов. "
        "Полупрозрачные зоны показывают пространственную концентрацию уровней, точки — ключевые объекты."
    )
    note.setFont(QFont("Arial", 8))
    set_layout_label_color(note, TEXT_COLOR)
    note.adjustSizeToText()
    layout.addLayoutItem(note)

    note.attemptMove(
        QgsLayoutPoint(10, 277, QgsUnitTypes.LayoutMillimeters)
    )

    exporter = QgsLayoutExporter(layout)

    img_settings = QgsLayoutExporter.ImageExportSettings()
    img_settings.dpi = 300

    pdf_settings = QgsLayoutExporter.PdfExportSettings()

    png_result = exporter.exportToImage(OUT_PNG, img_settings)
    pdf_result = exporter.exportToPdf(OUT_PDF, pdf_settings)

    print(f"PNG экспортирован: {OUT_PNG}")
    print(f"PDF экспортирован: {OUT_PDF}")

    if png_result != QgsLayoutExporter.Success:
        print("Предупреждение: PNG мог экспортироваться с ошибкой.")

    if pdf_result != QgsLayoutExporter.Success:
        print("Предупреждение: PDF мог экспортироваться с ошибкой.")


print("Готово. Карта трёх пространственных уровней создана.")
print(f"Папка проекта: {BASE_DIR}")