# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 10. Зоны совпадения, напряжения, потенциала и ограничения
#
# Слой: синтетический аналитический слой.
#
# Основа:
# - официальные маршруты;
# - коммерческие экскурсии;
# - отзывы туристов;
# - глубинные интервью;
# - ментальные карты;
# - локальное восприятие горожан.
#
# Что показывает:
# 1. Зоны совпадения:
#    туристская значимость + локальная значимость / комфорт.
#
# 2. Зоны напряжения:
#    туристская активность + локальный дискомфорт / перегрузка.
#
# 3. Зоны потенциала:
#    локальная значимость + слабая туристская включённость.
#
# 4. Зоны ограничения:
#    территории, где активная туристификация нежелательна.
#
# Визуальная логика:
# - полупрозрачные полигоны = аналитические зоны;
# - точки = ключевые узлы внутри зон;
# - размер точки = сила аналитического признака;
# - подписи вынесены слева через линии-сноски.
# ============================================================

from pathlib import Path
import csv
import json
import re
import html
import urllib.parse
import urllib.request
import io

from qgis.core import (
    Qgis,
    QgsProject,
    QgsVectorLayer,
    QgsRasterLayer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsRectangle,
    QgsField,
    QgsFeature,
    QgsPointXY,
    QgsGeometry,
    QgsMarkerSymbol,
    QgsLineSymbol,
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
    QgsLegendStyle,
    QgsProperty,
    QgsSymbolLayer
)

from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont

import processing


# ============================================================
# 1. НАСТРОЙКИ
# ============================================================

BASE_DIR = Path(r"C:\GIS\Kazan_map_10_synthetic_zones")
BASE_DIR.mkdir(parents=True, exist_ok=True)

ZONES_CSV = BASE_DIR / "synthetic_zones.csv"

OUT_PNG = str(BASE_DIR / "map_10_synthetic_zones.png")
OUT_PDF = str(BASE_DIR / "map_10_synthetic_zones.pdf")
OUT_NORMALIZED_CSV = BASE_DIR / "synthetic_zones_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
    Path(r"C:\GIS\Kazan_map_9_mental_maps_lynch\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_8_daily_routes\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_7_local_perception\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_4_reviews\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_3_overlay_final\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_1_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_1\kazan_boundary.geojson"),
]

DOWNLOAD_BOUNDARY_IF_MISSING = True

BOUNDARY_SEARCH_QUERIES = [
    "Казань, Республика Татарстан, Россия",
    "Kazan, Tatarstan, Russia"
]

TARGET_CRS = QgsCoordinateReferenceSystem("EPSG:32639")

# synthetic_wide — центр + правый берег + потенциалы и зоны ограничения.
# synthetic_central — только центр.
# city — вся Казань.
EXTENT_MODE = "synthetic_wide"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.13

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

LABEL_TOP_N = 22

# Подписи-сноски слева.
LABEL_OFFSET_M = 1200
LABEL_VERTICAL_STEP_M = 165
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3, 4, -4,
    5, -5, 6, -6, 7, -7, 8, -8,
    9, -9, 10, -10, 11
]

CALLOUT_LINE_ALPHA = 105
CALLOUT_LINE_WIDTH = "0.16"

USER_AGENT = "VKR-Kazan-QGIS-Synthetic-Zones/1.0 student research"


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

# Главные категории итоговой аналитической карты.
ZONE_COLORS = {
    "Зона совпадения": PALETTE["teal"],
    "Зона напряжения": PALETTE["terracotta"],
    "Зона потенциала": PALETTE["mustard"],
    "Зона ограничения": PALETTE["chocolate"],
}

ZONE_ORDER = [
    "Зона совпадения",
    "Зона напряжения",
    "Зона потенциала",
    "Зона ограничения",
]

ZONE_ALPHA = {
    "Зона совпадения": 70,
    "Зона напряжения": 70,
    "Зона потенциала": 72,
    "Зона ограничения": 52,
}

