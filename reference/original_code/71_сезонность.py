# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 6. Сезонные туристские сценарии по отзывам туристов
#
# Слой: пользовательский туристский слой.
#
# Что показывает:
# - какие объекты работают как круглогодичное ядро;
# - какие объекты сильнее связаны с летним прогулочным сценарием;
# - какие объекты сильнее связаны с зимним / закрытым / семейным сценарием;
# - какие точки имеют смешанную или межсезонную роль;
# - как сезонные сценарии распределены пространственно.
#
# Визуальная логика:
# - цвет = тип сезонного сценария;
# - размер круга = общая частота упоминаний;
# - линии = условные сценарные связки;
# - подписи вынесены слева с тонкими сносками.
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_6_seasonal_reviews")
BASE_DIR.mkdir(parents=True, exist_ok=True)

# Ищем уже созданную таблицу карты отзывов.
REVIEWS_CSV_CANDIDATES = [
    Path(r"C:\GIS\Kazan_map_4_reviews\tourist_reviews_objects.csv"),
    BASE_DIR / "tourist_reviews_objects.csv",
]

REVIEWS_CSV = None

for candidate in REVIEWS_CSV_CANDIDATES:
    if candidate.exists():
        REVIEWS_CSV = candidate
        break

if REVIEWS_CSV is None:
    REVIEWS_CSV = BASE_DIR / "tourist_reviews_objects.csv"

OUT_PNG = str(BASE_DIR / "map_6_seasonal_tourist_scenarios.png")
OUT_PDF = str(BASE_DIR / "map_6_seasonal_tourist_scenarios.pdf")
OUT_NORMALIZED_CSV = BASE_DIR / "seasonal_tourist_scenarios_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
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

# central_seasonal — центр + правый берег + Ривьера.
# city — вся Казань.
# wide — включая Храм всех религий и выездные точки.
EXTENT_MODE = "central_seasonal"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.15

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

# Подписывать топ-N объектов.
LABEL_TOP_N = 14

# Подписи-сноски слева от точек.
LABEL_OFFSET_M = 850
LABEL_VERTICAL_STEP_M = 135
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3,
    4, -4, 5, -5, 6, -6, 7
]

CALLOUT_LINE_ALPHA = 115
CALLOUT_LINE_WIDTH = "0.16"

USER_AGENT = "VKR-Kazan-QGIS-Seasonal-Tourist-Scenarios/1.0 student research"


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

# Цвета сценариев.
ALL_YEAR_COLOR = PALETTE["teal"]
SUMMER_COLOR = PALETTE["olive"]
WINTER_COLOR = PALETTE["chocolate"]
MIXED_COLOR = PALETTE["camel"]
EVENT_COLOR = PALETTE["mustard"]

CALLOUT_LINE_COLOR = PALETTE["chocolate"]

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_MIN_SIZE = 2.0
POINT_MAX_SIZE = 8.2
POINT_ALPHA = 215

ROUTE_LINE_ALPHA = 155
ROUTE_LINE_WIDTH = "0.65"


# ============================================================
# 3. ДАННЫЕ, ЕСЛИ CSV ЕЩЁ НЕТ
# ============================================================

