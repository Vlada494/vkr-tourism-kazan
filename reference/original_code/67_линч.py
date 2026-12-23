# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 9. Ментальные карты респондентов: анализ по К. Линчу
#
# Слой: локальный слой исследования.
#
# Категории К. Линча:
# - пути;
# - границы;
# - районы;
# - узлы;
# - ориентиры.
#
# Что показывает карта:
# - какие элементы города устойчиво входят в ментальный образ Казани;
# - где сосредоточены пути и повседневные связи;
# - какие территории воспринимаются как районы;
# - какие объекты работают как ориентиры;
# - где проходят ментальные границы и барьеры.
#
# Визуальная логика:
# - пути = линии;
# - границы = пунктирные линии;
# - районы = полупрозрачные зоны;
# - узлы = круги;
# - ориентиры = ромбы;
# - размер точки / толщина линии = повторяемость или сила элемента;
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_9_mental_maps_lynch")
BASE_DIR.mkdir(parents=True, exist_ok=True)

OUT_PNG = str(BASE_DIR / "map_9_mental_maps_lynch.png")
OUT_PDF = str(BASE_DIR / "map_9_mental_maps_lynch.pdf")

OUT_ELEMENTS_CSV = BASE_DIR / "mental_maps_lynch_elements_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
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

# lynch_wide — центр + районы, которые появлялись на ментальных картах.
# lynch_central — только плотное центральное ядро.
# city — вся Казань.
EXTENT_MODE = "lynch_wide"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.13

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

LABEL_TOP_N = 26

# Подписи-сноски слева.
LABEL_OFFSET_M = 1200
LABEL_VERTICAL_STEP_M = 160
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3, 4, -4,
    5, -5, 6, -6, 7, -7, 8, -8,
    9, -9, 10, -10, 11, -11, 12, -12, 13
]

CALLOUT_LINE_ALPHA = 105
CALLOUT_LINE_WIDTH = "0.15"

USER_AGENT = "VKR-Kazan-QGIS-Mental-Maps-Lynch/1.0 student research"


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

# Цвета категорий Линча.
LYNCH_COLORS = {
    "Пути": PALETTE["olive"],
    "Границы": PALETTE["chocolate"],
    "Районы": PALETTE["warm_beige"],
    "Узлы": PALETTE["mustard"],
    "Ориентиры": PALETTE["teal"],
}

LYNCH_ORDER = [
    "Пути",
    "Границы",
    "Районы",
    "Узлы",
    "Ориентиры",
]

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_ALPHA = 220
LINE_ALPHA = 180
DISTRICT_ALPHA = 65
DISTRICT_OUTLINE_ALPHA = 120

POINT_MIN_SIZE = 2.2
POINT_MAX_SIZE = 7.2

LINE_MIN_WIDTH = 0.35
LINE_MAX_WIDTH = 1.35

CALLOUT_LINE_COLOR = PALETTE["chocolate"]


# ============================================================
# 3. СПРАВОЧНИК ТОЧЕК
# ============================================================

PLACES = {}


def add_place(name, lon, lat, aliases=None):
    if aliases is None:
        aliases = []

    PLACES[name] = {
        "lon": float(lon),
        "lat": float(lat),
        "aliases": aliases
    }


