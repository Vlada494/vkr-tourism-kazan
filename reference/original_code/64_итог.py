# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 11. Итоговая карта направлений ремоделирования
# туристского каркаса Казани
#
# Слой: итоговый проектный / рекомендательный слой.
#
# Основа:
# - официальные туристские маршруты;
# - коммерческие экскурсии;
# - отзывы туристов;
# - сезонные туристские сценарии;
# - локальное восприятие горожан;
# - повседневные маршруты;
# - ментальные карты по К. Линчу;
# - синтетические зоны совпадения, напряжения, потенциала и ограничения.
#
# Что показывает:
# 1. Где нужно разгружать туристское ядро.
# 2. Где нужно улучшать среду и связность.
# 3. Где можно развивать маршруты второго дня.
# 4. Где есть локальные сценарии, которые можно аккуратно включать.
# 5. Где туристификацию лучше ограничивать.
#
# Визуальная логика:
# - полупрозрачные полигоны = территории проектного воздействия;
# - линии = направления связей / сценарные коридоры;
# - точки = ключевые узлы ремоделирования;
# - размер точки = приоритет направления;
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_11_remodeling_directions")
BASE_DIR.mkdir(parents=True, exist_ok=True)

ZONES_CSV = BASE_DIR / "remodeling_zones.csv"
CORRIDORS_CSV = BASE_DIR / "remodeling_corridors.csv"

OUT_PNG = str(BASE_DIR / "map_11_remodeling_directions.png")
OUT_PDF = str(BASE_DIR / "map_11_remodeling_directions.pdf")

OUT_ZONES_NORMALIZED_CSV = BASE_DIR / "remodeling_zones_normalized.csv"
OUT_CORRIDORS_NORMALIZED_CSV = BASE_DIR / "remodeling_corridors_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
    Path(r"C:\GIS\Kazan_map_10_synthetic_zones\kazan_boundary.geojson"),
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

# remodeling_wide — центр + потенциальные районы + зоны ограничения.
# remodeling_central — только центральная часть и ближние направления.
# city — вся Казань.
EXTENT_MODE = "remodeling_wide"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.13

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

LABEL_TOP_N = 24

# Подписи-сноски слева.
LABEL_OFFSET_M = 1250
LABEL_VERTICAL_STEP_M = 165
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3, 4, -4,
    5, -5, 6, -6, 7, -7, 8, -8,
    9, -9, 10, -10, 11, -11, 12
]

CALLOUT_LINE_ALPHA = 105
CALLOUT_LINE_WIDTH = "0.16"

USER_AGENT = "VKR-Kazan-QGIS-Remodeling-Directions/1.0 student research"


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

DIRECTION_COLORS = {
    "Разгрузка ядра": PALETTE["terracotta"],
    "Усиление связности": PALETTE["teal"],
    "Маршрут второго дня": PALETTE["mustard"],
    "Локальный сценарий": PALETTE["olive"],
    "Средовое улучшение": PALETTE["burnt_orange"],
    "Ограничение туристификации": PALETTE["chocolate"],
}

DIRECTION_ORDER = [
    "Разгрузка ядра",
    "Усиление связности",
    "Маршрут второго дня",
    "Локальный сценарий",
    "Средовое улучшение",
    "Ограничение туристификации",
]

ZONE_ALPHA = {
    "Разгрузка ядра": 68,
    "Усиление связности": 60,
    "Маршрут второго дня": 72,
    "Локальный сценарий": 60,
    "Средовое улучшение": 66,
    "Ограничение туристификации": 50,
}

ZONE_OUTLINE_ALPHA = {
    "Разгрузка ядра": 145,
    "Усиление связности": 140,
    "Маршрут второго дня": 145,
    "Локальный сценарий": 135,
    "Средовое улучшение": 145,
    "Ограничение туристификации": 125,
}

POINT_ALPHA = {
    "Разгрузка ядра": 225,
    "Усиление связности": 220,
    "Маршрут второго дня": 220,
    "Локальный сценарий": 215,
    "Средовое улучшение": 220,
    "Ограничение туристификации": 185,
}

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_MIN_SIZE = 2.2
POINT_MAX_SIZE = 7.2

CORRIDOR_ALPHA = {
    "Разгрузка ядра": 160,
    "Усиление связности": 190,
    "Маршрут второго дня": 185,
    "Локальный сценарий": 170,
    "Средовое улучшение": 175,
    "Ограничение туристификации": 145,
}