SAMPLE_REVIEW_OBJECTS = [
    {"place": "Казанский Кремль", "mentions": 268, "positive": 194, "negative": 14, "winter": 62, "spring": 18, "summer": 121, "autumn": 29, "note": "круглогодичное туристское ядро"},
    {"place": "Улица Баумана", "mentions": 242, "positive": 152, "negative": 10, "winter": 55, "spring": 22, "summer": 118, "autumn": 27, "note": "круглогодичная прогулочная ось центра"},
    {"place": "Мечеть Кул-Шариф", "mentions": 166, "positive": 104, "negative": 6, "winter": 41, "spring": 12, "summer": 79, "autumn": 18, "note": "круглогодичное ядро"},
    {"place": "Дворец земледельцев", "mentions": 112, "positive": 76, "negative": 3, "winter": 28, "spring": 9, "summer": 55, "autumn": 11, "note": "видовой сценарий"},
    {"place": "Озеро Кабан", "mentions": 91, "positive": 57, "negative": 3, "winter": 12, "spring": 7, "summer": 61, "autumn": 6, "note": "летний прогулочный сценарий"},
    {"place": "Башня Сююмбике", "mentions": 85, "positive": 43, "negative": 2, "winter": 21, "spring": 6, "summer": 42, "autumn": 9, "note": "круглогодичное ядро"},
    {"place": "Центр семьи «Казан»", "mentions": 72, "positive": 36, "negative": 4, "winter": 17, "spring": 6, "summer": 38, "autumn": 7, "note": "панорамная точка"},
    {"place": "Аквапарк «Ривьера»", "mentions": 67, "positive": 37, "negative": 5, "winter": 29, "spring": 4, "summer": 21, "autumn": 3, "note": "зимний и семейный закрытый сценарий"},
    {"place": "Кремлёвская набережная", "mentions": 63, "positive": 45, "negative": 2, "winter": 26, "spring": 5, "summer": 28, "autumn": 4, "note": "водно-прогулочный сценарий"},
    {"place": "Театр кукол «Экият»", "mentions": 59, "positive": 35, "negative": 1, "winter": 19, "spring": 6, "summer": 26, "autumn": 5, "note": "семейный сценарий"},
    {"place": "Старо-Татарская слобода", "mentions": 56, "positive": 38, "negative": 1, "winter": 12, "spring": 5, "summer": 34, "autumn": 4, "note": "историко-культурный прогулочный сценарий"},
    {"place": "Храм всех религий", "mentions": 54, "positive": 23, "negative": 5, "winter": 7, "spring": 4, "summer": 32, "autumn": 5, "note": "летний выездной сценарий"},
    {"place": "Благовещенский собор", "mentions": 52, "positive": 21, "negative": 4, "winter": 14, "spring": 4, "summer": 27, "autumn": 4, "note": "круглогодичное религиозное ядро"},
    {"place": "Туган Авылым", "mentions": 40, "positive": 19, "negative": 3, "winter": 10, "spring": 3, "summer": 20, "autumn": 4, "note": "семейный и этнокультурный сценарий"},
    {"place": "Площадь Тукая", "mentions": 39, "positive": 12, "negative": 4, "winter": 9, "spring": 2, "summer": 18, "autumn": 4, "note": "транспортно-пешеходный узел"},
    {"place": "Музей чак-чака", "mentions": 36, "positive": 17, "negative": 5, "winter": 8, "spring": 3, "summer": 19, "autumn": 3, "note": "гастрономический сценарий"},
    {"place": "Мост Миллениум", "mentions": 33, "positive": 33, "negative": 0, "winter": 5, "spring": 4, "summer": 18, "autumn": 3, "note": "видовой сценарий"},
    {"place": "ТЦ «Кольцо»", "mentions": 33, "positive": 12, "negative": 2, "winter": 10, "spring": 2, "summer": 13, "autumn": 3, "note": "сервисный и транспортный сценарий"},
    {"place": "Казанский океанариум", "mentions": 18, "positive": 14, "negative": 0, "winter": 8, "spring": 1, "summer": 6, "autumn": 1, "note": "зимний семейный закрытый сценарий"},
    {"place": "Голубые озёра", "mentions": 21, "positive": 14, "negative": 2, "winter": 3, "spring": 2, "summer": 13, "autumn": 2, "note": "летний природный сценарий"},
]


if not REVIEWS_CSV.exists():
    with open(REVIEWS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "place",
                "mentions",
                "positive",
                "negative",
                "winter",
                "spring",
                "summer",
                "autumn",
                "note"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_REVIEW_OBJECTS)

    print(f"Создан пример CSV: {REVIEWS_CSV}")
else:
    print(f"Используется существующий CSV: {REVIEWS_CSV}")


# ============================================================
# 4. КООРДИНАТНЫЙ СПРАВОЧНИК
# ============================================================

GAZETTEER = {}
ALIAS_TO_CANONICAL = {}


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


def add_place(canonical, lon, lat, aliases=None):
    if aliases is None:
        aliases = []

    GAZETTEER[canonical] = {
        "lon": float(lon),
        "lat": float(lat)
    }

    for alias in [canonical] + aliases:
        ALIAS_TO_CANONICAL[normalize_key(alias)] = canonical


def match_place(raw_name):
    key = normalize_key(raw_name)

    if key in ALIAS_TO_CANONICAL:
        canonical = ALIAS_TO_CANONICAL[key]
        return canonical, GAZETTEER[canonical]

    matches = []

    for alias_key, canonical in ALIAS_TO_CANONICAL.items():
        if not alias_key or len(alias_key) < 4:
            continue

        if alias_key in key or key in alias_key:
            matches.append((len(alias_key), canonical))

    if matches:
        matches.sort(reverse=True)
        canonical = matches[0][1]
        return canonical, GAZETTEER[canonical]

    return None, None