# Центр и туристско-локальные объекты
add_place("Казанский Кремль", 49.1064, 55.7985, ["Кремль", "территория Кремля"])
add_place("Мечеть Кул-Шариф", 49.1052, 55.7980, ["Кул-Шариф", "Кул Шариф"])
add_place("Башня Сююмбике", 49.1053, 55.7991, ["Сююмбике"])
add_place("Дворец земледельцев", 49.1116, 55.8007, [])
add_place("Улица Баумана", 49.1160, 55.7895, ["Баумана"])
add_place("Площадь Тукая / Кольцо", 49.1235, 55.7868, ["Кольцо", "Площадь Тукая", "ТЦ Кольцо"])
add_place("Театр Камала", 49.1185, 55.7830, ["Камала"])
add_place("Озеро Кабан", 49.1195, 55.7758, ["Кабан", "Нижний Кабан"])
add_place("Набережная озера Кабан", 49.1195, 55.7800, ["набережная Кабана"])
add_place("Старо-Татарская слобода", 49.1158, 55.7808, ["Татарская слобода", "Старо-Татарская"])
add_place("Булак", 49.1115, 55.7868, ["Лево-Булачная", "Право-Булачная"])
add_place("Кремлёвская набережная", 49.1110, 55.8033, ["Кремлевская набережная"])
add_place("Центр семьи «Казан»", 49.1065, 55.8128, ["Чаша", "Центр семьи Казан"])
add_place("НКЦ / Национальная библиотека", 49.1330, 55.7975, ["НКЦ", "Национальная библиотека"])
add_place("Парк Горького", 49.1490, 55.7987, ["Горького"])
add_place("Урам", 49.1495, 55.8030, ["Урам"])
add_place("Мост Миллениум", 49.1422, 55.8020, ["Миллениум"])
add_place("КФУ", 49.1214, 55.7906, ["Главное здание КФУ"])
add_place("КГАСУ", 49.1395, 55.7895, ["КГАСУ"])
add_place("Театр кукол «Экият»", 49.1366, 55.7790, ["Экият"])
add_place("Улица Петербургская", 49.1295, 55.7845, ["Петербургская"])
add_place("Лядской сад", 49.1326, 55.7909, ["Лядской садик"])
add_place("Улицы Волкова и Чехова", 49.1348, 55.7895, ["Волкова", "Чехова"])
add_place("Чёрное озеро", 49.1190, 55.7940, ["Черное озеро"])
add_place("Профсоюзная улица", 49.1198, 55.7928, ["Профсоюзная"])
add_place("Смена", 49.1117, 55.7908, ["Смена"])
add_place("Чеховский рынок", 49.1382, 55.7896, ["Чеховский"])
add_place("Кремлёвская улица", 49.1140, 55.7935, ["Кремлевская улица"])
add_place("Площадь Свободы", 49.1235, 55.7955, ["Свободы"])
add_place("ЖД вокзал", 49.0990, 55.7878, ["Вокзал", "Центральный вокзал"])
add_place("Центральный рынок", 49.1030, 55.7860, ["Колхозный рынок"])
add_place("Речной порт", 49.0956, 55.7805, ["Речпорт"])

# Правый берег и север
add_place("Козья слобода", 49.1055, 55.8152, ["Козья"])
add_place("Чистопольская", 49.1350, 55.8190, ["Чистопольская улица"])
add_place("Парк Хаус", 49.1230, 55.8350, ["Паркхаус"])
add_place("Тандем", 49.0975, 55.8210, ["ТРК Тандем"])
add_place("Ривьера", 49.1330, 55.8153, ["Аквапарк Ривьера"])
add_place("Московский рынок", 49.0765, 55.8125, ["Московский рынок"])
add_place("ДК Химиков", 49.0738, 55.8314, ["ДК Химиков"])
add_place("Парк Урицкого", 49.0825, 55.8265, ["Урицкого"])
add_place("Фабрика Алафузова", 49.0758, 55.8006, ["Алафузова"])

# Юг / восток / периферия
add_place("Арт Сити", 49.1760, 55.7885, ["Арт-сити"])
add_place("Патриса Лумумбы", 49.1765, 55.7925, ["Лумумбы"])
add_place("Гвардейская", 49.1770, 55.7810, ["Гвардейская"])
add_place("Аделя Кутуя", 49.1880, 55.7755, ["Аделя Кутуя"])
add_place("Ипподром", 49.1895, 55.7755, ["Казанский ипподром"])
add_place("Проспект Победы", 49.2050, 55.7505, ["метро Проспект Победы"])
add_place("Мега / Проспект Победы", 49.2070, 55.7510, ["Мега", "ТЦ Мега"])
add_place("Горкинско-Ометьевский лес", 49.1760, 55.7585, ["Горкинско Ометьевский лес"])
add_place("Казань Молл", 49.1280, 55.7750, ["Казан Молл"])
add_place("Авиастроительный район", 49.0820, 55.8580, ["Авиастрой", "Авик"])
add_place("Азино", 49.2220, 55.7700, ["Азино"])
add_place("Дербышки", 49.2670, 55.8270, ["Дербышки"])
add_place("Юдино / Лебяжье", 48.9500, 55.8250, ["Юдино", "Лебяжье"])
add_place("Верхний Услон", 48.9820, 55.7660, ["Верх Услон", "Верхний Услон"])


# ============================================================
# 4. ИСХОДНЫЕ ЭЛЕМЕНТЫ ЛИНЧА
# ============================================================

