# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 3. Наложение официальных и коммерческих маршрутов Казани
# Финальная читаемая версия
#
# Исправления:
# 1) слой совпадения сделан главным;
# 2) точки только официального и только коммерческого слоя уменьшены и приглушены;
# 3) точки совпадения чуть крупнее и ярче;
# 4) линии маршрутов тонкие и полупрозрачные;
# 5) граница города тоньше и менее активная;
# 6) основной экстент — центральное туристское ядро;
# 7) легенда сокращена;
# 8) масштабная линейка переведена в километры;
# 9) частотность сохраняется в таблице, но не перегружает карту размерными кругами.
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
    QgsGraduatedSymbolRenderer,
    QgsRendererRange,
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_3_overlay_final")
BASE_DIR.mkdir(parents=True, exist_ok=True)

OFFICIAL_POINTS_CSV_CANDIDATES = [
    Path(r"C:\GIS\Kazan_map_1_palette\official_route_points.csv"),
    Path(r"C:\GIS\Kazan_map_1\official_route_points.csv"),
    Path(r"C:\GIS\Kazan_map_3_overlay_palette\official_route_points.csv"),
    BASE_DIR / "official_route_points.csv",
]

COMMERCIAL_CSV_CANDIDATES = [
    Path(r"C:\GIS\Kazan_map_2_palette\commercial_excursions.csv"),
    Path(r"C:\GIS\Kazan_map_2\commercial_excursions.csv"),
    Path(r"C:\GIS\Kazan_map_3_overlay_palette\commercial_excursions.csv"),
    BASE_DIR / "commercial_excursions.csv",
]

OFFICIAL_POINTS_CSV = None
COMMERCIAL_CSV = None

for candidate in OFFICIAL_POINTS_CSV_CANDIDATES:
    if candidate.exists():
        OFFICIAL_POINTS_CSV = candidate
        break

for candidate in COMMERCIAL_CSV_CANDIDATES:
    if candidate.exists():
        COMMERCIAL_CSV = candidate
        break

DEFAULT_OFFICIAL_POINTS_CSV = BASE_DIR / "official_route_points.csv"
DEFAULT_COMMERCIAL_CSV = BASE_DIR / "commercial_excursions.csv"

OUT_PNG = str(BASE_DIR / "map_3_overlay_final_readable.png")
OUT_PDF = str(BASE_DIR / "map_3_overlay_final_readable.pdf")

OUT_OBJECTS_CSV = BASE_DIR / "map_3_overlap_objects.csv"
OUT_UNKNOWN_COMMERCIAL_CSV = BASE_DIR / "map_3_unknown_commercial_points.csv"
OUT_OFFICIAL_USED_CSV = BASE_DIR / "map_3_official_points_used.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
    Path(r"C:\GIS\Kazan_map_1_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_1\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_2_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_2\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_3_overlay_palette\kazan_boundary.geojson"),
    Path(r"C:\GIS\Kazan_map_3\kazan_boundary.geojson"),
]

DOWNLOAD_BOUNDARY_IF_MISSING = True

BOUNDARY_SEARCH_QUERIES = [
    "Казань, Республика Татарстан, Россия",
    "Kazan, Tatarstan, Russia"
]

TARGET_CRS = QgsCoordinateReferenceSystem("EPSG:32639")

# central_core — основной вариант для читаемой карты.
# city — вся Казань.
# city_and_routes — Казань + выездные направления.
# routes — все маршруты по их экстенту.
EXTENT_MODE = "central_core"

# Буфер для коридоров наложения маршрутов.
OVERLAP_BUFFER_M = 150

# Подписи лучше отключить для чистой карты.
ENABLE_LABELS = False
LABEL_MIN_TOTAL_MENTIONS = 6

# Для читаемости городской структуры лучше оставить True.
# Если нужна полностью палитровая карта без подложки — False.
USE_BASEMAP = True
BASEMAP_OPACITY = 0.16

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

USER_AGENT = "VKR-Kazan-QGIS-Overlay-Final/1.0 student research"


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

OFFICIAL_ROUTE_COLOR = PALETTE["olive"]
COMMERCIAL_ROUTE_COLOR = PALETTE["burnt_orange"]
OVERLAP_CORRIDOR_COLOR = PALETTE["mustard"]

OBJECT_OFFICIAL_ONLY_COLOR = PALETTE["camel"]
OBJECT_COMMERCIAL_ONLY_COLOR = PALETTE["terracotta"]
OBJECT_BOTH_COLOR = PALETTE["teal"]

# Тонкая белая обводка кругов.
CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.15"

# Прозрачность точек по смысловой важности.
POINT_ALPHA_OFFICIAL_ONLY = 130
POINT_ALPHA_COMMERCIAL_ONLY = 160
POINT_ALPHA_BOTH = 230

# Фиксированные размеры точек.
# Главный слой — совпадение — немного крупнее и ярче.
FIXED_OFFICIAL_ONLY_SIZE = 1.10
FIXED_COMMERCIAL_ONLY_SIZE = 1.20
FIXED_BOTH_SIZE = 1.85


# ============================================================
# 3. FALLBACK-ДАННЫЕ, ЕСЛИ НЕТ CSV
# ============================================================