add_place("Казанский Кремль", 49.1064, 55.7985, ["Кремль", "территория Кремля"])
add_place("Улица Баумана", 49.1160, 55.7895, ["Баумана"])
add_place("Мечеть Кул-Шариф", 49.1052, 55.7980, ["Кул-Шариф", "мечеть Кул Шариф"])
add_place("Дворец земледельцев", 49.1116, 55.8007, [])
add_place("Озеро Кабан", 49.1195, 55.7758, ["Кабан", "Нижний Кабан"])
add_place("Башня Сююмбике", 49.1053, 55.7991, ["Сююмбике"])
add_place("Центр семьи «Казан»", 49.1065, 55.8128, ["Чаша", "Центр семьи Казан"])
add_place("Аквапарк «Ривьера»", 49.1330, 55.8153, ["Ривьера", "аквапарк Ривьера"])
add_place("Кремлёвская набережная", 49.1110, 55.8033, ["Кремлевская набережная"])
add_place("Театр кукол «Экият»", 49.1366, 55.7790, ["Экият", "театр Экият"])
add_place("Старо-Татарская слобода", 49.1158, 55.7808, ["Старо-Татарская", "Татарская слобода"])
add_place("Храм всех религий", 48.9558, 55.8038, ["Вселенский храм"])
add_place("Благовещенский собор", 49.1058, 55.7989, [])
add_place("Туган Авылым", 49.1343, 55.7792, ["Туган авылым"])
add_place("Площадь Тукая", 49.1228, 55.7869, ["Площадь Габдуллы Тукая"])
add_place("Музей чак-чака", 49.1145, 55.7793, ["музей чак чака"])
add_place("Мост Миллениум", 49.1422, 55.8020, ["Миллениум"])
add_place("ТЦ «Кольцо»", 49.1235, 55.7868, ["Кольцо", "ТЦ Кольцо"])
add_place("Тюбетей", 49.1225, 55.7870, ["Түбәтәй"])
add_place("Метро «Кремлёвская»", 49.1082, 55.7952, ["Кремлёвская", "Кремлевская"])
add_place("Кыстыбый", 49.1224, 55.7876, [])
add_place("Добрая столовая", 49.1165, 55.7890, [])
add_place("Набережная озера Кабан", 49.1195, 55.7800, ["набережная Кабана"])
add_place("Улица Петербургская", 49.1295, 55.7845, ["Петербургская"])
add_place("Отель «Татарстан»", 49.1229, 55.7873, ["отель Татарстан"])
add_place("Голубые озёра", 49.1460, 55.9140, ["Голубые озера"])
add_place("Парк «Кырлай»", 49.1060, 55.8138, ["Кырлай"])
add_place("Парк «Чёрное озеро»", 49.1190, 55.7940, ["Черное озеро", "Чёрное озеро"])
add_place("Казанский океанариум", 49.2020, 55.8270, ["Океанариум"])
add_place("Казанский цирк", 49.1075, 55.7999, ["цирк"])
add_place("Улица Петербургская", 49.1295, 55.7845, ["Петербургская"])
add_place("Казанка", 49.1280, 55.8060, ["река Казанка"])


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


def season_shares(winter, spring, summer, autumn):
    total = max(int(winter) + int(spring) + int(summer) + int(autumn), 1)

    return {
        "winter": int(winter) / total,
        "spring": int(spring) / total,
        "summer": int(summer) / total,
        "autumn": int(autumn) / total,
    }


def classify_seasonal_scenario(place, mentions, winter, spring, summer, autumn, note):
    """
    Классификация сценария.
    Логика:
    1) самые частые объекты с устойчивым распределением = круглогодичное ядро;
    2) высокий summer_share = летний водно-прогулочный сценарий;
    3) высокий winter_share или закрытые/семейные объекты = зимний сценарий;
    4) события/семья/сервисы = событийно-сервисный;
    5) остальные = смешанный межсезонный.
    """
    place_key = normalize_key(place)
    note_key = normalize_key(note)

    shares = season_shares(winter, spring, summer, autumn)
    summer_share = shares["summer"]
    winter_share = shares["winter"]

    all_year_keywords = [
        "кремль",
        "баумана",
        "кул шариф",
        "сююмбике",
        "благовещенский",
        "дворец земледельцев"
    ]

    winter_keywords = [
        "аквапарк",
        "океанариум",
        "тц",
        "кольцо",
        "закрыт",
        "семейн",
        "зим"
    ]

    summer_keywords = [
        "кабан",
        "набереж",
        "голубые",
        "озер",
        "кырлай",
        "мост",
        "вод",
        "летн",
        "прогул"
    ]

    event_keywords = [
        "цирк",
        "театр",
        "экият",
        "туган",
        "музей",
        "чак",
        "гастроном"
    ]

    if int(mentions) >= 100 or any(k in place_key for k in all_year_keywords):
        return "Круглогодичное туристское ядро"

    if winter_share >= 0.38 or any(k in place_key or k in note_key for k in winter_keywords):
        return "Зимний / закрытый семейный сценарий"

    if summer_share >= 0.55 or any(k in place_key or k in note_key for k in summer_keywords):
        return "Летний водно-прогулочный сценарий"

    if any(k in place_key or k in note_key for k in event_keywords):
        return "Событийно-сервисный сценарий"

    return "Смешанный / межсезонный сценарий"


