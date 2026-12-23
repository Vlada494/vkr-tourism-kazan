# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 7. Локальное восприятие горожан
#
# Исправление:
# - тёмные кружки категории "Чужие / избегаемые территории"
#   сделаны меньше, чем остальные точки;
# - прозрачные ареалы остаются прежнего размера;
# - визуально тёмные точки больше не выглядят как вся зона.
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_7_local_perception")
BASE_DIR.mkdir(parents=True, exist_ok=True)

LOCAL_CSV = BASE_DIR / "local_perception_places.csv"

OUT_PNG = str(BASE_DIR / "map_7_local_perception_fixed_dark_points.png")
OUT_PDF = str(BASE_DIR / "map_7_local_perception_fixed_dark_points.pdf")
OUT_NORMALIZED_CSV = BASE_DIR / "local_perception_places_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
    Path(r"C:\GIS\Kazan_map_1_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_1\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_2_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_3_overlay_final\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_4_reviews\kazan_boundary.geojson"),
]

DOWNLOAD_BOUNDARY_IF_MISSING = True

BOUNDARY_SEARCH_QUERIES = [
    "Казань, Республика Татарстан, Россия",
    "Kazan, Tatarstan, Russia"
]

TARGET_CRS = QgsCoordinateReferenceSystem("EPSG:32639")

# local_wide — центр + основные районы.
# central_local — только центр и ближние локальные зоны.
# city — вся Казань по границе.
EXTENT_MODE = "local_wide"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.14

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

LABEL_TOP_N = 24

LABEL_OFFSET_M = 1050
LABEL_VERTICAL_STEP_M = 165
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3, 4, -4,
    5, -5, 6, -6, 7, -7, 8, -8,
    9, -9, 10, -10, 11, -11, 12
]

CALLOUT_LINE_ALPHA = 105
CALLOUT_LINE_WIDTH = "0.16"

USER_AGENT = "VKR-Kazan-QGIS-Local-Perception-Map/1.0 student research"


# ============================================================
# 2. ПАЛИТРА И СТИЛЬ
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

CATEGORY_COLORS = {
    "Свои / комфортные места": PALETTE["teal"],
    "Проблемные / дискомфортные зоны": PALETTE["terracotta"],
    "Чужие / избегаемые территории": PALETTE["chocolate"],
    "Локальный потенциал": PALETTE["mustard"],
    "Третьи места": PALETTE["camel"],
    "Туристически перегруженные места": PALETTE["burnt_orange"],
    "Зоны ограничения": PALETTE["warm_beige"],
}

CATEGORY_ORDER = [
    "Свои / комфортные места",
    "Проблемные / дискомфортные зоны",
    "Чужие / избегаемые территории",
    "Локальный потенциал",
    "Третьи места",
    "Туристически перегруженные места",
    "Зоны ограничения",
]

# Главное исправление:
# тёмные точки категории "Чужие / избегаемые территории"
# уменьшаются отдельно от прозрачных ареалов.
CATEGORY_SIZE_FACTORS = {
    "Свои / комфортные места": 1.00,
    "Проблемные / дискомфортные зоны": 1.00,
    "Чужие / избегаемые территории": 0.58,
    "Локальный потенциал": 1.00,
    "Третьи места": 1.00,
    "Туристически перегруженные места": 1.00,
    "Зоны ограничения": 0.75,
}

CATEGORY_ALPHA = {
    "Свои / комфортные места": 215,
    "Проблемные / дискомфортные зоны": 215,
    "Чужие / избегаемые территории": 220,
    "Локальный потенциал": 215,
    "Третьи места": 215,
    "Туристически перегруженные места": 215,
    "Зоны ограничения": 170,
}

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_ALPHA = 215
ZONE_ALPHA = 40
ZONE_OUTLINE_ALPHA = 95

POINT_MIN_SIZE = 2.0
POINT_MAX_SIZE = 6.2