FALLBACK_OFFICIAL_POINTS = [
    [1, "Первый раз в Казани", "Обзорные маршруты", 1, "Казанский Кремль", 55.7985, 49.1064, "fallback"],
    [1, "Первый раз в Казани", "Обзорные маршруты", 2, "Мечеть Кул-Шариф", 55.7980, 49.1052, "fallback"],
    [1, "Первый раз в Казани", "Обзорные маршруты", 3, "Улица Баумана", 55.7895, 49.1160, "fallback"],
    [1, "Первый раз в Казани", "Обзорные маршруты", 4, "Площадь Тукая", 55.7869, 49.1228, "fallback"],
    [1, "Первый раз в Казани", "Обзорные маршруты", 5, "Озеро Кабан", 55.7758, 49.1195, "fallback"],

    [2, "Старо-Татарская слобода и Кабан", "Татарская культура", 1, "Театр Камала", 55.7830, 49.1185, "fallback"],
    [2, "Старо-Татарская слобода и Кабан", "Татарская культура", 2, "Озеро Кабан", 55.7758, 49.1195, "fallback"],
    [2, "Старо-Татарская слобода и Кабан", "Татарская культура", 3, "Старо-Татарская слобода", 55.7808, 49.1158, "fallback"],
    [2, "Старо-Татарская слобода и Кабан", "Татарская культура", 4, "Мечеть Аль-Марджани", 55.7797, 49.1188, "fallback"],

    [3, "Казань на воде", "Природно-водные", 1, "Казанский Кремль", 55.7985, 49.1064, "fallback"],
    [3, "Казань на воде", "Природно-водные", 2, "Кремлёвская набережная", 55.8033, 49.1110, "fallback"],
    [3, "Казань на воде", "Природно-водные", 3, "Центр семьи «Казан»", 55.8128, 49.1065, "fallback"],
    [3, "Казань на воде", "Природно-водные", 4, "НКЦ / Национальная библиотека", 55.7975, 49.1330, "fallback"],

    [4, "Вечерняя Казань", "Семейные, романтические и вечерние", 1, "Казанский Кремль", 55.7985, 49.1064, "fallback"],
    [4, "Вечерняя Казань", "Семейные, романтические и вечерние", 2, "Дворец земледельцев", 55.8007, 49.1116, "fallback"],
    [4, "Вечерняя Казань", "Семейные, романтические и вечерние", 3, "Кремлёвская набережная", 55.8033, 49.1110, "fallback"],
    [4, "Вечерняя Казань", "Семейные, романтические и вечерние", 4, "Центр семьи «Казан»", 55.8128, 49.1065, "fallback"],

    [5, "Православная Казань", "Религиозные", 1, "Благовещенский собор", 55.7989, 49.1058, "fallback"],
    [5, "Православная Казань", "Религиозные", 2, "Петропавловский собор", 55.7929, 49.1151, "fallback"],
    [5, "Православная Казань", "Религиозные", 3, "Богоявленский собор", 55.7895, 49.1175, "fallback"],
]


SAMPLE_COMMERCIAL_EXCURSIONS = [
    {
        "platform": "https://experience.tripster.ru",
        "title": "Групповая экскурсия по Казани",
        "price": "1600",
        "rating": "5",
        "reviews": "1153",
        "duration": "3,5 часа",
        "type": "Автобусно-пешеходная",
        "points": "Казанский Кремль; мечеть Кул-Шариф; улица Баумана; Старо-Татарская слобода; озеро Кабан",
        "visits": "19873"
    },
    {
        "platform": "https://experience.tripster.ru",
        "title": "По Казани на микроавтобусе",
        "price": "1799",
        "rating": "5",
        "reviews": "1624",
        "duration": "3,5 часа",
        "type": "Автобусно-пешеходная",
        "points": "Правый берег Казанки; театр кукол Экият; Старо-Татарская слобода; Центр семьи Казан; Казанский Кремль",
        "visits": "8194"
    },
    {
        "platform": "https://experience.tripster.ru",
        "title": "Ночная Казань и катание на колесе обозрения",
        "price": "1900",
        "rating": "5",
        "reviews": "1116",
        "duration": "2,5 часа",
        "type": "Автобусно-пешеходная",
        "points": "Колесо обозрения Вокруг света; Кремлёвская набережная; Центр семьи Казан; Дворец земледельцев; Казанский Кремль; Ак Барс Арена",
        "visits": "19603"
    },
    {
        "platform": "https://experience.tripster.ru",
        "title": "Казань: первые впечатления",
        "price": "8999",
        "rating": "5",
        "reviews": "1286",
        "duration": "3,5 часа",
        "type": "Автомобильная",
        "points": "Старо-Татарская слобода; озеро Кабан; Казанский Кремль; мечеть Кул-Шариф; Центр семьи Казан; театр кукол Экият",
        "visits": "11720"
    },
    {
        "platform": "https://experience.tripster.ru",
        "title": "Экскурсия по эпохам Казани",
        "price": "8990",
        "rating": "5",
        "reviews": "551",
        "duration": "2 часа",
        "type": "Пешком, индивидуальная",
        "points": "мечеть Кул-Шариф; Казанский Кремль; улица Баумана; Петропавловский собор; Старо-Татарская слобода",
        "visits": "4793"
    },
    {
        "platform": "https://www.sputnik8.com/ru",
        "title": "Обзорная экскурсия по Казани",
        "price": "1600",
        "rating": "5",
        "reviews": "6379",
        "duration": "4 часа",
        "type": "Групповая",
        "points": "Старо-Татарская слобода; Казанский Кремль; мечеть Кул-Шариф; Центр семьи Казан; театр Экият; озеро Кабан",
        "visits": "10000+"
    },
    {
        "platform": "https://www.sputnik8.com/ru",
        "title": "Экскурсия в Раифу, Храм всех религий и Свияжск",
        "price": "2800",
        "rating": "5",
        "reviews": "2599",
        "duration": "8 часов",
        "type": "Групповая сборная, на автобусе",
        "points": "Казань; Храм всех религий; Раифский монастырь; Свияжск",
        "visits": "10000+"
    },
    {
        "platform": "https://www.sputnik8.com/ru",
        "title": "Две реки — Два пути: речная экскурсия",
        "price": "2300",
        "rating": "5",
        "reviews": "695",
        "duration": "2 часа",
        "type": "Групповая сборная, на теплоходе",
        "points": "Речной порт; Волга; Казанка; Казанский Кремль; мечеть Кул-Шариф; Центр семьи Казан; Кремлёвская набережная",
        "visits": "5000+"
    },
]