def dominant_season(winter, spring, summer, autumn):
    values = {
        "зима": int(winter),
        "весна": int(spring),
        "лето": int(summer),
        "осень": int(autumn),
    }

    return max(values, key=values.get)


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
# 7. СОЗДАНИЕ ТОЧЕЧНОГО СЛОЯ
# ============================================================

seasonal_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Сезонные туристские сценарии, WGS84",
    "memory"
)

provider = seasonal_wgs.dataProvider()
provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("mentions", QVariant.Int),
    QgsField("winter", QVariant.Int),
    QgsField("spring", QVariant.Int),
    QgsField("summer", QVariant.Int),
    QgsField("autumn", QVariant.Int),
    QgsField("dominant", QVariant.String),
    QgsField("scenario", QVariant.String),
    QgsField("summer_share", QVariant.Double),
    QgsField("winter_share", QVariant.Double),
    QgsField("note", QVariant.String),
])
seasonal_wgs.updateFields()


rows = read_csv_rows(REVIEWS_CSV)
normalized_rows = []
unknown_rows = []

for row in rows:
    place_raw = get_row_value(row, ["place", "место", "object", "объект"], "")
    mentions = parse_int(get_row_value(row, ["mentions", "частота", "frequency"], 0), 0)
    winter = parse_int(get_row_value(row, ["winter", "зима"], 0), 0)
    spring = parse_int(get_row_value(row, ["spring", "весна"], 0), 0)
    summer = parse_int(get_row_value(row, ["summer", "лето"], 0), 0)
    autumn = parse_int(get_row_value(row, ["autumn", "осень"], 0), 0)
    note = get_row_value(row, ["note", "комментарий", "описание"], "")

    if not place_raw or mentions <= 0:
        continue

    canonical, place = match_place(place_raw)

    if place is None:
        unknown_rows.append(place_raw)
        print(f"Нет координат для объекта: {place_raw}")
        continue

    shares = season_shares(winter, spring, summer, autumn)
    scenario = classify_seasonal_scenario(
        canonical,
        mentions,
        winter,
        spring,
        summer,
        autumn,
        note
    )
    dom = dominant_season(winter, spring, summer, autumn)

    feat = QgsFeature(seasonal_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(place["lon"], place["lat"])))
    feat.setAttributes([
        canonical,
        mentions,
        winter,
        spring,
        summer,
        autumn,
        dom,
        scenario,
        round(shares["summer"], 3),
        round(shares["winter"], 3),
        normalize_spaces(note)
    ])
    provider.addFeature(feat)

    normalized_rows.append({
        "place": canonical,
        "lon": place["lon"],
        "lat": place["lat"],
        "mentions": mentions,
        "winter": winter,
        "spring": spring,
        "summer": summer,
        "autumn": autumn,
        "dominant": dom,
        "scenario": scenario,
        "summer_share": round(shares["summer"], 3),
        "winter_share": round(shares["winter"], 3),
        "note": normalize_spaces(note)
    })

seasonal_wgs.updateExtents()

if seasonal_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одной точки. Проверь CSV и координатный справочник.")


with open(OUT_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "place",
        "lon",
        "lat",
        "mentions",
        "winter",
        "spring",
        "summer",
        "autumn",
        "dominant",
        "scenario",
        "summer_share",
        "winter_share",
        "note"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(
        sorted(
            normalized_rows,
            key=lambda x: x["mentions"],
            reverse=True
        )
    )

print(f"Нормализованная таблица сезонных сценариев сохранена: {OUT_NORMALIZED_CSV}")
print(f"Создано объектов: {seasonal_wgs.featureCount()}")

if unknown_rows:
    print("Не распознаны объекты:")
    for item in unknown_rows:
        print(" -", item)


# ============================================================
# 8. СОЗДАНИЕ ЛИНИЙ СЕЗОННЫХ СЦЕНАРИЕВ
# ============================================================

scenario_routes_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Сценарные связки, WGS84",
    "memory"
)