# geometry:
# - point = узел или ориентир;
# - line = путь или граница;
# - district = район как условный ареал вокруг центра.
#
# strength:
# 1 = единично / слабо;
# 2 = повторяется;
# 3 = значимо;
# 4 = сильный / устойчивый элемент ментального образа.

MENTAL_MAP_ELEMENTS = [
    # --------------------------------------------------------
    # ПУТИ
    # --------------------------------------------------------
    {
        "name": "Центральная ось: Кремль — Баумана — Кольцо — Кабан",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 4,
        "places": "Казанский Кремль; Улица Баумана; Площадь Тукая / Кольцо; Театр Камала; Озеро Кабан",
        "note": "главная повторяющаяся ось центра в ментальных картах"
    },
    {
        "name": "Водно-мостовой путь Казанки",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 4,
        "places": "Кремлёвская набережная; Центр семьи «Казан»; НКЦ / Национальная библиотека; Урам; Парк Горького",
        "note": "набережная, мосты, вода и видовые точки формируют отдельный каркас"
    },
    {
        "name": "Тихий центр: Лядской сад — Волкова — КГАСУ",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 3,
        "places": "Лядской сад; Улицы Волкова и Чехова; КГАСУ; Парк Горького",
        "note": "локальный маршрут тихого центра и повседневной прогулки"
    },
    {
        "name": "Третьи места центра",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 3,
        "places": "Смена; Профсоюзная улица; Чёрное озеро; Улица Баумана",
        "note": "кафе, бары, выставки, ночная и локальная городская жизнь"
    },
    {
        "name": "Южная связка: Экият — Казань Молл — Проспект Победы",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 2,
        "places": "Театр кукол «Экият»; Казань Молл; Проспект Победы; Мега / Проспект Победы",
        "note": "повседневная южная траектория, частично проблемная"
    },
    {
        "name": "Советский район: Арт Сити — Лумумбы — Аделя Кутуя",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 2,
        "places": "Арт Сити; Патриса Лумумбы; Аделя Кутуя; Гвардейская",
        "note": "локальный повседневный маршрут восточной части города"
    },
    {
        "name": "Кировский локальный путь",
        "lynch_type": "Пути",
        "geometry": "line",
        "strength": 2,
        "places": "Фабрика Алафузова; Московский рынок; ДК Химиков; Парк Урицкого",
        "note": "локальная структура Кировского и Московского районов"
    },

    # --------------------------------------------------------
    # ГРАНИЦЫ
    # --------------------------------------------------------
    {
        "name": "Волга как западная ментальная граница",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 4,
        "places": "Верхний Услон; Речной порт; Казанский Кремль",
        "note": "река и водное пространство задают сильную границу образа города"
    },
    {
        "name": "Казанка как граница и связь",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 4,
        "places": "Кремлёвская набережная; Центр семьи «Казан»; Мост Миллениум; НКЦ / Национальная библиотека",
        "note": "граница между берегами и одновременно видовая связка"
    },
    {
        "name": "Булак как внутренний барьер",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 3,
        "places": "ЖД вокзал; Булак; Площадь Тукая / Кольцо; Театр Камала",
        "note": "внутренний водно-транспортный барьер и транзитная зона"
    },
    {
        "name": "Проспект Победы как южный барьер",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 3,
        "places": "Проспект Победы; Мега / Проспект Победы; Горкинско-Ометьевский лес",
        "note": "магистраль и крупная транспортная зона воспринимаются как граница"
    },
    {
        "name": "Вокзал — рынок как зона разрыва",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 3,
        "places": "ЖД вокзал; Центральный рынок; Булак",
        "note": "неприятный переход между транспортом, рынком и центром"
    },
    {
        "name": "Дальняя периферия как ментальная граница",
        "lynch_type": "Границы",
        "geometry": "line",
        "strength": 2,
        "places": "Юдино / Лебяжье; Авиастроительный район; Дербышки; Азино",
        "note": "дальние районы обозначаются обобщённо и слабо связаны с образом центра"
    },

    # --------------------------------------------------------
    # РАЙОНЫ
    # --------------------------------------------------------
    {
        "name": "Вахитовский центр",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 4,
        "center": "Площадь Тукая / Кольцо",
        "radius_m": 1700,
        "note": "самая детализированная и насыщенная часть ментальных карт"
    },
    {
        "name": "Старо-Татарская слобода — Кабан",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 4,
        "center": "Старо-Татарская слобода",
        "radius_m": 950,
        "note": "отдельный историко-культурный район с положительной локальной оценкой"
    },
    {
        "name": "Казанка и правый берег",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 3,
        "center": "Центр семьи «Казан»",
        "radius_m": 1500,
        "note": "набережные, Чаша, Ривьера, Парк Хаус, Тандем"
    },
    {
        "name": "Тихий центр",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 3,
        "center": "Лядской сад",
        "radius_m": 950,
        "note": "Лядской сад, Волкова, Чехова, КГАСУ, кафе и прогулки"
    },
    {
        "name": "Советский / Арт Сити",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 2,
        "center": "Арт Сити",
        "radius_m": 1100,
        "note": "локальный район с фудкортом, спортом и повседневным использованием"
    },
    {
        "name": "Московский и Кировский районы",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 2,
        "center": "Московский рынок",
        "radius_m": 1500,
        "note": "локальные точки: рынок, ДК Химиков, парк Урицкого, Алафузова"
    },
    {
        "name": "Авиастроительный район",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 3,
        "center": "Авиастроительный район",
        "radius_m": 1400,
        "note": "обобщённый и чужой район, часто без детальной прорисовки"
    },
    {
        "name": "Азино",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 3,
        "center": "Азино",
        "radius_m": 1400,
        "note": "обобщённый жилой массив, слабо включённый в позитивный образ города"
    },
    {
        "name": "Дербышки",
        "lynch_type": "Районы",
        "geometry": "district",
        "strength": 2,
        "center": "Дербышки",
        "radius_m": 1300,
        "note": "дальний район, воспринимается как отдельная территория"
    },

    # --------------------------------------------------------
    # УЗЛЫ
    # --------------------------------------------------------
    {
        "name": "Площадь Тукая / Кольцо",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 4,
        "place": "Площадь Тукая / Кольцо",
        "note": "главный транспортно-пешеходный узел, одновременно удобный и проблемный"
    },
    {
        "name": "Кремль",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 4,
        "place": "Казанский Кремль",
        "note": "символический и туристический центр"
    },
    {
        "name": "Театр Камала — Кабан",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 4,
        "place": "Театр Камала",
        "note": "пересечение прогулок, воды, Старо-Татарской слободы и центра"
    },
    {
        "name": "КГАСУ",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 3,
        "place": "КГАСУ",
        "note": "учебный и локальный ориентир"
    },
    {
        "name": "Смена / Профсоюзная",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 3,
        "place": "Смена",
        "note": "третьи места, кафе, бары, культурный сценарий"
    },
    {
        "name": "Чаша",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 3,
        "place": "Центр семьи «Казан»",
        "note": "узел правого берега и видовая точка"
    },
    {
        "name": "Вокзал — Центральный рынок",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 3,
        "place": "Центральный рынок",
        "note": "транспортно-сервисный, но дискомфортный узел"
    },
    {
        "name": "Арт Сити",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 2,
        "place": "Арт Сити",
        "note": "локальный узел восточной части города"
    },
    {
        "name": "Речной порт",
        "lynch_type": "Узлы",
        "geometry": "point",
        "strength": 2,
        "place": "Речной порт",
        "note": "амбивалентный узел: видовой потенциал и дискомфорт вечером"
    },

    # --------------------------------------------------------
    # ОРИЕНТИРЫ
    # --------------------------------------------------------
    {
        "name": "Казанский Кремль",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 4,
        "place": "Казанский Кремль",
        "note": "главный визуальный и смысловой ориентир"
    },
    {
        "name": "Мечеть Кул-Шариф",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 4,
        "place": "Мечеть Кул-Шариф",
        "note": "устойчивый символ Казани"
    },
    {
        "name": "Башня Сююмбике",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 3,
        "place": "Башня Сююмбике",
        "note": "знаковый ориентир внутри Кремля"
    },
    {
        "name": "Центр семьи «Казан»",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 3,
        "place": "Центр семьи «Казан»",
        "note": "видовая доминанта правого берега"
    },
    {
        "name": "Дворец земледельцев",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 3,
        "place": "Дворец земледельцев",
        "note": "визуальный ориентир и фототочка"
    },
    {
        "name": "Театр кукол «Экият»",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 3,
        "place": "Театр кукол «Экият»",
        "note": "яркий визуальный ориентир южной части центра"
    },
    {
        "name": "Мост Миллениум",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 2,
        "place": "Мост Миллениум",
        "note": "мост, видовая связь и ориентир"
    },
    {
        "name": "Парк Горького",
        "lynch_type": "Ориентиры",
        "geometry": "point",
        "strength": 2,
        "place": "Парк Горького",
        "note": "зелёный ориентир и прогулочная территория"
    },
]