if OFFICIAL_POINTS_CSV is None:
    OFFICIAL_POINTS_CSV = DEFAULT_OFFICIAL_POINTS_CSV

    with open(OFFICIAL_POINTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["route_id", "route_name", "category", "seq", "object_name", "lat", "lon", "url"])
        writer.writerows(FALLBACK_OFFICIAL_POINTS)

    print(f"Создан fallback CSV официальных маршрутов: {OFFICIAL_POINTS_CSV}")
else:
    print(f"Используется CSV официальных маршрутов: {OFFICIAL_POINTS_CSV}")


if COMMERCIAL_CSV is None:
    COMMERCIAL_CSV = DEFAULT_COMMERCIAL_CSV

    with open(COMMERCIAL_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "platform",
                "title",
                "price",
                "rating",
                "reviews",
                "duration",
                "type",
                "points",
                "visits"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_COMMERCIAL_EXCURSIONS)

    print(f"Создан fallback CSV коммерческих экскурсий: {COMMERCIAL_CSV}")
else:
    print(f"Используется CSV коммерческих экскурсий: {COMMERCIAL_CSV}")


# ============================================================
# 4. СПРАВОЧНИК КООРДИНАТ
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


def normalize_spaces(text):
    return re.sub(r"\s+", " ", str(text)).strip()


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


add_place("Казанский Кремль", 49.1064, 55.7985, ["Кремль", "Музей-заповедник Казанский Кремль", "территория Кремля"])
add_place("Мечеть Кул-Шариф", 49.1052, 55.7980, ["Кул-Шариф", "мечеть Кул Шариф"])
add_place("Улица Баумана", 49.1160, 55.7895, ["Баумана", "пешеходная улица Баумана"])
add_place("Старо-Татарская слобода", 49.1158, 55.7808, ["Старо-Татарская", "Старо-Тат. Слобода", "Татарская слобода"])
add_place("Озеро Кабан", 49.1195, 55.7758, ["Кабан", "Нижний Кабан", "Набережная озера Кабан", "набережная Кабана"])
add_place("Кремлёвская набережная", 49.1110, 55.8033, ["Кремлевская набережная", "набережная у Кремля"])
add_place("Дворец земледельцев", 49.1116, 55.8007, ["Дворец земледельцев Казань"])
add_place("Центр семьи «Казан»", 49.1065, 55.8128, ["Центр семьи Казан", "Центр семьи Казань", "Чаша"])
add_place("Театр кукол «Экият»", 49.1366, 55.7790, ["Экият", "театр Экият", "театр кукол Экият"])
add_place("Театр Камала", 49.1185, 55.7830, ["Камала", "театр Камала", "Татарский государственный академический театр имени Галиасгара Камала"])
add_place("Туган Авылым", 49.1343, 55.7792, ["Туган авылым", "Национальный комплекс Туган Авылым"])
add_place("Площадь Тукая", 49.1228, 55.7869, ["Площадь Габдуллы Тукая", "Кольцо", "ТЦ Кольцо"])
add_place("Благовещенский собор", 49.1058, 55.7989, ["Благовещенский собор Казань"])
add_place("Башня Сююмбике", 49.1053, 55.7991, ["Сююмбике", "Башня Сююмбике"])
add_place("Петропавловский собор", 49.1151, 55.7929, ["Петропавловский собор Казань"])
add_place("Богоявленский собор", 49.1175, 55.7895, ["Богоявленская колокольня", "колокольня Богоявленского собора"])
add_place("Мечеть Аль-Марджани", 49.1188, 55.7797, ["Аль-Марджани", "мечеть Марджани"])
add_place("Апанаевская мечеть", 49.1184, 55.7787, ["Апанаевская"])
add_place("Галеевская мечеть", 49.1170, 55.7800, ["Галеевская"])
add_place("Музей чак-чака", 49.1145, 55.7793, ["музей чак чака", "чак-чак"])
add_place("Казанская ратуша", 49.1146, 55.7934, ["Ратуша", "городская ратуша"])
add_place("Купеческие особняки", 49.1160, 55.7850, ["купеческие дома", "купеческие особняки Казани"])
add_place("Кот Казанский", 49.1158, 55.7894, ["памятник коту Казанскому", "кот казанский"])
add_place("Центр Казани", 49.1210, 55.7900, ["центр", "центр Казани", "городской центр"])