route_provider = scenario_routes_wgs.dataProvider()
route_provider.addAttributes([
    QgsField("route_name", QVariant.String),
    QgsField("scenario", QVariant.String),
])
scenario_routes_wgs.updateFields()


def add_scenario_route(route_name, scenario, places):
    points = []

    for p in places:
        canonical, place = match_place(p)

        if place is None:
            print(f"Не найдена точка сценарной линии: {p}")
            continue

        points.append(QgsPointXY(place["lon"], place["lat"]))

    if len(points) < 2:
        return

    feat = QgsFeature(scenario_routes_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPolylineXY(points))
    feat.setAttributes([
        route_name,
        scenario
    ])
    route_provider.addFeature(feat)


add_scenario_route(
    "Круглогодичное центральное ядро",
    "Круглогодичное туристское ядро",
    [
        "Казанский Кремль",
        "Мечеть Кул-Шариф",
        "Улица Баумана",
        "Площадь Тукая",
        "Старо-Татарская слобода",
        "Озеро Кабан"
    ]
)

add_scenario_route(
    "Летний водно-прогулочный сценарий",
    "Летний водно-прогулочный сценарий",
    [
        "Казанский Кремль",
        "Кремлёвская набережная",
        "Центр семьи «Казан»",
        "Мост Миллениум",
        "Озеро Кабан",
        "Набережная озера Кабан"
    ]
)

add_scenario_route(
    "Зимний семейно-закрытый сценарий",
    "Зимний / закрытый семейный сценарий",
    [
        "ТЦ «Кольцо»",
        "Театр кукол «Экият»",
        "Аквапарк «Ривьера»",
        "Казанский океанариум"
    ]
)

add_scenario_route(
    "Событийно-сервисный сценарий",
    "Событийно-сервисный сценарий",
    [
        "Музей чак-чака",
        "Туган Авылым",
        "Театр кукол «Экият»",
        "Казанский цирк"
    ]
)

scenario_routes_wgs.updateExtents()


# ============================================================
# 9. ПЕРЕПРОЕЦИРОВАНИЕ
# ============================================================

seasonal_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": seasonal_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
seasonal_layer.setName("Сезонные туристские сценарии")


scenario_routes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": scenario_routes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
scenario_routes_layer.setName("Сценарные связки")


# ============================================================
# 10. ПОДПИСИ-СНОСКИ
# ============================================================

callout_lines_layer = QgsVectorLayer(
    f"LineString?crs={TARGET_CRS.authid()}",
    "Линии-сноски к подписям",
    "memory"
)