CORRIDOR_WIDTH = {
    "Разгрузка ядра": "0.75",
    "Усиление связности": "1.05",
    "Маршрут второго дня": "0.95",
    "Локальный сценарий": "0.85",
    "Средовое улучшение": "0.85",
    "Ограничение туристификации": "0.65",
}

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


# Центральное ядро
add_place("Казанский Кремль", 49.1064, 55.7985, ["Кремль"])
add_place("Улица Баумана", 49.1160, 55.7895, ["Баумана"])
add_place("Площадь Тукая / Кольцо", 49.1235, 55.7868, ["Кольцо", "Площадь Тукая", "ТЦ Кольцо"])
add_place("Театр Камала", 49.1185, 55.7830, ["Камала"])
add_place("Озеро Кабан", 49.1195, 55.7758, ["Кабан", "Нижний Кабан"])
add_place("Набережная озера Кабан", 49.1195, 55.7800, ["набережная Кабана"])
add_place("Старо-Татарская слобода", 49.1158, 55.7808, ["Татарская слобода", "Старо-Татарская"])
add_place("Булак", 49.1115, 55.7868, ["Лево-Булачная", "Право-Булачная"])
add_place("ЖД вокзал", 49.0990, 55.7878, ["Вокзал", "Центральный вокзал"])
add_place("Центральный рынок", 49.1030, 55.7860, ["Колхозный рынок"])
add_place("Речной порт", 49.0956, 55.7805, ["Речпорт"])
add_place("Кремлёвская набережная", 49.1110, 55.8033, ["Кремлевская набережная"])
add_place("Центр семьи «Казан»", 49.1065, 55.8128, ["Чаша", "Центр семьи Казан"])
add_place("НКЦ / Национальная библиотека", 49.1330, 55.7975, ["НКЦ", "Национальная библиотека"])
add_place("Парк Горького", 49.1490, 55.7987, ["Горького"])
add_place("Урам", 49.1495, 55.8030, ["Урам"])
add_place("Мост Миллениум", 49.1422, 55.8020, ["Миллениум"])
add_place("Лядской сад", 49.1326, 55.7909, ["Лядской садик"])
add_place("Улицы Волкова и Чехова", 49.1348, 55.7895, ["Волкова", "Чехова"])
add_place("КГАСУ", 49.1395, 55.7895, ["КГАСУ"])
add_place("Чёрное озеро", 49.1190, 55.7940, ["Черное озеро"])
add_place("Профсоюзная улица", 49.1198, 55.7928, ["Профсоюзная"])
add_place("Смена", 49.1117, 55.7908, ["Смена"])
add_place("Чеховский рынок", 49.1382, 55.7896, ["Чеховский"])
add_place("Театр кукол «Экият»", 49.1366, 55.7790, ["Экият"])
add_place("Казань Молл", 49.1280, 55.7750, ["Казан Молл"])

# Восток / юг / потенциалы
add_place("Арт Сити", 49.1760, 55.7885, ["Арт-сити"])
add_place("Арт-центр / фудкорт Арт Сити", 49.1775, 55.7888, ["Фудкорт Арт Сити"])
add_place("Патриса Лумумбы", 49.1765, 55.7925, ["Лумумбы"])
add_place("Аделя Кутуя", 49.1880, 55.7755, ["Аделя Кутуя"])
add_place("Горкинско-Ометьевский лес", 49.1760, 55.7585, ["Горкинско Ометьевский лес"])
add_place("Проспект Победы", 49.2050, 55.7505, ["метро Проспект Победы"])
add_place("Мега / Проспект Победы", 49.2070, 55.7510, ["Мега", "ТЦ Мега"])

# Север / запад
add_place("Московский рынок", 49.0765, 55.8125, ["Московский рынок"])
add_place("ДК Химиков", 49.0738, 55.8314, ["ДК Химиков"])
add_place("Парк Урицкого", 49.0825, 55.8265, ["Урицкого"])
add_place("Фабрика Алафузова", 49.0758, 55.8006, ["Алафузова"])
add_place("Авиастроительный район", 49.0820, 55.8580, ["Авиастрой", "Авик"])
add_place("Азино", 49.2220, 55.7700, ["Азино"])
add_place("Дербышки", 49.2670, 55.8270, ["Дербышки"])
add_place("Юдино / Лебяжье", 48.9500, 55.8250, ["Юдино", "Лебяжье"])