add_place("Правый берег Казанки", 49.1320, 55.8120, ["правый берег Казанки", "берег Казанки"])
add_place("Ак Барс Арена", 49.1601, 55.8215, ["Ак Барс арена", "Казань Арена", "стадион Ак Барс"])
add_place("Аквапарк «Ривьера»", 49.1330, 55.8153, ["Ривьера", "аквапарк Ривьера"])
add_place("Колесо обозрения «Вокруг света»", 49.1325, 55.8167, ["Колесо обозрения", "Вокруг света"])
add_place("НКЦ / Национальная библиотека", 49.1330, 55.7975, ["НКЦ", "Национальная библиотека", "НБ РТ"])

add_place("Речной порт", 49.0956, 55.7805, ["порт", "речной порт Казани"])
add_place("Казанка", 49.1280, 55.8060, ["река Казанка"])
add_place("Волга", 49.0600, 55.7700, ["река Волга"])
add_place("Храм всех религий", 48.9558, 55.8038, ["Храм Все", "Храм всех", "Вселенский храм"])
add_place("Раифский монастырь", 48.7286, 55.9015, ["Раифа", "Раифу", "Раифский Богородицкий монастырь"])
add_place("Свияжск", 48.6590, 55.7730, ["остров-град Свияжск", "Свияжск"])
add_place("Казань", 49.1064, 55.7985, ["город Казань", "Казань центр"])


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


def marker_with_white_outline(size, color, alpha):
    return QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color, alpha),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": CIRCLE_OUTLINE_WIDTH,
        "outline_style": "solid",
        "size": str(size)
    })


def invisible_marker():
    return QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": "0,0,0,0",
        "outline_color": "0,0,0,0",
        "outline_width": "0",
        "outline_style": "no",
        "size": "0"
    })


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


def split_points_text(points_text):
    text = str(points_text)
    text = html.unescape(text)
    text = text.replace("...", " ")
    text = text.replace("…", " ")

    separators = ["→", "->", "|", "\n", "\r", "/", "\\"]

    for sep in separators:
        text = text.replace(sep, ";")

    text = text.replace(",", ";")

    parts = []

    for part in text.split(";"):
        part = normalize_spaces(part)
        part = part.strip(" .;:-—–")

        if part:
            parts.append(part)

    return parts


def detect_platform(platform_value):
    text = str(platform_value).lower()

    if "tripster" in text:
        return "Tripster"

    if "sputnik8" in text:
        return "Sputnik8"

    if text.strip():
        return normalize_spaces(platform_value)

    return "Не указано"


def classify_commercial_excursion(title, excursion_type, points_text):
    text = f"{title} {excursion_type} {points_text}".lower()
    text = text.replace("ё", "е")

    if any(k in text for k in ["раи", "свияж", "храм всех религ", "выезд"]):
        return "Выездные и межтерриториальные"

    if any(k in text for k in ["река", "речн", "теплоход", "водн", "две реки"]):
        return "Водно-речные"

    if any(k in text for k in ["ноч", "огн", "вечер"]):
        return "Вечерние и ночные"

    if any(k in text for k in ["пеш", "сказк", "легенд", "миф", "колорит", "секрет", "эпох"]):
        return "Пешие авторские и локально-исторические"

    return "Обзорные городские экскурсии"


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


def create_route_layer(name):
    layer = QgsVectorLayer(
        "LineString?crs=EPSG:4326",
        name,
        "memory"
    )

    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("id", QVariant.Int),
        QgsField("source", QVariant.String),
        QgsField("name", QVariant.String),
        QgsField("category", QVariant.String),
        QgsField("platform", QVariant.String),
        QgsField("points_n", QVariant.Int),
        QgsField("reviews", QVariant.Int),
        QgsField("visits", QVariant.Int),
    ])
    layer.updateFields()

    return layer


def create_point_layer(name):
    layer = QgsVectorLayer(
        "Point?crs=EPSG:4326",
        name,
        "memory"
    )

    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("object_name", QVariant.String),
        QgsField("source_type", QVariant.String),
        QgsField("official_mentions", QVariant.Int),
        QgsField("commercial_mentions", QVariant.Int),
        QgsField("total_mentions", QVariant.Int),
        QgsField("reviews_sum", QVariant.Int),
        QgsField("visits_sum", QVariant.Int),
        QgsField("platforms", QVariant.String),
        QgsField("official_routes", QVariant.String),
        QgsField("commercial_routes", QVariant.String),
    ])
    layer.updateFields()

    return layer