ZONE_OUTLINE_ALPHA = {
    "Зона совпадения": 145,
    "Зона напряжения": 150,
    "Зона потенциала": 145,
    "Зона ограничения": 120,
}

POINT_ALPHA = {
    "Зона совпадения": 220,
    "Зона напряжения": 220,
    "Зона потенциала": 220,
    "Зона ограничения": 190,
}

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_MIN_SIZE = 2.2
POINT_MAX_SIZE = 7.0

CALLOUT_LINE_COLOR = PALETTE["chocolate"]


# ============================================================
# 3. ИСХОДНЫЕ ДАННЫЕ ЗОН
# ============================================================

# Поля:
# zone_name      — название зоны
# zone_type      — тип зоны: совпадение / напряжение / потенциал / ограничение
# lon, lat       — центр зоны
# strength       — сила признака 1–4
# radius_m       — радиус аналитического ареала
# tourist_score  — условная выраженность туристского слоя 1–4
# local_score    — условная выраженность локального слоя 1–4
# issue_score    — выраженность проблемности / конфликтности 0–4
# source_layers  — какие слои подтверждают зону
# recommendation — интерпретация / логика дальнейшего использования

SAMPLE_ZONES = [
    # --------------------------------------------------------
    # ЗОНЫ СОВПАДЕНИЯ
    # --------------------------------------------------------
    {
        "zone_name": "Старо-Татарская слобода — Кабан",
        "zone_type": "Зона совпадения",
        "lon": 49.1175,
        "lat": 55.7790,
        "strength": 4,
        "radius_m": 900,
        "tourist_score": 4,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "официальные маршруты; коммерческие экскурсии; отзывы; интервью; ментальные карты",
        "recommendation": "поддерживать как зону совместного туристского и локального использования; развивать мягкие прогулочные сценарии"
    },
    {
        "zone_name": "Казанка — Кремлёвская набережная — Чаша",
        "zone_type": "Зона совпадения",
        "lon": 49.1088,
        "lat": 55.8076,
        "strength": 4,
        "radius_m": 1100,
        "tourist_score": 4,
        "local_score": 3,
        "issue_score": 1,
        "source_layers": "официальные маршруты; коммерческие экскурсии; отзывы; интервью; ментальные карты",
        "recommendation": "развивать водно-прогулочные связи и видовые сценарии без усиления перегрузки центра"
    },
    {
        "zone_name": "НКЦ — Парк Горького — Урам",
        "zone_type": "Зона совпадения",
        "lon": 49.1435,
        "lat": 55.8000,
        "strength": 3,
        "radius_m": 950,
        "tourist_score": 2,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; отзывы; частично официальные маршруты",
        "recommendation": "использовать как комфортное расширение водно-зелёного каркаса и сценарий второго дня"
    },
    {
        "zone_name": "Тихий центр: Лядской сад — Волкова — Чехова",
        "zone_type": "Зона совпадения",
        "lon": 49.1340,
        "lat": 55.7900,
        "strength": 3,
        "radius_m": 720,
        "tourist_score": 2,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "включать осторожно как локальный сценарий тихого центра, без массовой туристификации"
    },

    # --------------------------------------------------------
    # ЗОНЫ НАПРЯЖЕНИЯ
    # --------------------------------------------------------
    {
        "zone_name": "Баумана — Кольцо",
        "zone_type": "Зона напряжения",
        "lon": 49.1195,
        "lat": 55.7877,
        "strength": 4,
        "radius_m": 750,
        "tourist_score": 4,
        "local_score": 2,
        "issue_score": 4,
        "source_layers": "официальные маршруты; коммерческие экскурсии; отзывы; интервью; ментальные карты",
        "recommendation": "не усиливать поток; разгружать, улучшать среду, разводить туристские и повседневные сценарии"
    },
    {
        "zone_name": "ЖД вокзал — Центральный рынок",
        "zone_type": "Зона напряжения",
        "lon": 49.1010,
        "lat": 55.7878,
        "strength": 4,
        "radius_m": 850,
        "tourist_score": 2,
        "local_score": 1,
        "issue_score": 4,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "требует среды безопасности, навигации и санитарного улучшения; не использовать как туристскую витрину без реконструкции"
    },
    {
        "zone_name": "Булак",
        "zone_type": "Зона напряжения",
        "lon": 49.1115,
        "lat": 55.7868,
        "strength": 3,
        "radius_m": 650,
        "tourist_score": 2,
        "local_score": 2,
        "issue_score": 3,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "улучшать пешеходную связность, переходы и восприятие пространства как связки между центром и Кабаном"
    },
    {
        "zone_name": "Речной порт — Татарстан",
        "zone_type": "Зона напряжения",
        "lon": 49.1015,
        "lat": 55.7785,
        "strength": 3,
        "radius_m": 700,
        "tourist_score": 2,
        "local_score": 2,
        "issue_score": 3,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "может иметь видовой потенциал, но требует освещения, безопасности и улучшения вечернего восприятия"
    },
    {
        "zone_name": "Проспект Победы — Мега",
        "zone_type": "Зона напряжения",
        "lon": 49.2055,
        "lat": 55.7510,
        "strength": 3,
        "radius_m": 1000,
        "tourist_score": 1,
        "local_score": 2,
        "issue_score": 3,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "рассматривать как повседневную транспортно-сервисную зону, а не как активное направление туристского расширения"
    },

    # --------------------------------------------------------
    # ЗОНЫ ПОТЕНЦИАЛА
    # --------------------------------------------------------
    {
        "zone_name": "Арт Сити — Патриса Лумумбы",
        "zone_type": "Зона потенциала",
        "lon": 49.1768,
        "lat": 55.7900,
        "strength": 3,
        "radius_m": 900,
        "tourist_score": 1,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "потенциал локального сценария второго дня: еда, спорт, новая городская среда, исторические фрагменты"
    },
    {
        "zone_name": "Горкинско-Ометьевский лес",
        "zone_type": "Зона потенциала",
        "lon": 49.1760,
        "lat": 55.7585,
        "strength": 3,
        "radius_m": 1050,
        "tourist_score": 1,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; локальное восприятие",
        "recommendation": "развивать как зелёный рекреационный сценарий, не как массовый туристский объект"
    },
    {
        "zone_name": "Московский рынок — ДК Химиков — Парк Урицкого",
        "zone_type": "Зона потенциала",
        "lon": 49.0780,
        "lat": 55.8240,
        "strength": 3,
        "radius_m": 1150,
        "tourist_score": 1,
        "local_score": 3,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "потенциал районного сценария после реновации рынка и через парк Урицкого"
    },
    {
        "zone_name": "Фабрика Алафузова",
        "zone_type": "Зона потенциала",
        "lon": 49.0758,
        "lat": 55.8006,
        "strength": 2,
        "radius_m": 700,
        "tourist_score": 1,
        "local_score": 3,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты",
        "recommendation": "потенциал индустриально-культурного маршрута при аккуратной средовой проработке"
    },
    {
        "zone_name": "Чёрное озеро — Смена — Профсоюзная",
        "zone_type": "Зона потенциала",
        "lon": 49.1165,
        "lat": 55.7925,
        "strength": 3,
        "radius_m": 750,
        "tourist_score": 2,
        "local_score": 4,
        "issue_score": 1,
        "source_layers": "интервью; ментальные карты; повседневные маршруты",
        "recommendation": "локальный культурный сценарий, подходящий для повторного визита и вечернего маршрута"
    },

    # --------------------------------------------------------
    # ЗОНЫ ОГРАНИЧЕНИЯ
    # --------------------------------------------------------
    {
        "zone_name": "Авиастроительный район",
        "zone_type": "Зона ограничения",
        "lon": 49.0820,
        "lat": 55.8580,
        "strength": 3,
        "radius_m": 1500,
        "tourist_score": 1,
        "local_score": 1,
        "issue_score": 3,
        "source_layers": "интервью; ментальные карты",
        "recommendation": "не является приоритетом активной туристификации; требует осторожного отношения к локальному восприятию"
    },
    {
        "zone_name": "Азино",
        "zone_type": "Зона ограничения",
        "lon": 49.2220,
        "lat": 55.7700,
        "strength": 3,
        "radius_m": 1450,
        "tourist_score": 1,
        "local_score": 1,
        "issue_score": 3,
        "source_layers": "интервью; ментальные карты",
        "recommendation": "не включать в туристский каркас без отдельной средовой и социальной проработки"
    },
    {
        "zone_name": "Дербышки",
        "zone_type": "Зона ограничения",
        "lon": 49.2670,
        "lat": 55.8270,
        "strength": 2,
        "radius_m": 1300,
        "tourist_score": 1,
        "local_score": 1,
        "issue_score": 2,
        "source_layers": "интервью; ментальные карты",
        "recommendation": "дальний район, слабо связанный с туристским образом города"
    },
    {
        "zone_name": "Юдино — Лебяжье",
        "zone_type": "Зона ограничения",
        "lon": 48.9500,
        "lat": 55.8250,
        "strength": 2,
        "radius_m": 1500,
        "tourist_score": 1,
        "local_score": 2,
        "issue_score": 2,
        "source_layers": "интервью; ментальные карты",
        "recommendation": "дальняя периферия; возможны природные сценарии, но не как часть основного туристского каркаса"
    },
]