# ============================================================
# 5. СЛУЖЕБНЫЕ ФУНКЦИИ
# ============================================================

def qcolor(rgb_string, alpha=None):
    parts = [int(p.strip()) for p in str(rgb_string).split(",")[:3]]

    if alpha is None:
        return QColor(parts[0], parts[1], parts[2])

    return QColor(parts[0], parts[1], parts[2], int(alpha))


def with_alpha(rgb_string, alpha):
    parts = [p.strip() for p in str(rgb_string).split(",")

    ]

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


ALIAS_TO_PLACE = {}

for place_name, info in PLACES.items():
    ALIAS_TO_PLACE[normalize_key(place_name)] = place_name

    for alias in info.get("aliases", []):
        ALIAS_TO_PLACE[normalize_key(alias)] = place_name


def match_place(raw_name):
    key = normalize_key(raw_name)

    if key in ALIAS_TO_PLACE:
        place_name = ALIAS_TO_PLACE[key]
        return place_name, PLACES[place_name]

    matches = []

    for alias_key, place_name in ALIAS_TO_PLACE.items():
        if not alias_key or len(alias_key) < 4:
            continue

        if alias_key in key or key in alias_key:
            matches.append((len(alias_key), place_name))

    if matches:
        matches.sort(reverse=True)
        place_name = matches[0][1]
        return place_name, PLACES[place_name]

    return None, None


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