# ============================================================
# 4. ИСХОДНЫЕ ДАННЫЕ
# ============================================================

SAMPLE_ZONES = [
    {
        "zone_name": "Баумана — Кольцо",
        "direction_type": "Разгрузка ядра",
        "lon": 49.1195,
        "lat": 55.7877,
        "priority": 4,
        "radius_m": 760,
        "problem": "перегрузка туристского и повседневного потоков",
        "action": "не усиливать поток; разводить сценарии; улучшать навигацию и качество среды"
    },
    {
        "zone_name": "Кремль — Баумана",
        "direction_type": "Разгрузка ядра",
        "lon": 49.1115,
        "lat": 55.7945,
        "priority": 4,
        "radius_m": 850,
        "problem": "сверхконцентрация туристского образа в историческом ядре",
        "action": "перенаправлять часть сценариев к воде, Кабану, тихому центру и локальным зонам"
    },
    {
        "zone_name": "ЖД вокзал — Центральный рынок",
        "direction_type": "Средовое улучшение",
        "lon": 49.1010,
        "lat": 55.7878,
        "priority": 4,
        "radius_m": 850,
        "problem": "дискомфортный вход в город, слабая безопасность и навигация",
        "action": "улучшить пешеходную среду, освещение, навигацию, санитарное состояние и визуальное восприятие"
    },
    {
        "zone_name": "Булак",
        "direction_type": "Средовое улучшение",
        "lon": 49.1115,
        "lat": 55.7868,
        "priority": 3,
        "radius_m": 650,
        "problem": "барьер между центром, Камала и Кабаном",
        "action": "усилить пешеходную связность, переходы и роль Булака как городской связки"
    },
    {
        "zone_name": "Речной порт — Татарстан",
        "direction_type": "Средовое улучшение",
        "lon": 49.1015,
        "lat": 55.7785,
        "priority": 3,
        "radius_m": 700,
        "problem": "амбивалентное восприятие: виды и потенциал, но вечерний дискомфорт",
        "action": "добавить освещение, понятную навигацию, безопасные подходы и видовые остановки"
    },
    {
        "zone_name": "Старо-Татарская слобода — Кабан",
        "direction_type": "Усиление связности",
        "lon": 49.1175,
        "lat": 55.7790,
        "priority": 4,
        "radius_m": 900,
        "problem": "ценная зона уже работает, но требует мягкой интеграции без перегруза",
        "action": "связать с Кабаном, Камала, Булаком и тихим центром как спокойный историко-водный маршрут"
    },
    {
        "zone_name": "Казанка — Чаша — НКЦ",
        "direction_type": "Усиление связности",
        "lon": 49.1190,
        "lat": 55.8065,
        "priority": 4,
        "radius_m": 1200,
        "problem": "водно-видовой каркас используется фрагментарно",
        "action": "сформировать непрерывный водно-прогулочный сценарий между Кремлём, Чашей, НКЦ и Парком Горького"
    },
    {
        "zone_name": "НКЦ — Парк Горького — Урам",
        "direction_type": "Маршрут второго дня",
        "lon": 49.1435,
        "lat": 55.8000,
        "priority": 3,
        "radius_m": 950,
        "problem": "локально значимая зона с недоиспользованным туристским потенциалом",
        "action": "развивать как зелёно-спортивный сценарий второго дня и альтернативу перегруженному центру"
    },
    {
        "zone_name": "Чёрное озеро — Смена — Профсоюзная",
        "direction_type": "Локальный сценарий",
        "lon": 49.1165,
        "lat": 55.7925,
        "priority": 3,
        "radius_m": 760,
        "problem": "локальный культурный слой слабо представлен в официальном туристском каркасе",
        "action": "аккуратно включить как вечерний и культурный маршрут повторного визита"
    },
    {
        "zone_name": "Тихий центр: Лядской сад — Волкова — Чехова",
        "direction_type": "Локальный сценарий",
        "lon": 49.1340,
        "lat": 55.7900,
        "priority": 3,
        "radius_m": 720,
        "problem": "комфортная локальная зона может быть повреждена массовым потоком",
        "action": "использовать только как камерный сценарий с ограничением групповой туристификации"
    },
    {
        "zone_name": "Арт Сити — Патриса Лумумбы",
        "direction_type": "Маршрут второго дня",
        "lon": 49.1768,
        "lat": 55.7900,
        "priority": 3,
        "radius_m": 900,
        "problem": "новая локальная среда не связана с туристским каркасом",
        "action": "развивать как локальный сценарий: еда, спорт, новая городская среда, фрагменты исторической застройки"
    },
    {
        "zone_name": "Горкинско-Ометьевский лес",
        "direction_type": "Маршрут второго дня",
        "lon": 49.1760,
        "lat": 55.7585,
        "priority": 3,
        "radius_m": 1050,
        "problem": "сильная локальная рекреационная зона с низкой туристской включённостью",
        "action": "включать как зелёный рекреационный сценарий, не превращая в массовую достопримечательность"
    },
    {
        "zone_name": "Московский рынок — ДК Химиков — Парк Урицкого",
        "direction_type": "Маршрут второго дня",
        "lon": 49.0780,
        "lat": 55.8240,
        "priority": 3,
        "radius_m": 1150,
        "problem": "районные сценарии почти не представлены в туризме",
        "action": "развивать районный маршрут через обновлённый рынок, парк и локальные общественные пространства"
    },
    {
        "zone_name": "Фабрика Алафузова",
        "direction_type": "Локальный сценарий",
        "lon": 49.0758,
        "lat": 55.8006,
        "priority": 2,
        "radius_m": 720,
        "problem": "индустриально-культурный потенциал требует аккуратной средовой упаковки",
        "action": "использовать как точку тематического маршрута при наличии событийной и навигационной поддержки"
    },
    {
        "zone_name": "Проспект Победы — Мега",
        "direction_type": "Ограничение туристификации",
        "lon": 49.2055,
        "lat": 55.7510,
        "priority": 3,
        "radius_m": 1000,
        "problem": "повседневная транспортно-сервисная зона без выраженной туристской функции",
        "action": "не включать в основной туристский каркас; рассматривать как сервисную, а не туристскую территорию"
    },
    {
        "zone_name": "Авиастроительный район",
        "direction_type": "Ограничение туристификации",
        "lon": 49.0820,
        "lat": 55.8580,
        "priority": 3,
        "radius_m": 1500,
        "problem": "воспринимается как дальняя и чужая территория",
        "action": "не усиливать туристификацию без отдельной локальной и средовой проработки"
    },
    {
        "zone_name": "Азино",
        "direction_type": "Ограничение туристификации",
        "lon": 49.2220,
        "lat": 55.7700,
        "priority": 3,
        "radius_m": 1450,
        "problem": "слабая туристская и локальная ценность в рамках текущего исследования",
        "action": "не включать в туристский каркас без отдельного обоснования"
    },
    {
        "zone_name": "Дербышки",
        "direction_type": "Ограничение туристификации",
        "lon": 49.2670,
        "lat": 55.8270,
        "priority": 2,
        "radius_m": 1300,
        "problem": "дальний район, слабо связанный с туристским образом города",
        "action": "не рассматривать как приоритет ремоделирования туристского каркаса"
    },
]