if not ZONES_CSV.exists():
    with open(ZONES_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "zone_name",
                "zone_type",
                "lon",
                "lat",
                "strength",
                "radius_m",
                "tourist_score",
                "local_score",
                "issue_score",
                "source_layers",
                "recommendation"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_ZONES)

    print(f"Создан пример CSV зон: {ZONES_CSV}")
else:
    print(f"Используется существующий CSV зон: {ZONES_CSV}")


# ============================================================
# 4. СЛУЖЕБНЫЕ ФУНКЦИИ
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


def normalize_key(text):
    text = str(text).lower()
    text = text.replace("ё", "е")
    text = html.unescape(text)
    text = text.replace("«", " ").replace("»", " ")
    text = text.replace('"', " ").replace("'", " ")
    text = text.replace("—", " ").replace("–", " ")
    text = text.replace("-", " ")
    text = re.sub(r"[^a-zа-я0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_spaces(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def parse_number(value, default=0.0):
    try:
        if value is None:
            return default

        text = str(value)
        text = text.replace("\xa0", " ")
        text = text.replace(" ", "")
        text = text.replace("+", "")
        text = text.replace(",", ".")
        text = re.sub(r"[^0-9.]", "", text)

        if text == "":
            return default

        return float(text)

    except Exception:
        return default


def parse_int(value, default=0):
    return int(round(parse_number(value, default)))


def read_csv_rows(path):
    encodings = ["utf-8-sig", "utf-8", "cp1251"]
    delimiters = [";", ",", "\t", "|"]

    for enc in encodings:
        try:
            text = Path(path).read_text(encoding=enc)
        except Exception:
            continue

        for delimiter in delimiters:
            try:
                stream = io.StringIO(text)
                reader = csv.DictReader(stream, delimiter=delimiter)
                rows = list(reader)

                if rows and reader.fieldnames and len(reader.fieldnames) > 1:
                    return rows
            except Exception:
                continue

    raise RuntimeError(f"Не удалось прочитать CSV: {path}")


def get_row_value(row, candidates, default=""):
    normalized = {}

    for key, value in row.items():
        if key is None:
            continue

        normalized[normalize_key(key)] = value

    for candidate in candidates:
        candidate_key = normalize_key(candidate)

        if candidate_key in normalized:
            return normalized[candidate_key]

    return default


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


def hide_layers_from_legend(legend, layers):
    try:
        legend.setAutoUpdateModel(False)
        root = legend.model().rootGroup()

        for layer in layers:
            if layer is None:
                continue

            node = root.findLayer(layer.id())

            if node is not None:
                root.removeChildNode(node)

    except Exception:
        pass


def extent_from_wgs84(lon_min, lat_min, lon_max, lat_max):
    source_crs = QgsCoordinateReferenceSystem("EPSG:4326")
    transform = QgsCoordinateTransform(
        source_crs,
        TARGET_CRS,
        QgsProject.instance()
    )

    p1 = transform.transform(QgsPointXY(lon_min, lat_min))
    p2 = transform.transform(QgsPointXY(lon_max, lat_max))

    return QgsRectangle(
        min(p1.x(), p2.x()),
        min(p1.y(), p2.y()),
        max(p1.x(), p2.x()),
        max(p1.y(), p2.y())
    )


# ============================================================
# 5. ГРАНИЦА КАЗАНИ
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
                headers={
                    "User-Agent": USER_AGENT
                }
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


def find_boundary_file():
    for candidate in BOUNDARY_CANDIDATES:
        if candidate.exists():
            return candidate

    return None


def prepare_city_boundary():
    boundary_path = find_boundary_file()

    if boundary_path is None and DOWNLOAD_BOUNDARY_IF_MISSING:
        print("Файл границы Казани не найден. Выполняется попытка скачать GeoJSON...")
        ok = download_kazan_boundary_geojson(BOUNDARY_FILE, BOUNDARY_SEARCH_QUERIES)

        if ok:
            boundary_path = BOUNDARY_FILE

    if boundary_path is None:
        print("Граница города не подключена.")
        return None

    boundary_src = QgsVectorLayer(
        str(boundary_path),
        "Граница города Казани, исходная",
        "ogr"
    )

    if not boundary_src.isValid():
        print(f"Файл границы найден, но не загрузился: {boundary_path}")
        return None

    boundary_utm = processing.run(
        "native:reprojectlayer",
        {
            "INPUT": boundary_src,
            "TARGET_CRS": TARGET_CRS,
            "OUTPUT": "TEMPORARY_OUTPUT"
        }
    )["OUTPUT"]

    boundary_utm.setName("Граница Казани")
    return boundary_utm


def style_city_boundary(layer):
    symbol = QgsFillSymbol.createSimple({
        "style": "no",
        "outline_color": with_alpha(BOUNDARY_COLOR, 145),
        "outline_width": "0.35",
        "outline_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


# ============================================================
# 6. СОЗДАНИЕ ТОЧЕЧНОГО СЛОЯ WGS84
# ============================================================

zones_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Центры аналитических зон, WGS84",
    "memory"
)

provider = zones_wgs.dataProvider()
provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("zone_type", QVariant.String),
    QgsField("strength", QVariant.Int),
    QgsField("radius_m", QVariant.Double),
    QgsField("tourist_score", QVariant.Int),
    QgsField("local_score", QVariant.Int),
    QgsField("issue_score", QVariant.Int),
    QgsField("source_layers", QVariant.String),
    QgsField("recommendation", QVariant.String),
])
zones_wgs.updateFields()