def split_places(text):
    return [
        normalize_spaces(p.strip())
        for p in str(text).split(";")
        if normalize_spaces(p.strip())
    ]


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
        "outline_color": with_alpha(BOUNDARY_COLOR, 140),
        "outline_width": "0.35",
        "outline_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


# ============================================================
# 7. СОЗДАНИЕ СЛОЁВ WGS84
# ============================================================

paths_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Пути, WGS84",
    "memory"
)

edges_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Границы, WGS84",
    "memory"
)

districts_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Районы-центры, WGS84",
    "memory"
)

nodes_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Узлы, WGS84",
    "memory"
)

landmarks_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Ориентиры, WGS84",
    "memory"
)

for layer in [paths_wgs, edges_wgs, districts_wgs, nodes_wgs, landmarks_wgs]:
    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("name", QVariant.String),
        QgsField("lynch_type", QVariant.String),
        QgsField("strength", QVariant.Int),
        QgsField("note", QVariant.String),
        QgsField("places", QVariant.String),
    ])
    layer.updateFields()


normalized_rows = []

for item in MENTAL_MAP_ELEMENTS:
    name = item["name"]
    lynch_type = item["lynch_type"]
    geometry_type = item["geometry"]
    strength = int(item.get("strength", 1))
    note = item.get("note", "")

    if geometry_type == "line":
        points = []

        for place_name in split_places(item.get("places", "")):
            matched_name, place = match_place(place_name)

            if place is None:
                print(f"Не найдена точка для линии: {place_name} | {name}")
                continue

            points.append(QgsPointXY(place["lon"], place["lat"]))

        if len(points) < 2:
            continue

        feat = QgsFeature(paths_wgs.fields() if lynch_type == "Пути" else edges_wgs.fields())
        feat.setGeometry(QgsGeometry.fromPolylineXY(points))
        feat.setAttributes([
            name,
            lynch_type,
            strength,
            note,
            item.get("places", "")
        ])

        if lynch_type == "Пути":
            paths_wgs.dataProvider().addFeature(feat)
        else:
            edges_wgs.dataProvider().addFeature(feat)

        normalized_rows.append({
            "name": name,
            "lynch_type": lynch_type,
            "geometry": "line",
            "strength": strength,
            "places": item.get("places", ""),
            "note": note
        })

    elif geometry_type == "district":
        center_name = item.get("center", "")
        matched_name, place = match_place(center_name)

        if place is None:
            print(f"Не найден центр района: {center_name} | {name}")
            continue

        feat = QgsFeature(districts_wgs.fields())
        feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(place["lon"], place["lat"])))
        feat.setAttributes([
            name,
            lynch_type,
            strength,
            note,
            center_name
        ])
        districts_wgs.dataProvider().addFeature(feat)

        normalized_rows.append({
            "name": name,
            "lynch_type": lynch_type,
            "geometry": "district",
            "strength": strength,
            "places": center_name,
            "note": note
        })

    elif geometry_type == "point":
        place_name = item.get("place", "")
        matched_name, place = match_place(place_name)

        if place is None:
            print(f"Не найдена точка: {place_name} | {name}")
            continue

        target_layer = nodes_wgs if lynch_type == "Узлы" else landmarks_wgs

        feat = QgsFeature(target_layer.fields())
        feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(place["lon"], place["lat"])))
        feat.setAttributes([
            name,
            lynch_type,
            strength,
            note,
            place_name
        ])
        target_layer.dataProvider().addFeature(feat)

        normalized_rows.append({
            "name": name,
            "lynch_type": lynch_type,
            "geometry": "point",
            "strength": strength,
            "places": place_name,
            "note": note
        })