SAMPLE_CORRIDORS = [
    {
        "corridor_name": "Разгрузка ядра к Кабану",
        "direction_type": "Усиление связности",
        "priority": 4,
        "places": "Казанский Кремль; Улица Баумана; Площадь Тукая / Кольцо; Театр Камала; Озеро Кабан; Старо-Татарская слобода",
        "action": "переводить часть центрального потока в историко-водный сценарий"
    },
    {
        "corridor_name": "Водно-прогулочный каркас Казанки",
        "direction_type": "Усиление связности",
        "priority": 4,
        "places": "Кремлёвская набережная; Центр семьи «Казан»; НКЦ / Национальная библиотека; Урам; Парк Горького",
        "action": "формировать непрерывную прогулочную связку вдоль воды"
    },
    {
        "corridor_name": "Маршрут второго дня: НКЦ — Урам — Парк Горького",
        "direction_type": "Маршрут второго дня",
        "priority": 3,
        "places": "НКЦ / Национальная библиотека; Урам; Парк Горького",
        "action": "развивать спортивно-зелёный сценарий"
    },
    {
        "corridor_name": "Локальный культурный сценарий центра",
        "direction_type": "Локальный сценарий",
        "priority": 3,
        "places": "Смена; Профсоюзная улица; Чёрное озеро; Лядской сад; Улицы Волкова и Чехова",
        "action": "формировать камерный вечерний и культурный маршрут"
    },
    {
        "corridor_name": "Арт Сити — Лумумбы",
        "direction_type": "Маршрут второго дня",
        "priority": 3,
        "places": "Арт Сити; Арт-центр / фудкорт Арт Сити; Патриса Лумумбы",
        "action": "подключать восточный локальный сценарий"
    },
    {
        "corridor_name": "Московский районный сценарий",
        "direction_type": "Маршрут второго дня",
        "priority": 3,
        "places": "Фабрика Алафузова; Московский рынок; ДК Химиков; Парк Урицкого",
        "action": "развивать районный маршрут через общественные пространства"
    },
    {
        "corridor_name": "Проблемный вход: вокзал — рынок — Булак",
        "direction_type": "Средовое улучшение",
        "priority": 4,
        "places": "ЖД вокзал; Центральный рынок; Булак; Площадь Тукая / Кольцо",
        "action": "улучшить качество входа в город и связность с центром"
    },
    {
        "corridor_name": "Зона ограничения: Проспект Победы",
        "direction_type": "Ограничение туристификации",
        "priority": 3,
        "places": "Проспект Победы; Мега / Проспект Победы; Горкинско-Ометьевский лес",
        "action": "не превращать транспортно-сервисную зону в туристское направление"
    },
]