CALLOUT_LINE_COLOR = PALETTE["chocolate"]


# ============================================================
# 3. ИСХОДНЫЕ ДАННЫЕ
# ============================================================

SAMPLE_LOCAL_PLACES = [
    {
        "place": "Лядской сад",
        "lon": 49.1326,
        "lat": 55.7909,
        "category": "Свои / комфортные места",
        "strength": 4,
        "radius_m": 520,
        "source": "интервью, ментальные карты",
        "note": "спокойствие, малоэтажная среда, прогулки, кафе, локальная ценность"
    },
    {
        "place": "Улицы Волкова и Чехова",
        "lon": 49.1348,
        "lat": 55.7895,
        "category": "Свои / комфортные места",
        "strength": 4,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "тихие улицы, кофейни, мало машин, локальный центр комфорта"
    },
    {
        "place": "Озеро Кабан",
        "lon": 49.1195,
        "lat": 55.7758,
        "category": "Свои / комфортные места",
        "strength": 4,
        "radius_m": 700,
        "source": "интервью, ментальные карты",
        "note": "приятная прогулочная зона, вода, набережная"
    },
    {
        "place": "Старо-Татарская слобода",
        "lon": 49.1158,
        "lat": 55.7808,
        "category": "Свои / комфортные места",
        "strength": 3,
        "radius_m": 700,
        "source": "интервью, ментальные карты",
        "note": "историческая среда, прогулочный сценарий"
    },
    {
        "place": "Парк Горького",
        "lon": 49.1490,
        "lat": 55.7987,
        "category": "Свои / комфортные места",
        "strength": 3,
        "radius_m": 800,
        "source": "интервью, ментальные карты",
        "note": "спокойствие, прогулки, спорт"
    },
    {
        "place": "НКЦ / Национальная библиотека",
        "lon": 49.1330,
        "lat": 55.7975,
        "category": "Свои / комфортные места",
        "strength": 3,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "виды, современное общественное пространство"
    },
    {
        "place": "Кремлёвская набережная",
        "lon": 49.1110,
        "lat": 55.8033,
        "category": "Свои / комфортные места",
        "strength": 3,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "прогулки у воды, видовой маршрут"
    },
    {
        "place": "Центр семьи «Казан»",
        "lon": 49.1065,
        "lat": 55.8128,
        "category": "Свои / комфортные места",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью, ментальные карты",
        "note": "место у воды, видовая точка"
    },
    {
        "place": "Парк Урицкого",
        "lon": 49.0825,
        "lat": 55.8265,
        "category": "Свои / комфортные места",
        "strength": 2,
        "radius_m": 700,
        "source": "интервью",
        "note": "приятное место прогулок в Московском районе"
    },
    {
        "place": "ДК Химиков",
        "lon": 49.0738,
        "lat": 55.8314,
        "category": "Свои / комфортные места",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью",
        "note": "локальная точка Московского района"
    },

    {
        "place": "Улица Баумана",
        "lon": 49.1160,
        "lat": 55.7895,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 4,
        "radius_m": 600,
        "source": "интервью, ментальные карты",
        "note": "шум, грязь, много людей, туристская перегрузка"
    },
    {
        "place": "Площадь Тукая / ТЦ «Кольцо»",
        "lon": 49.1235,
        "lat": 55.7868,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 4,
        "radius_m": 550,
        "source": "интервью, ментальные карты",
        "note": "переполненный узел, неудобные переходы, шум"
    },
    {
        "place": "ЖД вокзал — Центральный рынок",
        "lon": 49.1000,
        "lat": 55.7890,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 4,
        "radius_m": 750,
        "source": "интервью, ментальные карты",
        "note": "некомфортная среда, ощущение небезопасности"
    },
    {
        "place": "Булак",
        "lon": 49.1115,
        "lat": 55.7868,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 3,
        "radius_m": 600,
        "source": "интервью, ментальные карты",
        "note": "частые светофоры, неудобная связность"
    },
    {
        "place": "Речной порт",
        "lon": 49.0956,
        "lat": 55.7805,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 3,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "вечером темно и некомфортно"
    },
    {
        "place": "Проспект Победы",
        "lon": 49.2050,
        "lat": 55.7505,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 3,
        "radius_m": 900,
        "source": "интервью, ментальные карты",
        "note": "неудобное метро, переходы, ощущение небезопасности"
    },
    {
        "place": "Лесополоса у Аделя Кутуя",
        "lon": 49.1800,
        "lat": 55.7820,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 2,
        "radius_m": 650,
        "source": "интервью",
        "note": "неприятный повседневный маршрут, плохая связность"
    },
    {
        "place": "Остановка Татарстан — Речпорт",
        "lon": 49.1110,
        "lat": 55.7765,
        "category": "Проблемные / дискомфортные зоны",
        "strength": 2,
        "radius_m": 650,
        "source": "интервью",
        "note": "днём архитектура, вечером небезопасная зона"
    },

    {
        "place": "Авиастроительный район",
        "lon": 49.0820,
        "lat": 55.8580,
        "category": "Чужие / избегаемые территории",
        "strength": 4,
        "radius_m": 1300,
        "source": "интервью, ментальные карты",
        "note": "далеко, странный контингент, отдельный город"
    },
    {
        "place": "Азино",
        "lon": 49.2220,
        "lat": 55.7700,
        "category": "Чужие / избегаемые территории",
        "strength": 3,
        "radius_m": 1300,
        "source": "интервью, ментальные карты",
        "note": "жилой массив, не ассоциируется с Казанью"
    },
    {
        "place": "Дербышки",
        "lon": 49.2670,
        "lat": 55.8270,
        "category": "Чужие / избегаемые территории",
        "strength": 3,
        "radius_m": 1200,
        "source": "интервью, ментальные карты",
        "note": "далеко, непонятно, делать нечего"
    },
    {
        "place": "Юдино — Лебяжье",
        "lon": 48.9500,
        "lat": 55.8250,
        "category": "Чужие / избегаемые территории",
        "strength": 2,
        "radius_m": 1400,
        "source": "интервью, ментальные карты",
        "note": "ментальная граница города, дальняя периферия"
    },

    {
        "place": "Урам",
        "lon": 49.1495,
        "lat": 55.8030,
        "category": "Локальный потенциал",
        "strength": 3,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "активный отдых, молодёжное пространство"
    },
    {
        "place": "Горкинско-Ометьевский лес",
        "lon": 49.1760,
        "lat": 55.7585,
        "category": "Локальный потенциал",
        "strength": 3,
        "radius_m": 1000,
        "source": "интервью, ментальные карты",
        "note": "зелёная зона, сценарий второго дня"
    },
    {
        "place": "Арт Сити",
        "lon": 49.1760,
        "lat": 55.7885,
        "category": "Локальный потенциал",
        "strength": 3,
        "radius_m": 700,
        "source": "интервью, ментальные карты",
        "note": "фудкорт, спорт, новая городская среда"
    },
    {
        "place": "Патриса Лумумбы",
        "lon": 49.1765,
        "lat": 55.7925,
        "category": "Локальный потенциал",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью",
        "note": "историческая каменная застройка"
    },
    {
        "place": "Московский рынок",
        "lon": 49.0765,
        "lat": 55.8125,
        "category": "Локальный потенциал",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью",
        "note": "новое пространство с фудкортом после реновации"
    },
    {
        "place": "Фабрика Алафузова",
        "lon": 49.0758,
        "lat": 55.8006,
        "category": "Локальный потенциал",
        "strength": 2,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "историко-индустриальная среда Кировского района"
    },
    {
        "place": "КГАСУ",
        "lon": 49.1395,
        "lat": 55.7895,
        "category": "Локальный потенциал",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью, ментальные карты",
        "note": "локальный учебный ориентир"
    },
    {
        "place": "Чёрное озеро",
        "lon": 49.1190,
        "lat": 55.7940,
        "category": "Локальный потенциал",
        "strength": 2,
        "radius_m": 600,
        "source": "интервью",
        "note": "тихий центр, потенциал маршрута второго дня"
    },

    {
        "place": "Смена",
        "lon": 49.1117,
        "lat": 55.7908,
        "category": "Третьи места",
        "strength": 3,
        "radius_m": 500,
        "source": "интервью, ментальные карты",
        "note": "арт-пространство, выставки, кафе"
    },
    {
        "place": "Профсоюзная улица",
        "lon": 49.1198,
        "lat": 55.7928,
        "category": "Третьи места",
        "strength": 3,
        "radius_m": 500,
        "source": "интервью",
        "note": "бары и ночная городская жизнь"
    },
    {
        "place": "Чеховский рынок",
        "lon": 49.1382,
        "lat": 55.7896,
        "category": "Третьи места",
        "strength": 2,
        "radius_m": 450,
        "source": "интервью",
        "note": "кофейни, еда, повседневная локальная точка"
    },
    {
        "place": "Арт-центр / фудкорт Арт Сити",
        "lon": 49.1775,
        "lat": 55.7888,
        "category": "Третьи места",
        "strength": 2,
        "radius_m": 450,
        "source": "интервью",
        "note": "еда, спорт, локальные сервисы"
    },

    {
        "place": "Кремль",
        "lon": 49.1064,
        "lat": 55.7985,
        "category": "Туристически перегруженные места",
        "strength": 3,
        "radius_m": 650,
        "source": "интервью, ментальные карты",
        "note": "символ города, в сезон усиливается поток"
    },
    {
        "place": "Кремлёвская улица",
        "lon": 49.1140,
        "lat": 55.7935,
        "category": "Туристически перегруженные места",
        "strength": 2,
        "radius_m": 500,
        "source": "интервью",
        "note": "красивая улица, воспринимается как туристическая"
    },
    {
        "place": "Площадь Свободы",
        "lon": 49.1235,
        "lat": 55.7955,
        "category": "Туристически перегруженные места",
        "strength": 2,
        "radius_m": 450,
        "source": "интервью",
        "note": "туристическая и событийная зона центра"
    },

    {
        "place": "Мега / Проспект Победы",
        "lon": 49.2070,
        "lat": 55.7510,
        "category": "Зоны ограничения",
        "strength": 2,
        "radius_m": 850,
        "source": "интервью",
        "note": "повседневная торговая и транспортная зона"
    },
    {
        "place": "Казань Молл",
        "lon": 49.1280,
        "lat": 55.7750,
        "category": "Зоны ограничения",
        "strength": 2,
        "radius_m": 500,
        "source": "интервью",
        "note": "торговый центр, повседневный сервисный объект"
    },
]