for layer in [paths_wgs, edges_wgs, districts_wgs, nodes_wgs, landmarks_wgs]:
    layer.updateExtents()


with open(OUT_ELEMENTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "name",
        "lynch_type",
        "geometry",
        "strength",
        "places",
        "note"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_rows)

print(f"Нормализованная таблица элементов Линча сохранена: {OUT_ELEMENTS_CSV}")


# ============================================================
# 8. ПЕРЕПРОЕЦИРОВАНИЕ И СОЗДАНИЕ РАЙОНОВ
# ============================================================

paths_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": paths_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
paths_layer.setName("Пути")


edges_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": edges_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
edges_layer.setName("Границы")


district_centers_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": districts_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
district_centers_layer.setName("Центры районов")


nodes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": nodes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
nodes_layer.setName("Узлы")


landmarks_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": landmarks_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
landmarks_layer.setName("Ориентиры")


districts_layer = QgsVectorLayer(
    f"Polygon?crs={TARGET_CRS.authid()}",
    "Районы",
    "memory"
)

districts_provider = districts_layer.dataProvider()
districts_provider.addAttributes(district_centers_layer.fields())
districts_layer.updateFields()

for f in district_centers_layer.getFeatures():
    # Радиус района извлекаем из исходного массива по названию.
    radius_m = 1000

    for item in MENTAL_MAP_ELEMENTS:
        if item["name"] == f["name"] and item.get("geometry") == "district":
            radius_m = float(item.get("radius_m", 1000))
            break

    geom = f.geometry().buffer(radius_m, 36)

    feat = QgsFeature(districts_layer.fields())
    feat.setGeometry(geom)
    feat.setAttributes(f.attributes())
    districts_provider.addFeature(feat)