if not ZONES_CSV.exists():
    with open(ZONES_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "zone_name",
                "direction_type",
                "lon",
                "lat",
                "priority",
                "radius_m",
                "problem",
                "action"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_ZONES)

    print(f"Создан CSV зон ремоделирования: {ZONES_CSV}")
else:
    print(f"Используется существующий CSV зон: {ZONES_CSV}")


if not CORRIDORS_CSV.exists():
    with open(CORRIDORS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "corridor_name",
                "direction_type",
                "priority",
                "places",
                "action"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_CORRIDORS)

    print(f"Создан CSV коридоров ремоделирования: {CORRIDORS_CSV}")
else:
    print(f"Используется существующий CSV коридоров: {CORRIDORS_CSV}")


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
        "outline_color": with_alpha(BOUNDARY_COLOR, 145),
        "outline_width": "0.35",
        "outline_style": "dash"
    })

    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


# ============================================================
# 7. СОЗДАНИЕ СЛОЁВ WGS84
# ============================================================

zones_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Центры направлений ремоделирования, WGS84",
    "memory"
)

zones_provider = zones_wgs.dataProvider()
zones_provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("direction_type", QVariant.String),
    QgsField("priority", QVariant.Int),
    QgsField("radius_m", QVariant.Double),
    QgsField("problem", QVariant.String),
    QgsField("action", QVariant.String),
])
zones_wgs.updateFields()


corridors_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Коридоры ремоделирования, WGS84",
    "memory"
)

corridors_provider = corridors_wgs.dataProvider()
corridors_provider.addAttributes([
    QgsField("corridor_name", QVariant.String),
    QgsField("direction_type", QVariant.String),
    QgsField("priority", QVariant.Int),
    QgsField("places", QVariant.String),
    QgsField("action", QVariant.String),
])
corridors_wgs.updateFields()


zone_rows = read_csv_rows(ZONES_CSV)
corridor_rows = read_csv_rows(CORRIDORS_CSV)

normalized_zones = []
normalized_corridors = []