def add_object_occurrence(
    object_stats,
    object_name,
    lon,
    lat,
    source,
    route_name,
    category,
    platform="",
    reviews=0,
    visits=0
):
    canonical, place = match_place(object_name)

    if canonical:
        display_name = canonical
        key = normalize_key(canonical)
    else:
        display_name = normalize_spaces(object_name)
        key = normalize_key(display_name)

    if not key:
        return

    if key not in object_stats:
        object_stats[key] = {
            "object_name": display_name,
            "sum_lon": 0.0,
            "sum_lat": 0.0,
            "coord_count": 0,
            "official_mentions": 0,
            "commercial_mentions": 0,
            "official_routes": set(),
            "commercial_routes": set(),
            "platforms": set(),
            "reviews_sum": 0,
            "visits_sum": 0
        }

    object_stats[key]["sum_lon"] += float(lon)
    object_stats[key]["sum_lat"] += float(lat)
    object_stats[key]["coord_count"] += 1

    if source == "official":
        object_stats[key]["official_mentions"] += 1
        object_stats[key]["official_routes"].add(route_name)

    if source == "commercial":
        object_stats[key]["commercial_mentions"] += 1
        object_stats[key]["commercial_routes"].add(route_name)
        object_stats[key]["reviews_sum"] += int(reviews)
        object_stats[key]["visits_sum"] += int(visits)

        if platform:
            object_stats[key]["platforms"].add(platform)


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
        "outline_color": with_alpha(BOUNDARY_COLOR, 150),
        "outline_width": "0.35",
        "outline_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


# ============================================================
# 7. СОЗДАНИЕ СЛОЁВ WGS84
# ============================================================

official_routes_wgs = create_route_layer(
    "Официальные маршруты, WGS84"
)

commercial_routes_wgs = create_route_layer(
    "Коммерческие экскурсии, WGS84"
)

objects_both_wgs = create_point_layer(
    "Совпадение слоёв, WGS84"
)

objects_official_only_wgs = create_point_layer(
    "Только официальный слой, WGS84"
)

objects_commercial_only_wgs = create_point_layer(
    "Только коммерческий слой, WGS84"
)

labels_wgs = create_point_layer(
    "Подписи совпадений, WGS84"
)

object_stats = {}


# ============================================================
# 8. ОФИЦИАЛЬНЫЕ МАРШРУТЫ
# ============================================================

official_rows = read_csv_rows(OFFICIAL_POINTS_CSV)

official_groups = {}
official_used_rows = []

for row in official_rows:
    route_id_raw = get_row_value(row, ["route_id", "id"], "")
    route_name = get_row_value(row, ["route_name", "name", "Название маршрута"], "")
    category = get_row_value(row, ["category", "Категория"], "")
    seq = parse_int(get_row_value(row, ["seq", "sequence", "Порядок"], 0), 0)
    object_name = get_row_value(row, ["object_name", "name", "Название", "object"], "")
    lat = parse_number(get_row_value(row, ["lat", "latitude", "Широта"], None), None)
    lon = parse_number(get_row_value(row, ["lon", "longitude", "Долгота"], None), None)

    if lat is None or lon is None:
        continue

    if not route_id_raw:
        route_id_raw = route_name

    key = str(route_id_raw)

    if key not in official_groups:
        official_groups[key] = {
            "route_id": route_id_raw,
            "route_name": route_name,
            "category": category,
            "points": []
        }

    official_groups[key]["points"].append({
        "seq": seq,
        "object_name": object_name,
        "lat": float(lat),
        "lon": float(lon)
    })

    add_object_occurrence(
        object_stats=object_stats,
        object_name=object_name,
        lon=lon,
        lat=lat,
        source="official",
        route_name=route_name,
        category=category
    )

    official_used_rows.append({
        "route_id": route_id_raw,
        "route_name": route_name,
        "category": category,
        "seq": seq,
        "object_name": object_name,
        "lat": lat,
        "lon": lon
    })


official_provider = official_routes_wgs.dataProvider()
official_route_count = 0

for i, group in enumerate(official_groups.values(), start=1):
    points = sorted(group["points"], key=lambda x: x["seq"])

    qgs_points = [
        QgsPointXY(p["lon"], p["lat"])
        for p in points
    ]

    if len(qgs_points) < 2:
        continue

    feature = QgsFeature(official_routes_wgs.fields())
    feature.setGeometry(QgsGeometry.fromPolylineXY(qgs_points))
    feature.setAttributes([
        i,
        "official",
        group["route_name"],
        group["category"],
        "",
        len(qgs_points),
        0,
        0
    ])

    official_provider.addFeature(feature)
    official_route_count += 1

official_routes_wgs.updateExtents()

with open(OUT_OFFICIAL_USED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "route_id",
        "route_name",
        "category",
        "seq",
        "object_name",
        "lat",
        "lon"
    ]
    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(official_used_rows)

print(f"Официальных маршрутов с линиями: {official_route_count}")


# ============================================================
# 9. КОММЕРЧЕСКИЕ ЭКСКУРСИИ
# ============================================================

commercial_rows = read_csv_rows(COMMERCIAL_CSV)

commercial_provider = commercial_routes_wgs.dataProvider()
unknown_commercial_points = []
commercial_route_count = 0