rows = read_csv_rows(ZONES_CSV)
normalized_rows = []

for row in rows:
    zone_name = normalize_spaces(get_row_value(row, ["zone_name", "название", "name"], ""))
    zone_type = normalize_spaces(get_row_value(row, ["zone_type", "тип", "type"], "Зона потенциала"))
    lon = parse_number(get_row_value(row, ["lon", "longitude", "долгота"], None), None)
    lat = parse_number(get_row_value(row, ["lat", "latitude", "широта"], None), None)
    strength = parse_int(get_row_value(row, ["strength", "сила"], 1), 1)
    radius_m = parse_number(get_row_value(row, ["radius_m", "radius", "радиус"], 800), 800)
    tourist_score = parse_int(get_row_value(row, ["tourist_score", "туристский"], 1), 1)
    local_score = parse_int(get_row_value(row, ["local_score", "локальный"], 1), 1)
    issue_score = parse_int(get_row_value(row, ["issue_score", "проблемность"], 0), 0)
    source_layers = normalize_spaces(get_row_value(row, ["source_layers", "источники"], ""))
    recommendation = normalize_spaces(get_row_value(row, ["recommendation", "рекомендация"], ""))

    if not zone_name or lon is None or lat is None:
        continue

    if zone_type not in ZONE_COLORS:
        zone_type = "Зона потенциала"

    feat = QgsFeature(zones_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    feat.setAttributes([
        zone_name,
        zone_type,
        strength,
        radius_m,
        tourist_score,
        local_score,
        issue_score,
        source_layers,
        recommendation
    ])
    provider.addFeature(feat)

    normalized_rows.append({
        "zone_name": zone_name,
        "zone_type": zone_type,
        "lon": lon,
        "lat": lat,
        "strength": strength,
        "radius_m": radius_m,
        "tourist_score": tourist_score,
        "local_score": local_score,
        "issue_score": issue_score,
        "source_layers": source_layers,
        "recommendation": recommendation
    })

zones_wgs.updateExtents()

if zones_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одной зоны. Проверь CSV.")


with open(OUT_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "zone_name",
        "zone_type",
        "lon",
        "lat",
        "strength",
        "radius_m",
        "tourist_score",
        "local_score",
        "issue_score",
        "source_layers",
        "recommendation"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_rows)

print(f"Нормализованная таблица зон сохранена: {OUT_NORMALIZED_CSV}")
print(f"Создано зон: {zones_wgs.featureCount()}")


# ============================================================
# 7. ПЕРЕПРОЕЦИРОВАНИЕ И СОЗДАНИЕ ПОЛИГОНОВ ЗОН
# ============================================================

zone_centers_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": zones_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
zone_centers_layer.setName("Ключевые узлы зон")


zone_polygons_layer = QgsVectorLayer(
    f"Polygon?crs={TARGET_CRS.authid()}",
    "Зоны совпадения, напряжения, потенциала и ограничения",
    "memory"
)

polygon_provider = zone_polygons_layer.dataProvider()
polygon_provider.addAttributes(zone_centers_layer.fields())
zone_polygons_layer.updateFields()

for f in zone_centers_layer.getFeatures():
    radius_m = parse_number(f["radius_m"], 800)
    geom = f.geometry().buffer(radius_m, 48)

    feat = QgsFeature(zone_polygons_layer.fields())
    feat.setGeometry(geom)
    feat.setAttributes(f.attributes())
    polygon_provider.addFeature(feat)

zone_polygons_layer.updateExtents()


# ============================================================
# 8. ПОДПИСИ-СНОСКИ
# ============================================================

callout_lines_layer = QgsVectorLayer(
    f"LineString?crs={TARGET_CRS.authid()}",
    "Линии-сноски к подписям",
    "memory"
)

callout_provider = callout_lines_layer.dataProvider()
callout_provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("zone_type", QVariant.String),
    QgsField("strength", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи аналитических зон",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("zone_type", QVariant.String),
    QgsField("strength", QVariant.Int),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


features_sorted = sorted(
    list(zone_centers_layer.getFeatures()),
    key=lambda f: int(f["strength"]),
    reverse=True
)[:LABEL_TOP_N]

for idx, f in enumerate(features_sorted):
    geom = f.geometry()

    if geom is None or geom.isEmpty():
        continue

    point = geom.asPoint()

    stagger_value = LABEL_STAGGER[idx % len(LABEL_STAGGER)]
    y_shift = stagger_value * LABEL_VERTICAL_STEP_M

    label_point = QgsPointXY(
        point.x() - LABEL_OFFSET_M,
        point.y() + y_shift
    )

    source_point = QgsPointXY(
        point.x(),
        point.y()
    )

    line_feat = QgsFeature(callout_lines_layer.fields())
    line_feat.setGeometry(
        QgsGeometry.fromPolylineXY([
            source_point,
            label_point
        ])
    )
    line_feat.setAttributes([
        f["zone_name"],
        f["zone_type"],
        int(f["strength"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(
        QgsGeometry.fromPointXY(label_point)
    )
    label_feat.setAttributes([
        f["zone_name"],
        f["zone_type"],
        int(f["strength"]),
        f'{f["zone_name"]}'
    ])
    labels_provider.addFeature(label_feat)

callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 9. СТИЛИЗАЦИЯ
# ============================================================

def create_zone_point_symbol(color_rgb, min_strength, max_strength, alpha=220):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color_rgb, alpha),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": CIRCLE_OUTLINE_WIDTH,
        "outline_style": "solid",
        "size": "3"
    })

    expression = (
        f'scale_linear("strength", {min_strength}, {max_strength}, '
        f'{POINT_MIN_SIZE}, {POINT_MAX_SIZE})'
    )

    try:
        symbol.setDataDefinedSize(QgsProperty.fromExpression(expression))
    except Exception:
        try:
            symbol.symbolLayer(0).setDataDefinedProperty(
                QgsSymbolLayer.PropertySize,
                QgsProperty.fromExpression(expression)
            )
        except Exception:
            pass

    return symbol


def style_zone_points(layer):
    strength_values = [
        int(f["strength"])
        for f in layer.getFeatures()
        if f["strength"] is not None
    ]

    min_strength = min(strength_values) if strength_values else 1
    max_strength = max(strength_values) if strength_values else 4

    categories = []

    for zone_type in ZONE_ORDER:
        color = ZONE_COLORS[zone_type]
        alpha = POINT_ALPHA[zone_type]

        categories.append(
            QgsRendererCategory(
                zone_type,
                create_zone_point_symbol(
                    color,
                    min_strength,
                    max_strength,
                    alpha=alpha
                ),
                zone_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("zone_type", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_zone_polygons(layer):
    categories = []

    for zone_type in ZONE_ORDER:
        color = ZONE_COLORS[zone_type]

        symbol = QgsFillSymbol.createSimple({
            "color": with_alpha(color, ZONE_ALPHA[zone_type]),
            "outline_color": with_alpha(color, ZONE_OUTLINE_ALPHA[zone_type]),
            "outline_width": "0.18"
        })

        categories.append(
            QgsRendererCategory(
                zone_type,
                symbol,
                zone_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("zone_type", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_callout_lines(layer):
    symbol = QgsLineSymbol.createSimple({
        "color": with_alpha(CALLOUT_LINE_COLOR, CALLOUT_LINE_ALPHA),
        "width": CALLOUT_LINE_WIDTH,
        "line_style": "solid"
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
    label_format.setSize(7.2)
    label_format.setColor(qcolor(TEXT_COLOR))

    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.05)
    buffer.setColor(qcolor(MAP_BACKGROUND))

    label_format.setBuffer(buffer)

    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "label_text"
    label_settings.isExpression = False

    set_label_placement_over_point(label_settings)

    label_settings.setFormat(label_format)

    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


style_zone_polygons(zone_polygons_layer)
style_zone_points(zone_centers_layer)
style_callout_lines(callout_lines_layer)
style_labels(labels_layer)


# ============================================================
# 10. ПРОЕКТ, ПОДЛОЖКА, ГРАНИЦА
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

    basemap = QgsRasterLayer(osm_uri, "Подложка", "wms")

    if basemap.isValid():
        basemap.setOpacity(BASEMAP_OPACITY)
        project.addMapLayer(basemap)
    else:
        print("Предупреждение: подложка OpenStreetMap не загрузилась.")
else:
    print("Подложка отключена.")

boundary_layer = prepare_city_boundary()

project.addMapLayer(zone_polygons_layer)

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(callout_lines_layer)
project.addMapLayer(zone_centers_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 11. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "synthetic_central":
    extent = extent_from_wgs84(
        49.070, 55.760,
        49.185, 55.825
    )
    extent.grow(700)

elif EXTENT_MODE == "synthetic_wide":
    extent = extent_from_wgs84(
        48.930, 55.735,
        49.285, 55.870
    )
    extent.grow(1000)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

else:
    extent = zone_polygons_layer.extent()
    extent.combineExtentWith(zone_centers_layer.extent())
    extent.grow(1500)

try:
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().refresh()
except Exception:
    pass


# ============================================================
# 12. МАКЕТ И ЭКСПОРТ
# ============================================================

if EXPORT_LAYOUT:
    layout_name = "Карта 10. Зоны совпадения, напряжения, потенциала и ограничения"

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

    title = QgsLayoutItemLabel(layout)
    title.setText("Карта 10. Зоны совпадения, напряжения, потенциала и ограничения")
    title.setFont(QFont("Georgia", 16.5, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Синтетический анализ туристского и локального слоёв городского пространства Казани"
    )
    subtitle.setFont(QFont("Arial", 9))
    set_layout_label_color(subtitle, TEXT_COLOR)
    subtitle.adjustSizeToText()
    layout.addLayoutItem(subtitle)
    subtitle.attemptMove(
        QgsLayoutPoint(10, 19, QgsUnitTypes.LayoutMillimeters)
    )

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
        QgsLayoutSize(305, 238, QgsUnitTypes.LayoutMillimeters)
    )

    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Условные обозначения")
    legend.setLinkedMap(map_item)
    style_legend_palette(legend)
    layout.addLayoutItem(legend)

    hide_layers_from_legend(
        legend,
        [
            basemap,
            boundary_layer,
            callout_lines_layer,
            labels_layer
        ]
    )

    legend.attemptMove(
        QgsLayoutPoint(320, 35, QgsUnitTypes.LayoutMillimeters)
    )

    legend.attemptResize(
        QgsLayoutSize(90, 120, QgsUnitTypes.LayoutMillimeters)
    )

    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(map_item)

    set_scalebar_units_km(scalebar)

    scalebar.setNumberOfSegments(3)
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
        QgsLayoutPoint(320, 155, QgsUnitTypes.LayoutMillimeters)
    )

    insight = QgsLayoutItemLabel(layout)
    insight.setText(
        "Краткие выводы:\n"
        "• зоны совпадения подходят для мягкого усиления туристских сценариев;\n"
        "• зоны напряжения требуют разгрузки, навигации и улучшения среды;\n"
        "• зоны потенциала могут стать основой маршрутов второго дня;\n"
        "• зоны ограничения не следует активно туристифицировать без отдельной проработки."
    )
    insight.setFont(QFont("Arial", 8))
    set_layout_label_color(insight, TEXT_COLOR)
    insight.adjustSizeToText()
    layout.addLayoutItem(insight)

    insight.attemptMove(
        QgsLayoutPoint(320, 180, QgsUnitTypes.LayoutMillimeters)
    )

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: зоны выделены на основе сопоставления официальных маршрутов, коммерческих экскурсий, "
        "отзывов туристов, интервью, ментальных карт и повседневных маршрутов. "
        "Цвет показывает тип зоны; размер точки — силу аналитического признака; полупрозрачный ареал — ориентировочную зону действия. "
        f"Отображено зон: {zone_centers_layer.featureCount()}."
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


print("Готово. Карта зон совпадения, напряжения, потенциала и ограничения создана.")
print(f"Папка проекта: {BASE_DIR}")