for row in zone_rows:
    zone_name = normalize_spaces(get_row_value(row, ["zone_name", "название", "name"], ""))
    direction_type = normalize_spaces(get_row_value(row, ["direction_type", "тип", "type"], "Маршрут второго дня"))
    lon = parse_number(get_row_value(row, ["lon", "longitude", "долгота"], None), None)
    lat = parse_number(get_row_value(row, ["lat", "latitude", "широта"], None), None)
    priority = parse_int(get_row_value(row, ["priority", "приоритет"], 1), 1)
    radius_m = parse_number(get_row_value(row, ["radius_m", "radius", "радиус"], 800), 800)
    problem = normalize_spaces(get_row_value(row, ["problem", "проблема"], ""))
    action = normalize_spaces(get_row_value(row, ["action", "действие", "рекомендация"], ""))

    if not zone_name or lon is None or lat is None:
        continue

    if direction_type not in DIRECTION_COLORS:
        direction_type = "Маршрут второго дня"

    feat = QgsFeature(zones_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    feat.setAttributes([
        zone_name,
        direction_type,
        priority,
        radius_m,
        problem,
        action
    ])
    zones_provider.addFeature(feat)

    normalized_zones.append({
        "zone_name": zone_name,
        "direction_type": direction_type,
        "lon": lon,
        "lat": lat,
        "priority": priority,
        "radius_m": radius_m,
        "problem": problem,
        "action": action
    })

zones_wgs.updateExtents()

for row in corridor_rows:
    corridor_name = normalize_spaces(get_row_value(row, ["corridor_name", "название", "name"], ""))
    direction_type = normalize_spaces(get_row_value(row, ["direction_type", "тип", "type"], "Маршрут второго дня"))
    priority = parse_int(get_row_value(row, ["priority", "приоритет"], 1), 1)
    places_text = get_row_value(row, ["places", "точки", "маршрут"], "")
    action = normalize_spaces(get_row_value(row, ["action", "действие", "рекомендация"], ""))

    if not corridor_name:
        continue

    if direction_type not in DIRECTION_COLORS:
        direction_type = "Маршрут второго дня"

    points = []
    resolved_places = []

    for raw_place in split_places(places_text):
        matched_name, place = match_place(raw_place)

        if place is None:
            print(f"Не найдена точка коридора: {raw_place} | {corridor_name}")
            continue

        points.append(QgsPointXY(place["lon"], place["lat"]))
        resolved_places.append(matched_name)

    if len(points) < 2:
        continue

    feat = QgsFeature(corridors_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPolylineXY(points))
    feat.setAttributes([
        corridor_name,
        direction_type,
        priority,
        "; ".join(resolved_places),
        action
    ])
    corridors_provider.addFeature(feat)

    normalized_corridors.append({
        "corridor_name": corridor_name,
        "direction_type": direction_type,
        "priority": priority,
        "places": "; ".join(resolved_places),
        "action": action
    })

corridors_wgs.updateExtents()

if zones_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одной зоны ремоделирования. Проверь CSV.")

if corridors_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одного коридора ремоделирования. Проверь CSV.")


with open(OUT_ZONES_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "zone_name",
        "direction_type",
        "lon",
        "lat",
        "priority",
        "radius_m",
        "problem",
        "action"
    ]
    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_zones)

with open(OUT_CORRIDORS_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "corridor_name",
        "direction_type",
        "priority",
        "places",
        "action"
    ]
    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_corridors)

print(f"Создано зон ремоделирования: {zones_wgs.featureCount()}")
print(f"Создано коридоров ремоделирования: {corridors_wgs.featureCount()}")
print(f"Нормализованные зоны: {OUT_ZONES_NORMALIZED_CSV}")
print(f"Нормализованные коридоры: {OUT_CORRIDORS_NORMALIZED_CSV}")


# ============================================================
# 8. ПЕРЕПРОЕЦИРОВАНИЕ И ПОЛИГОНЫ ЗОН
# ============================================================

zone_centers_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": zones_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
zone_centers_layer.setName("Ключевые узлы ремоделирования")


corridors_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": corridors_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
corridors_layer.setName("Коридоры ремоделирования")