if not LOCAL_CSV.exists():
    with open(LOCAL_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "place",
                "lon",
                "lat",
                "category",
                "strength",
                "radius_m",
                "source",
                "note"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_LOCAL_PLACES)

    print(f"Создан пример CSV: {LOCAL_CSV}")
else:
    print(f"Используется существующий CSV: {LOCAL_CSV}")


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
# 6. СОЗДАНИЕ ТОЧЕЧНОГО СЛОЯ
# ============================================================

local_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Локальное восприятие горожан, WGS84",
    "memory"
)

provider = local_wgs.dataProvider()
provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("category", QVariant.String),
    QgsField("strength", QVariant.Int),
    QgsField("radius_m", QVariant.Double),
    QgsField("source", QVariant.String),
    QgsField("note", QVariant.String),
])
local_wgs.updateFields()


rows = read_csv_rows(LOCAL_CSV)
normalized_rows = []

for row in rows:
    place = get_row_value(row, ["place", "место", "name", "название"], "")
    lon = parse_number(get_row_value(row, ["lon", "longitude", "долгота"], None), None)
    lat = parse_number(get_row_value(row, ["lat", "latitude", "широта"], None), None)
    category = get_row_value(row, ["category", "категория", "type", "тип"], "")
    strength = parse_int(get_row_value(row, ["strength", "сила", "mentions", "частота"], 1), 1)
    radius_m = parse_number(get_row_value(row, ["radius_m", "radius", "радиус"], 600), 600)
    source = get_row_value(row, ["source", "источник"], "")
    note = get_row_value(row, ["note", "комментарий", "описание"], "")

    if not place or lon is None or lat is None:
        continue

    if category not in CATEGORY_COLORS:
        category = "Локальный потенциал"

    feat = QgsFeature(local_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    feat.setAttributes([
        normalize_spaces(place),
        category,
        strength,
        radius_m,
        normalize_spaces(source),
        normalize_spaces(note),
    ])
    provider.addFeature(feat)

    normalized_rows.append({
        "place": normalize_spaces(place),
        "lon": lon,
        "lat": lat,
        "category": category,
        "strength": strength,
        "radius_m": radius_m,
        "source": normalize_spaces(source),
        "note": normalize_spaces(note),
    })

local_wgs.updateExtents()

if local_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одной точки. Проверь CSV.")


with open(OUT_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "place",
        "lon",
        "lat",
        "category",
        "strength",
        "radius_m",
        "source",
        "note",
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_rows)

print(f"Нормализованная таблица сохранена: {OUT_NORMALIZED_CSV}")
print(f"Создано локальных объектов: {local_wgs.featureCount()}")


# ============================================================
# 7. ПЕРЕПРОЕЦИРОВАНИЕ
# ============================================================

local_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": local_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
local_layer.setName("Локальное восприятие горожан")


# ============================================================
# 8. СОЗДАНИЕ ЗОН ВОСПРИЯТИЯ
# ============================================================

zones_layer = QgsVectorLayer(
    f"Polygon?crs={TARGET_CRS.authid()}",
    "Ареалы локального восприятия",
    "memory"
)

zones_provider = zones_layer.dataProvider()
zones_provider.addAttributes(local_layer.fields())
zones_layer.updateFields()

for f in local_layer.getFeatures():
    radius_m = parse_number(f["radius_m"], 600)
    geom = f.geometry().buffer(radius_m, 36)

    feat = QgsFeature(zones_layer.fields())
    feat.setGeometry(geom)
    feat.setAttributes(f.attributes())
    zones_provider.addFeature(feat)

zones_layer.updateExtents()


# ============================================================
# 9. ПОДПИСИ-СНОСКИ
# ============================================================

callout_lines_layer = QgsVectorLayer(
    f"LineString?crs={TARGET_CRS.authid()}",
    "Линии-сноски к подписям",
    "memory"
)

callout_provider = callout_lines_layer.dataProvider()
callout_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("strength", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи локальных объектов",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("category", QVariant.String),
    QgsField("strength", QVariant.Int),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


features_sorted = sorted(
    list(local_layer.getFeatures()),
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
        f["place"],
        int(f["strength"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(
        QgsGeometry.fromPointXY(label_point)
    )
    label_feat.setAttributes([
        f["place"],
        f["category"],
        int(f["strength"]),
        f'{f["place"]}'
    ])
    labels_provider.addFeature(label_feat)

callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 10. СТИЛИЗАЦИЯ
# ============================================================

def create_point_symbol(color_rgb, min_strength, max_strength, size_factor=1.0, alpha=POINT_ALPHA):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color_rgb, alpha),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": CIRCLE_OUTLINE_WIDTH,
        "outline_style": "solid",
        "size": "3"
    })

    # Размер точки масштабируется по strength,
    # а затем дополнительно умножается на size_factor.
    expression = (
        f'scale_linear("strength", {min_strength}, {max_strength}, '
        f'{POINT_MIN_SIZE}, {POINT_MAX_SIZE}) * {size_factor}'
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


def style_local_points(layer):
    strength_values = [
        int(f["strength"])
        for f in layer.getFeatures()
        if f["strength"] is not None
    ]

    min_strength = min(strength_values) if strength_values else 1
    max_strength = max(strength_values) if strength_values else 4

    categories = []

    for category in CATEGORY_ORDER:
        color = CATEGORY_COLORS[category]
        size_factor = CATEGORY_SIZE_FACTORS.get(category, 1.0)
        alpha = CATEGORY_ALPHA.get(category, POINT_ALPHA)

        categories.append(
            QgsRendererCategory(
                category,
                create_point_symbol(
                    color,
                    min_strength,
                    max_strength,
                    size_factor=size_factor,
                    alpha=alpha
                ),
                category
            )
        )

    renderer = QgsCategorizedSymbolRenderer("category", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_zones(layer):
    categories = []

    for category in CATEGORY_ORDER:
        color = CATEGORY_COLORS[category]

        symbol = QgsFillSymbol.createSimple({
            "color": with_alpha(color, ZONE_ALPHA),
            "outline_color": with_alpha(color, ZONE_OUTLINE_ALPHA),
            "outline_width": "0.12"
        })

        categories.append(
            QgsRendererCategory(
                category,
                symbol,
                category
            )
        )

    renderer = QgsCategorizedSymbolRenderer("category", categories)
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


style_zones(zones_layer)
style_local_points(local_layer)
style_callout_lines(callout_lines_layer)
style_labels(labels_layer)


# ============================================================
# 11. ПРОЕКТ, ПОДЛОЖКА, ГРАНИЦА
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

project.addMapLayer(zones_layer)

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(callout_lines_layer)
project.addMapLayer(local_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 12. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "central_local":
    extent = extent_from_wgs84(
        49.070, 55.760,
        49.185, 55.825
    )
    extent.grow(700)

elif EXTENT_MODE == "local_wide":
    extent = extent_from_wgs84(
        48.930, 55.735,
        49.285, 55.870
    )
    extent.grow(1000)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

else:
    extent = local_layer.extent()
    extent.grow(1500)

try:
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().refresh()
except Exception:
    pass


# ============================================================
# 13. МАКЕТ И ЭКСПОРТ
# ============================================================

if EXPORT_LAYOUT:
    layout_name = "Карта 7. Локальное восприятие горожан"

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
    title.setText("Карта 7. Локальное восприятие горожан")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "По результатам интервью и ментальных карт: комфортные, проблемные, чужие и потенциальные пространства"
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
            zones_layer,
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
        QgsLayoutPoint(320, 160, QgsUnitTypes.LayoutMillimeters)
    )

    insight = QgsLayoutItemLabel(layout)
    insight.setText(
        "Краткие выводы:\n"
        "• комфортные места связаны с водой, зелёными зонами и тихим центром;\n"
        "• дискомфорт концентрируется в перегруженных узлах и транзитных территориях;\n"
        "• чужие территории воспринимаются как дальние и слабо освоенные;\n"
        "• зоны потенциала могут стать основой маршрутов второго дня."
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
        "Метод: точки и зоны сформированы по результатам полуструктурированных интервью и ментальных карт. "
        "Цвет показывает тип локального восприятия, размер круга — силу/повторяемость упоминания, "
        "полупрозрачный ареал — ориентировочную зону восприятия. "
        "Тёмные точки категории «чужие / избегаемые территории» уменьшены для читаемости. "
        f"Отображено объектов: {local_layer.featureCount()}."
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


print("Готово. Карта локального восприятия создана с уменьшенными тёмными точками.")
print(f"Папка проекта: {BASE_DIR}")