districts_layer.updateExtents()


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
    QgsField("name", QVariant.String),
    QgsField("lynch_type", QVariant.String),
    QgsField("strength", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи элементов Линча",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("name", QVariant.String),
    QgsField("lynch_type", QVariant.String),
    QgsField("strength", QVariant.Int),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


label_candidates = []

for layer in [nodes_layer, landmarks_layer, district_centers_layer]:
    for f in layer.getFeatures():
        label_candidates.append(f)

label_candidates = sorted(
    label_candidates,
    key=lambda f: int(f["strength"]),
    reverse=True
)[:LABEL_TOP_N]


for idx, f in enumerate(label_candidates):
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

    source_point = QgsPointXY(point.x(), point.y())

    line_feat = QgsFeature(callout_lines_layer.fields())
    line_feat.setGeometry(
        QgsGeometry.fromPolylineXY([
            source_point,
            label_point
        ])
    )
    line_feat.setAttributes([
        f["name"],
        f["lynch_type"],
        int(f["strength"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(QgsGeometry.fromPointXY(label_point))
    label_feat.setAttributes([
        f["name"],
        f["lynch_type"],
        int(f["strength"]),
        f'{f["name"]} ({f["lynch_type"].lower()})'
    ])
    labels_provider.addFeature(label_feat)

callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 10. СТИЛИЗАЦИЯ
# ============================================================

def create_line_symbol(color_rgb, style="solid", width="0.7", alpha=LINE_ALPHA):
    return QgsLineSymbol.createSimple({
        "color": with_alpha(color_rgb, alpha),
        "width": width,
        "line_style": style
    })


def style_paths(layer):
    symbol = create_line_symbol(
        LYNCH_COLORS["Пути"],
        style="solid",
        width="0.75",
        alpha=175
    )

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_edges(layer):
    symbol = create_line_symbol(
        LYNCH_COLORS["Границы"],
        style="dash",
        width="0.80",
        alpha=170
    )

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def create_point_symbol(color_rgb, min_strength, max_strength, shape="circle"):
    symbol = QgsMarkerSymbol.createSimple({
        "name": shape,
        "color": with_alpha(color_rgb, POINT_ALPHA),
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


def style_nodes(layer):
    strengths = [
        int(f["strength"])
        for f in layer.getFeatures()
        if f["strength"] is not None
    ]

    min_strength = min(strengths) if strengths else 1
    max_strength = max(strengths) if strengths else 4

    symbol = create_point_symbol(
        LYNCH_COLORS["Узлы"],
        min_strength,
        max_strength,
        shape="circle"
    )

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_landmarks(layer):
    strengths = [
        int(f["strength"])
        for f in layer.getFeatures()
        if f["strength"] is not None
    ]

    min_strength = min(strengths) if strengths else 1
    max_strength = max(strengths) if strengths else 4

    symbol = create_point_symbol(
        LYNCH_COLORS["Ориентиры"],
        min_strength,
        max_strength,
        shape="diamond"
    )

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_districts(layer):
    symbol = QgsFillSymbol.createSimple({
        "color": with_alpha(LYNCH_COLORS["Районы"], DISTRICT_ALPHA),
        "outline_color": with_alpha(PALETTE["camel"], DISTRICT_OUTLINE_ALPHA),
        "outline_width": "0.18"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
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


style_districts(districts_layer)
style_paths(paths_layer)
style_edges(edges_layer)
style_nodes(nodes_layer)
style_landmarks(landmarks_layer)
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

project.addMapLayer(districts_layer)

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(edges_layer)
project.addMapLayer(paths_layer)
project.addMapLayer(callout_lines_layer)
project.addMapLayer(nodes_layer)
project.addMapLayer(landmarks_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 12. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "lynch_central":
    extent = extent_from_wgs84(
        49.070, 55.760,
        49.170, 55.820
    )
    extent.grow(700)

elif EXTENT_MODE == "lynch_wide":
    extent = extent_from_wgs84(
        48.930, 55.735,
        49.285, 55.870
    )
    extent.grow(1000)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

else:
    extent = paths_layer.extent()
    extent.combineExtentWith(edges_layer.extent())
    extent.combineExtentWith(nodes_layer.extent())
    extent.combineExtentWith(landmarks_layer.extent())
    extent.combineExtentWith(districts_layer.extent())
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
    layout_name = "Карта 9. Ментальные карты по Линчу"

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
    title.setText("Карта 9. Ментальные карты респондентов: анализ по К. Линчу")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Пути, границы, районы, узлы и ориентиры в субъективном образе Казани"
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
            labels_layer,
            district_centers_layer
        ]
    )

    legend.attemptMove(
        QgsLayoutPoint(320, 35, QgsUnitTypes.LayoutMillimeters)
    )

    legend.attemptResize(
        QgsLayoutSize(90, 145, QgsUnitTypes.LayoutMillimeters)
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
        QgsLayoutPoint(320, 165, QgsUnitTypes.LayoutMillimeters)
    )

    insight = QgsLayoutItemLabel(layout)
    insight.setText(
        "Краткие выводы:\n"
        "• образ города в ментальных картах фрагментарен и центрирован;\n"
        "• наиболее устойчивы Кремль, Баумана, Кольцо, Кабан и набережные;\n"
        "• вода, мосты, Булак и магистрали работают как границы и связки;\n"
        "• периферийные районы часто обозначаются обобщённо и слабо детализированы."
    )
    insight.setFont(QFont("Arial", 8))
    set_layout_label_color(insight, TEXT_COLOR)
    insight.adjustSizeToText()
    layout.addLayoutItem(insight)

    insight.attemptMove(
        QgsLayoutPoint(320, 190, QgsUnitTypes.LayoutMillimeters)
    )

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: элементы ментальных карт систематизированы по К. Линчу: пути, границы, районы, узлы и ориентиры. "
        "Размер точек и выразительность линий отражают повторяемость / силу элемента в ментальном образе. "
        f"Отображено элементов: {len(normalized_rows)}."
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


print("Готово. Карта анализа ментальных карт по К. Линчу создана.")
print(f"Папка проекта: {BASE_DIR}")