for idx, row in enumerate(commercial_rows, start=1):
    platform_raw = get_row_value(
        row,
        ["platform", "Платформа", "url", "URL", "Ссылка"],
        ""
    )

    title = get_row_value(
        row,
        ["title", "name", "Название", "Наименование"],
        f"Экскурсия {idx}"
    )

    excursion_type = get_row_value(
        row,
        ["type", "Тип", "Формат"],
        ""
    )

    points_text = get_row_value(
        row,
        ["points", "Точки", "Точки маршрута", "Маршрут", "Объекты"],
        ""
    )

    reviews = parse_int(
        get_row_value(
            row,
            ["reviews", "Кол-во отзывов", "Количество отзывов", "Отзывы"],
            0
        ),
        0
    )

    visits = parse_int(
        get_row_value(
            row,
            ["visits", "Кол-во посещений", "Количество посещений", "Посещения"],
            0
        ),
        0
    )

    platform = detect_platform(platform_raw)
    category = classify_commercial_excursion(title, excursion_type, points_text)

    raw_points = split_points_text(points_text)

    matched_points = []
    seen = set()

    for raw_point in raw_points:
        canonical, place = match_place(raw_point)

        if canonical is None:
            unknown_commercial_points.append({
                "excursion_id": idx,
                "title": title,
                "raw_point": raw_point
            })
            print(f"Коммерческая точка не распознана: {raw_point} | {title}")
            continue

        if canonical in seen:
            continue

        seen.add(canonical)

        matched_points.append({
            "canonical": canonical,
            "lon": place["lon"],
            "lat": place["lat"]
        })

        add_object_occurrence(
            object_stats=object_stats,
            object_name=canonical,
            lon=place["lon"],
            lat=place["lat"],
            source="commercial",
            route_name=title,
            category=category,
            platform=platform,
            reviews=reviews,
            visits=visits
        )

    if len(matched_points) < 2:
        continue

    qgs_points = [
        QgsPointXY(p["lon"], p["lat"])
        for p in matched_points
    ]

    feature = QgsFeature(commercial_routes_wgs.fields())
    feature.setGeometry(QgsGeometry.fromPolylineXY(qgs_points))
    feature.setAttributes([
        idx,
        "commercial",
        normalize_spaces(title),
        category,
        platform,
        len(qgs_points),
        reviews,
        visits
    ])

    commercial_provider.addFeature(feature)
    commercial_route_count += 1

commercial_routes_wgs.updateExtents()

print(f"Коммерческих маршрутов с линиями: {commercial_route_count}")


# ============================================================
# 10. АГРЕГИРОВАННЫЕ ОБЪЕКТЫ
# ============================================================

objects_both_provider = objects_both_wgs.dataProvider()
objects_official_provider = objects_official_only_wgs.dataProvider()
objects_commercial_provider = objects_commercial_only_wgs.dataProvider()
labels_provider = labels_wgs.dataProvider()

objects_csv_rows = []