callout_provider = callout_lines_layer.dataProvider()
callout_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("mentions", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи сезонных объектов",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("mentions", QVariant.Int),
    QgsField("scenario", QVariant.String),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


features_sorted = sorted(
    list(seasonal_layer.getFeatures()),
    key=lambda f: int(f["mentions"]),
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
        f["place"],
        int(f["mentions"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(
        QgsGeometry.fromPointXY(label_point)
    )
    label_feat.setAttributes([
        f["place"],
        int(f["mentions"]),
        f["scenario"],
        f'{f["place"]} — {f["dominant"]}'
    ])
    labels_provider.addFeature(label_feat)


callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 11. СТИЛИЗАЦИЯ
# ============================================================

def scenario_color(scenario):
    if scenario == "Круглогодичное туристское ядро":
        return ALL_YEAR_COLOR

    if scenario == "Летний водно-прогулочный сценарий":
        return SUMMER_COLOR

    if scenario == "Зимний / закрытый семейный сценарий":
        return WINTER_COLOR

    if scenario == "Событийно-сервисный сценарий":
        return EVENT_COLOR

    return MIXED_COLOR


def create_season_symbol(color_rgb, min_mentions, max_mentions):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color_rgb, POINT_ALPHA),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": "0.18",
        "outline_style": "solid",
        "size": "3"
    })

    expression = (
        f'scale_linear("mentions", {min_mentions}, {max_mentions}, '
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


def style_seasonal_points(layer):
    mentions_values = [
        int(f["mentions"])
        for f in layer.getFeatures()
        if f["mentions"] is not None
    ]

    min_mentions = min(mentions_values) if mentions_values else 1
    max_mentions = max(mentions_values) if mentions_values else 100

    scenario_order = [
        "Круглогодичное туристское ядро",
        "Летний водно-прогулочный сценарий",
        "Зимний / закрытый семейный сценарий",
        "Событийно-сервисный сценарий",
        "Смешанный / межсезонный сценарий",
    ]

    categories = []

    for scenario in scenario_order:
        categories.append(
            QgsRendererCategory(
                scenario,
                create_season_symbol(
                    scenario_color(scenario),
                    min_mentions,
                    max_mentions
                ),
                scenario
            )
        )

    renderer = QgsCategorizedSymbolRenderer("scenario", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_scenario_routes(layer):
    categories = []

    scenario_order = [
        "Круглогодичное туристское ядро",
        "Летний водно-прогулочный сценарий",
        "Зимний / закрытый семейный сценарий",
        "Событийно-сервисный сценарий",
    ]

    for scenario in scenario_order:
        symbol = QgsLineSymbol.createSimple({
            "color": with_alpha(scenario_color(scenario), ROUTE_LINE_ALPHA),
            "width": ROUTE_LINE_WIDTH,
            "line_style": "dash" if scenario != "Круглогодичное туристское ядро" else "solid"
        })

        categories.append(
            QgsRendererCategory(
                scenario,
                symbol,
                scenario
            )
        )

    renderer = QgsCategorizedSymbolRenderer("scenario", categories)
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


style_seasonal_points(seasonal_layer)
style_scenario_routes(scenario_routes_layer)
style_callout_lines(callout_lines_layer)
style_labels(labels_layer)


# ============================================================
# 12. ПРОЕКТ, ПОДЛОЖКА, ГРАНИЦА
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

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(scenario_routes_layer)
project.addMapLayer(callout_lines_layer)
project.addMapLayer(seasonal_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 13. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "central_seasonal":
    extent = extent_from_wgs84(
        49.085, 55.765,
        49.150, 55.820
    )
    extent.grow(600)

elif EXTENT_MODE == "wide":
    extent = extent_from_wgs84(
        48.940, 55.755,
        49.210, 55.830
    )
    extent.grow(850)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

else:
    extent = seasonal_layer.extent()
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
    layout_name = "Карта 6. Сезонные туристские сценарии"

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
    title.setText("Карта 6. Сезонные туристские сценарии Казани")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "По результатам анализа туристских отзывов: летние, зимние, круглогодичные и смешанные сценарии"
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
        QgsLayoutSize(90, 130, QgsUnitTypes.LayoutMillimeters)
    )

    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(map_item)

    set_scalebar_units_km(scalebar)

    scalebar.setNumberOfSegments(3)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(1)
    scalebar.setUnitLabel("км")
    scalebar.applyDefaultSize()

    try:
        scalebar.setFont(QFont("Arial", 8))
        scalebar.setFontColor(qcolor(TEXT_COLOR))
    except Exception:
        pass

    layout.addLayoutItem(scalebar)
    scalebar.attemptMove(
        QgsLayoutPoint(320, 160, QgsUnitTypes.LayoutMillimeters)
    )

    insight = QgsLayoutItemLabel(layout)
    insight.setText(
        "Краткие выводы:\n"
        "• Кремль, Баумана и Кул-Шариф формируют круглогодичное ядро;\n"
        "• летом усиливаются водно-прогулочные объекты: Кабан, набережные, Чаша;\n"
        "• зимой заметнее закрытые и семейные сценарии: Ривьера, океанариум, ТЦ;\n"
        "• весна и осень выражены слабее и чаще выступают как межсезонье."
    )
    insight.setFont(QFont("Arial", 8))
    set_layout_label_color(insight, TEXT_COLOR)
    insight.adjustSizeToText()
    layout.addLayoutItem(insight)

    insight.attemptMove(
        QgsLayoutPoint(320, 185, QgsUnitTypes.LayoutMillimeters)
    )

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: сезонность определена по распределению упоминаний объектов в отзывах. "
        "Цвет показывает тип сезонного сценария, размер круга — общую частоту упоминаний. "
        f"Отображено объектов: {seasonal_layer.featureCount()}. "
        "Сценарные линии показывают условные связки, а не точные маршруты."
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


print("Готово. Карта сезонных туристских сценариев создана.")
print(f"Папка проекта: {BASE_DIR}")