zone_polygons_layer = QgsVectorLayer(
    f"Polygon?crs={TARGET_CRS.authid()}",
    "Территории проектного воздействия",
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
# 9. ПОДПИСИ-СНОСКИ
# ============================================================

callout_lines_layer = QgsVectorLayer(
    f"LineString?crs={TARGET_CRS.authid()}",
    "Линии-сноски к подписям",
    "memory"
)

callout_provider = callout_lines_layer.dataProvider()
callout_provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("direction_type", QVariant.String),
    QgsField("priority", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи направлений ремоделирования",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("zone_name", QVariant.String),
    QgsField("direction_type", QVariant.String),
    QgsField("priority", QVariant.Int),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


features_sorted = sorted(
    list(zone_centers_layer.getFeatures()),
    key=lambda f: int(f["priority"]),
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

    source_point = QgsPointXY(point.x(), point.y())

    line_feat = QgsFeature(callout_lines_layer.fields())
    line_feat.setGeometry(
        QgsGeometry.fromPolylineXY([
            source_point,
            label_point
        ])
    )
    line_feat.setAttributes([
        f["zone_name"],
        f["direction_type"],
        int(f["priority"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(
        QgsGeometry.fromPointXY(label_point)
    )
    label_feat.setAttributes([
        f["zone_name"],
        f["direction_type"],
        int(f["priority"]),
        f'{f["zone_name"]}'
    ])
    labels_provider.addFeature(label_feat)

callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 10. СТИЛИЗАЦИЯ
# ============================================================

def create_zone_point_symbol(color_rgb, min_priority, max_priority, alpha=220):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color_rgb, alpha),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": CIRCLE_OUTLINE_WIDTH,
        "outline_style": "solid",
        "size": "3"
    })

    expression = (
        f'scale_linear("priority", {min_priority}, {max_priority}, '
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
    priorities = [
        int(f["priority"])
        for f in layer.getFeatures()
        if f["priority"] is not None
    ]

    min_priority = min(priorities) if priorities else 1
    max_priority = max(priorities) if priorities else 4

    categories = []

    for direction_type in DIRECTION_ORDER:
        color = DIRECTION_COLORS[direction_type]
        alpha = POINT_ALPHA[direction_type]

        categories.append(
            QgsRendererCategory(
                direction_type,
                create_zone_point_symbol(
                    color,
                    min_priority,
                    max_priority,
                    alpha=alpha
                ),
                direction_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("direction_type", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_zone_polygons(layer):
    categories = []

    for direction_type in DIRECTION_ORDER:
        color = DIRECTION_COLORS[direction_type]

        symbol = QgsFillSymbol.createSimple({
            "color": with_alpha(color, ZONE_ALPHA[direction_type]),
            "outline_color": with_alpha(color, ZONE_OUTLINE_ALPHA[direction_type]),
            "outline_width": "0.18"
        })

        categories.append(
            QgsRendererCategory(
                direction_type,
                symbol,
                direction_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("direction_type", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_corridors(layer):
    categories = []

    for direction_type in DIRECTION_ORDER:
        color = DIRECTION_COLORS[direction_type]

        if direction_type == "Разгрузка ядра":
            line_style = "dash"
        elif direction_type == "Ограничение туристификации":
            line_style = "dot"
        elif direction_type == "Средовое улучшение":
            line_style = "dash"
        else:
            line_style = "solid"

        symbol = QgsLineSymbol.createSimple({
            "color": with_alpha(color, CORRIDOR_ALPHA[direction_type]),
            "width": CORRIDOR_WIDTH[direction_type],
            "line_style": line_style
        })

        categories.append(
            QgsRendererCategory(
                direction_type,
                symbol,
                direction_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("direction_type", categories)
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
style_corridors(corridors_layer)
style_zone_points(zone_centers_layer)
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

project.addMapLayer(zone_polygons_layer)

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(corridors_layer)
project.addMapLayer(callout_lines_layer)
project.addMapLayer(zone_centers_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 12. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "remodeling_central":
    extent = extent_from_wgs84(
        49.070, 55.760,
        49.185, 55.825
    )
    extent.grow(700)

elif EXTENT_MODE == "remodeling_wide":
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
    extent.combineExtentWith(corridors_layer.extent())
    extent.combineExtentWith(zone_centers_layer.extent())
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
    layout_name = "Карта 11. Итоговая карта направлений ремоделирования"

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
    title.setText("Карта 11. Итоговая карта направлений ремоделирования туристского каркаса")
    title.setFont(QFont("Georgia", 15.8, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Проектный слой: разгрузка ядра, усиление связности, маршруты второго дня, локальные сценарии и ограничения"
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
            zone_centers_layer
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
        "• историческое ядро не расширяется, а разгружается за счёт альтернативных сценариев;\n"
        "• основные направления ремоделирования связаны с водой, зелёными зонами и локальными центрами;\n"
        "• маршруты второго дня формируются через Кабан, Казанку, Урам, Арт Сити и районные узлы;\n"
        "• зоны ограничения исключаются из активной туристификации без отдельной проработки."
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
        "Метод: направления сформированы на основе сопоставления туристского и локального слоёв: "
        "официальных маршрутов, коммерческих экскурсий, отзывов туристов, интервью, ментальных карт "
        "и повседневных маршрутов. Цвет показывает тип проектного действия; линии — сценарные коридоры; "
        "полупрозрачные зоны — территории проектного воздействия. "
        f"Отображено зон: {zone_centers_layer.featureCount()}; коридоров: {corridors_layer.featureCount()}."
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


print("Готово. Итоговая карта направлений ремоделирования туристского каркаса создана.")
print(f"Папка проекта: {BASE_DIR}")