for key, stat in object_stats.items():
    coord_count = max(stat["coord_count"], 1)
    lon = stat["sum_lon"] / coord_count
    lat = stat["sum_lat"] / coord_count

    official_mentions = int(stat["official_mentions"])
    commercial_mentions = int(stat["commercial_mentions"])
    total_mentions = official_mentions + commercial_mentions

    if official_mentions > 0 and commercial_mentions > 0:
        source_type = "Совпадение официального и коммерческого слоя"
        target_provider = objects_both_provider
    elif official_mentions > 0:
        source_type = "Только официальный слой"
        target_provider = objects_official_provider
    else:
        source_type = "Только коммерческий слой"
        target_provider = objects_commercial_provider

    attrs = [
        stat["object_name"],
        source_type,
        official_mentions,
        commercial_mentions,
        total_mentions,
        int(stat["reviews_sum"]),
        int(stat["visits_sum"]),
        "; ".join(sorted(stat["platforms"])),
        "; ".join(sorted(stat["official_routes"])),
        "; ".join(sorted(stat["commercial_routes"]))
    ]

    feat = QgsFeature(objects_both_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    feat.setAttributes(attrs)
    target_provider.addFeature(feat)

    objects_csv_rows.append({
        "object_name": stat["object_name"],
        "source_type": source_type,
        "official_mentions": official_mentions,
        "commercial_mentions": commercial_mentions,
        "total_mentions": total_mentions,
        "reviews_sum": int(stat["reviews_sum"]),
        "visits_sum": int(stat["visits_sum"]),
        "platforms": "; ".join(sorted(stat["platforms"])),
        "official_routes": "; ".join(sorted(stat["official_routes"])),
        "commercial_routes": "; ".join(sorted(stat["commercial_routes"])),
        "lon": lon,
        "lat": lat
    })

    if (
        ENABLE_LABELS
        and source_type == "Совпадение официального и коммерческого слоя"
        and total_mentions >= LABEL_MIN_TOTAL_MENTIONS
    ):
        label_feat = QgsFeature(labels_wgs.fields())
        label_feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
        label_feat.setAttributes(attrs)
        labels_provider.addFeature(label_feat)

objects_both_wgs.updateExtents()
objects_official_only_wgs.updateExtents()
objects_commercial_only_wgs.updateExtents()
labels_wgs.updateExtents()

with open(OUT_OBJECTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "object_name",
        "source_type",
        "official_mentions",
        "commercial_mentions",
        "total_mentions",
        "reviews_sum",
        "visits_sum",
        "platforms",
        "official_routes",
        "commercial_routes",
        "lon",
        "lat"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(
        sorted(
            objects_csv_rows,
            key=lambda x: (
                x["source_type"] != "Совпадение официального и коммерческого слоя",
                -x["total_mentions"]
            )
        )
    )

with open(OUT_UNKNOWN_COMMERCIAL_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "excursion_id",
        "title",
        "raw_point"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(unknown_commercial_points)

print(f"Таблица объектов карты 3 сохранена: {OUT_OBJECTS_CSV}")
print(f"Нераспознанные коммерческие точки сохранены: {OUT_UNKNOWN_COMMERCIAL_CSV}")


# ============================================================
# 11. ПЕРЕПРОЕЦИРОВАНИЕ
# ============================================================

official_routes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": official_routes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
official_routes_layer.setName("Официальные маршруты")


commercial_routes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": commercial_routes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
commercial_routes_layer.setName("Коммерческие экскурсии")


objects_both_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": objects_both_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
objects_both_layer.setName("Совпадение слоёв")


objects_official_only_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": objects_official_only_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
objects_official_only_layer.setName("Только официальный слой")


objects_commercial_only_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": objects_commercial_only_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
objects_commercial_only_layer.setName("Только коммерческий слой")


labels_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": labels_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
labels_layer.setName("Подписи совпадений")


# ============================================================
# 12. КОРИДОРЫ НАЛОЖЕНИЯ
# ============================================================

def make_overlap_corridor(official_layer, commercial_layer):
    if official_layer.featureCount() == 0 or commercial_layer.featureCount() == 0:
        print("Невозможно построить зоны наложения: один из слоёв маршрутов пустой.")
        return None

    try:
        official_buffer = processing.run(
            "native:buffer",
            {
                "INPUT": official_layer,
                "DISTANCE": OVERLAP_BUFFER_M,
                "SEGMENTS": 8,
                "END_CAP_STYLE": 0,
                "JOIN_STYLE": 0,
                "MITER_LIMIT": 2,
                "DISSOLVE": True,
                "OUTPUT": "TEMPORARY_OUTPUT"
            }
        )["OUTPUT"]

        commercial_buffer = processing.run(
            "native:buffer",
            {
                "INPUT": commercial_layer,
                "DISTANCE": OVERLAP_BUFFER_M,
                "SEGMENTS": 8,
                "END_CAP_STYLE": 0,
                "JOIN_STYLE": 0,
                "MITER_LIMIT": 2,
                "DISSOLVE": True,
                "OUTPUT": "TEMPORARY_OUTPUT"
            }
        )["OUTPUT"]

        overlap = processing.run(
            "native:intersection",
            {
                "INPUT": official_buffer,
                "OVERLAY": commercial_buffer,
                "OUTPUT": "TEMPORARY_OUTPUT"
            }
        )["OUTPUT"]

        overlap.setName("Коридоры наложения")

        if overlap.featureCount() == 0:
            print("Коридоры наложения не найдены.")
            return None

        return overlap

    except Exception as e:
        print("Не удалось построить коридоры наложения маршрутов.")
        print(str(e))
        return None


overlap_layer = make_overlap_corridor(
    official_routes_layer,
    commercial_routes_layer
)


# ============================================================
# 13. СТИЛИЗАЦИЯ
# ============================================================

def style_official_routes(layer):
    symbol = QgsLineSymbol.createSimple({
        "color": with_alpha(OFFICIAL_ROUTE_COLOR, 120),
        "width": "0.30",
        "line_style": "solid"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_commercial_routes(layer):
    symbol = QgsLineSymbol.createSimple({
        "color": with_alpha(COMMERCIAL_ROUTE_COLOR, 140),
        "width": "0.38",
        "line_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_overlap(layer):
    if layer is None:
        return

    symbol = QgsFillSymbol.createSimple({
        "color": with_alpha(OVERLAP_CORRIDOR_COLOR, 30),
        "outline_color": with_alpha(PALETTE["camel"], 45),
        "outline_width": "0.04"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_point_layer(layer, color, size, alpha):
    symbol = marker_with_white_outline(
        size=size,
        color=color,
        alpha=alpha
    )

    renderer = QgsSingleSymbolRenderer(symbol)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_label_layer(layer):
    layer.renderer().setSymbol(
        QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": "0,0,0,0",
            "outline_color": "0,0,0,0",
            "outline_width": "0",
            "outline_style": "no",
            "size": "0"
        })
    )

    if not ENABLE_LABELS:
        layer.setLabelsEnabled(False)
        layer.triggerRepaint()
        return

    label_format = QgsTextFormat()
    label_format.setFont(QFont("Arial"))
    label_format.setSize(7)
    label_format.setColor(qcolor(TEXT_COLOR))

    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.0)
    buffer.setColor(qcolor(MAP_BACKGROUND))

    label_format.setBuffer(buffer)

    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = '"object_name"'
    label_settings.isExpression = True

    set_label_placement_over_point(label_settings)

    label_settings.setFormat(label_format)

    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


style_official_routes(official_routes_layer)
style_commercial_routes(commercial_routes_layer)
style_overlap(overlap_layer)

style_point_layer(
    objects_official_only_layer,
    OBJECT_OFFICIAL_ONLY_COLOR,
    FIXED_OFFICIAL_ONLY_SIZE,
    POINT_ALPHA_OFFICIAL_ONLY
)

style_point_layer(
    objects_commercial_only_layer,
    OBJECT_COMMERCIAL_ONLY_COLOR,
    FIXED_COMMERCIAL_ONLY_SIZE,
    POINT_ALPHA_COMMERCIAL_ONLY
)

style_point_layer(
    objects_both_layer,
    OBJECT_BOTH_COLOR,
    FIXED_BOTH_SIZE,
    POINT_ALPHA_BOTH
)

style_label_layer(labels_layer)


# ============================================================
# 14. ПРОЕКТ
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
        basemap.setOpacity(BASEMAP_OPACITY)
        basemap.setName("Подложка")
        project.addMapLayer(basemap)
    else:
        print("Предупреждение: подложка OpenStreetMap не загрузилась.")
else:
    print("Подложка отключена.")

boundary_layer = prepare_city_boundary()

if overlap_layer is not None:
    project.addMapLayer(overlap_layer)

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(official_routes_layer)
project.addMapLayer(commercial_routes_layer)

# Фоновые точки — ниже.
project.addMapLayer(objects_official_only_layer)
project.addMapLayer(objects_commercial_only_layer)

# Главный слой — выше всех точек.
project.addMapLayer(objects_both_layer)

if ENABLE_LABELS:
    project.addMapLayer(labels_layer)


# ============================================================
# 15. ЭКСТЕНТ КАРТЫ
# ============================================================

if EXTENT_MODE == "central_core":
    # Более плотный центральный экстент:
    # Кремль, Баумана, Кабан, Старо-Татарская слобода,
    # Кремлёвская набережная, Чаша, НКЦ, Экият.
    extent = extent_from_wgs84(
        49.090, 55.770,
        49.150, 55.816
    )
    extent.grow(450)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

elif EXTENT_MODE == "routes":
    extent = official_routes_layer.extent()

    if commercial_routes_layer.featureCount() > 0:
        extent.combineExtentWith(commercial_routes_layer.extent())

    if objects_both_layer.featureCount() > 0:
        extent.combineExtentWith(objects_both_layer.extent())

    extent.grow(2000)

elif EXTENT_MODE == "city_and_routes":
    if boundary_layer is not None:
        extent = boundary_layer.extent()
    else:
        extent = official_routes_layer.extent()

    if official_routes_layer.featureCount() > 0:
        extent.combineExtentWith(official_routes_layer.extent())

    if commercial_routes_layer.featureCount() > 0:
        extent.combineExtentWith(commercial_routes_layer.extent())

    extent.grow(2200)

else:
    extent = official_routes_layer.extent()
    extent.grow(1500)

try:
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().refresh()
except Exception:
    pass


# ============================================================
# 16. МАКЕТ И ЭКСПОРТ
# ============================================================

if EXPORT_LAYOUT:
    layout_name = "Карта 3. Наложение официальных и коммерческих маршрутов — финальная"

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
    title.setText("Карта 3. Наложение официальных и коммерческих маршрутов Казани")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Центральное туристское ядро: официальные маршруты, коммерческие экскурсии и объекты совпадения"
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
        QgsLayoutSize(315, 238, QgsUnitTypes.LayoutMillimeters)
    )

    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Условные обозначения")
    legend.setLinkedMap(map_item)
    style_legend_palette(legend)
    layout.addLayoutItem(legend)

    legend.attemptMove(
        QgsLayoutPoint(330, 37, QgsUnitTypes.LayoutMillimeters)
    )

    legend.attemptResize(
        QgsLayoutSize(82, 138, QgsUnitTypes.LayoutMillimeters)
    )

    # Убираем подложку из легенды.
    hide_layers_from_legend(
        legend,
        [
            basemap
        ]
    )

    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(map_item)

    set_scalebar_units_km(scalebar)

    scalebar.setNumberOfSegments(2)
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
        QgsLayoutPoint(330, 188, QgsUnitTypes.LayoutMillimeters)
    )

    both_count = objects_both_layer.featureCount()
    official_only_count = objects_official_only_layer.featureCount()
    commercial_only_count = objects_commercial_only_layer.featureCount()

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: наложение официальных туристских маршрутов и коммерческих экскурсий. "
        f"Буфер совпадения маршрутов: {OVERLAP_BUFFER_M} м. "
        f"Официальных маршрутов: {official_route_count}; коммерческих маршрутов: {commercial_route_count}; "
        f"объектов совпадения: {both_count}; только официальный слой: {official_only_count}; "
        f"только коммерческий слой: {commercial_only_count}. "
        "Слой совпадения визуально выделен как основной результат сопоставления."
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


print("Готово. Финальная читаемая карта 3 создана.")
print(f"Папка проекта: {BASE_DIR}")