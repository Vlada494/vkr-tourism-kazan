# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 8. Повседневные маршруты и городские узлы
#
# Исправления:
# - "Дом–работа" и "Дом–учёба" объединены в один тип:
#   "Дом–работа / учёба";
# - добавлен отдельный тип узла "Дом респондента";
# - добавлены дома респондентов:
#   Короленко 50,
#   Чистопольская 36,
#   Чистопольская 60,
#   Аделя Кутуя 110,
#   Минская улица,
#   Зинина 20;
# - если старый daily_routes.csv уже создан, код автоматически
#   заменяет старые названия точек на новые.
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

BASE_DIR = Path(r"C:\GIS\Kazan_map_8_daily_routes")
BASE_DIR.mkdir(parents=True, exist_ok=True)

ROUTES_CSV = BASE_DIR / "daily_routes.csv"
NODES_CSV = BASE_DIR / "daily_nodes_manual.csv"

OUT_PNG = str(BASE_DIR / "map_8_daily_routes_nodes_fixed.png")
OUT_PDF = str(BASE_DIR / "map_8_daily_routes_nodes_fixed.pdf")

OUT_ROUTES_NORMALIZED_CSV = BASE_DIR / "daily_routes_normalized.csv"
OUT_NODES_NORMALIZED_CSV = BASE_DIR / "daily_nodes_normalized.csv"

BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"

BOUNDARY_CANDIDATES = [
    BASE_DIR / "kazan_boundary.geojson",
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

# daily_wide — центр + Ново-Савиновский + Советский + Приволжский + Московский.
# central_daily — центр и ближайшие маршруты.
# city — вся Казань по границе.
EXTENT_MODE = "daily_wide"

USE_BASEMAP = True
BASEMAP_OPACITY = 0.14

CLEAR_PROJECT = True
EXPORT_LAYOUT = True

LABEL_TOP_N = 24

# Подписи-сноски слева.
LABEL_OFFSET_M = 1150
LABEL_VERTICAL_STEP_M = 165
LABEL_STAGGER = [
    0, 1, -1, 2, -2, 3, -3, 4, -4,
    5, -5, 6, -6, 7, -7, 8, -8,
    9, -9, 10, -10, 11, -11, 12
]

CALLOUT_LINE_ALPHA = 105
CALLOUT_LINE_WIDTH = "0.16"

USER_AGENT = "VKR-Kazan-QGIS-Daily-Routes-Nodes/1.0 student research"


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

# Типы маршрутов.
# Дом–работа и Дом–учёба теперь объединены.
ROUTE_COLORS = {
    "Дом–работа / учёба": PALETTE["teal"],
    "Прогулочный маршрут": PALETTE["mustard"],
    "Третьи места / досуг": PALETTE["camel"],
    "Проблемная связка": PALETTE["terracotta"],
    "Транспортная связка": PALETTE["chocolate"],
}

ROUTE_ORDER = [
    "Дом–работа / учёба",
    "Прогулочный маршрут",
    "Третьи места / досуг",
    "Проблемная связка",
    "Транспортная связка",
]

# Типы городских узлов.
NODE_COLORS = {
    "Дом респондента": PALETTE["warm_beige"],
    "Работа / учёба": PALETTE["teal"],
    "Транспортный узел": PALETTE["chocolate"],
    "Третье место": PALETTE["camel"],
    "Прогулочный узел": PALETTE["olive"],
    "Проблемный узел": PALETTE["terracotta"],
    "Торгово-сервисный узел": PALETTE["mustard"],
    "Городской ориентир": PALETTE["burnt_orange"],
}

NODE_ORDER = [
    "Дом респондента",
    "Работа / учёба",
    "Транспортный узел",
    "Третье место",
    "Прогулочный узел",
    "Проблемный узел",
    "Торгово-сервисный узел",
    "Городской ориентир",
]

# Дома респондентов можно сделать немного заметнее.
NODE_SIZE_FACTORS = {
    "Дом респондента": 1.25,
    "Работа / учёба": 1.0,
    "Транспортный узел": 1.0,
    "Третье место": 1.0,
    "Прогулочный узел": 1.0,
    "Проблемный узел": 1.0,
    "Торгово-сервисный узел": 1.0,
    "Городской ориентир": 1.0,
}

CIRCLE_OUTLINE_COLOR = "255,255,255,235"
CIRCLE_OUTLINE_WIDTH = "0.18"

POINT_ALPHA = 215
POINT_MIN_SIZE = 2.0
POINT_MAX_SIZE = 6.8

ROUTE_ALPHA = 170
ROUTE_WIDTH = "0.75"

CALLOUT_LINE_COLOR = PALETTE["chocolate"]


# ============================================================
# 3. СПРАВОЧНИК ТОЧЕК
# ============================================================

PLACES = {}


def add_place(name, lon, lat, aliases=None, node_type="Городской ориентир"):
    if aliases is None:
        aliases = []

    PLACES[name] = {
        "lon": float(lon),
        "lat": float(lat),
        "aliases": aliases,
        "node_type": node_type
    }


# ============================================================
# Дома респондентов
# Координаты ориентировочные, для картографической фиксации точек.
# При необходимости можно уточнить вручную.
# ============================================================

add_place(
    "Дом респондента: Короленко 50",
    49.1328,
    55.8288,
    ["Короленко 50", "улица Короленко 50"],
    "Дом респондента"
)

add_place(
    "Дом респондента: Чистопольская 36",
    49.1225,
    55.8185,
    ["Чистопольская", "Чистопольская улица", "Чистопольская 36"],
    "Дом респондента"
)

add_place(
    "Дом респондента: Чистопольская 60",
    49.1390,
    55.8206,
    ["Чистопольская 60"],
    "Дом респондента"
)

add_place(
    "Дом респондента: Аделя Кутуя 110",
    49.1880,
    55.7755,
    ["Дом на Аделя Кутуя", "Аделя Кутуя", "Аделя Кутуя 110"],
    "Дом респондента"
)

add_place(
    "Дом респондента: Минская улица",
    49.2265,
    55.7488,
    ["Минская / Вознесение", "Минская", "Минская улица", "дом на Минской"],
    "Дом респондента"
)

add_place(
    "Дом респондента: Зинина 20",
    49.1450,
    55.7865,
    ["Дом подруги", "Достоевского / Зинина", "Зинина", "Зинина 20"],
    "Дом респондента"
)

HOME_NODE_NAMES = [
    "Дом респондента: Короленко 50",
    "Дом респондента: Чистопольская 36",
    "Дом респондента: Чистопольская 60",
    "Дом респондента: Аделя Кутуя 110",
    "Дом респондента: Минская улица",
    "Дом респондента: Зинина 20",
]


# Центральное ядро
add_place("Казанский Кремль", 49.1064, 55.7985, ["Кремль"], "Городской ориентир")
add_place("Мечеть Кул-Шариф", 49.1052, 55.7980, ["Кул-Шариф"], "Городской ориентир")
add_place("Улица Баумана", 49.1160, 55.7895, ["Баумана"], "Проблемный узел")
add_place("Площадь Тукая / Кольцо", 49.1235, 55.7868, ["Кольцо", "Площадь Тукая", "ТЦ Кольцо"], "Проблемный узел")
add_place("Театр Камала", 49.1185, 55.7830, ["Камала"], "Городской ориентир")
add_place("Озеро Кабан", 49.1195, 55.7758, ["Кабан"], "Прогулочный узел")
add_place("Старо-Татарская слобода", 49.1158, 55.7808, ["Татарская слобода"], "Прогулочный узел")
add_place("Булак", 49.1115, 55.7868, ["Лево-Булачная", "Право-Булачная"], "Проблемный узел")
add_place("КФУ", 49.1214, 55.7906, ["Главное здание КФУ"], "Работа / учёба")
add_place("КГАСУ", 49.1395, 55.7895, ["КГАСУ"], "Работа / учёба")
add_place("Улица Петербургская", 49.1295, 55.7845, ["Петербургская"], "Прогулочный узел")
add_place("Театр кукол «Экият»", 49.1366, 55.7790, ["Экият"], "Городской ориентир")
add_place("Суконная слобода", 49.1290, 55.7782, ["метро Суконная"], "Транспортный узел")
add_place("Кремлёвская набережная", 49.1110, 55.8033, ["Набережная"], "Прогулочный узел")
add_place("НКЦ / Национальная библиотека", 49.1330, 55.7975, ["НКЦ", "Национальная библиотека"], "Прогулочный узел")
add_place("Парк Горького", 49.1490, 55.7987, ["Парк Горького"], "Прогулочный узел")
add_place("Урам", 49.1495, 55.8030, ["Урам"], "Третье место")
add_place("Мост Миллениум", 49.1422, 55.8020, ["Миллениум"], "Транспортный узел")
add_place("Лядской сад", 49.1326, 55.7909, ["Лядской садик"], "Прогулочный узел")
add_place("Улицы Волкова и Чехова", 49.1348, 55.7895, ["Волкова", "Чехова"], "Прогулочный узел")
add_place("Чёрное озеро", 49.1190, 55.7940, ["Черное озеро"], "Прогулочный узел")
add_place("Профсоюзная улица", 49.1198, 55.7928, ["Профсоюзная"], "Третье место")
add_place("Смена", 49.1117, 55.7908, ["Смена"], "Третье место")
add_place("Чеховский рынок", 49.1382, 55.7896, ["Чеховский"], "Третье место")
add_place("ЖД вокзал", 49.0990, 55.7878, ["Вокзал", "Центральный вокзал"], "Проблемный узел")
add_place("Центральный рынок", 49.1030, 55.7860, ["Колхозный рынок"], "Проблемный узел")
add_place("Речной порт", 49.0956, 55.7805, ["Речпорт"], "Проблемный узел")
add_place("Казань Молл", 49.1280, 55.7750, ["Казан Молл"], "Торгово-сервисный узел")
add_place("Корстон", 49.1468, 55.7920, ["Korston"], "Торгово-сервисный узел")

# Ново-Савиновский / правый берег
add_place("Козья слобода", 49.1055, 55.8152, ["Козья Слобода"], "Транспортный узел")
add_place("Центр семьи «Казан»", 49.1065, 55.8128, ["Чаша"], "Прогулочный узел")
add_place("Парк Хаус", 49.1230, 55.8350, ["Паркхаус"], "Торгово-сервисный узел")
add_place("Тандем", 49.0975, 55.8210, ["ТРК Тандем"], "Торгово-сервисный узел")
add_place("Ривьера", 49.1330, 55.8153, ["Аквапарк Ривьера"], "Торгово-сервисный узел")
add_place("Энергоуниверситет", 49.1040, 55.8120, ["Энерго", "КГЭУ"], "Работа / учёба")

# Советский / Приволжский
add_place("Ипподром", 49.1895, 55.7755, ["Казанский ипподром"], "Транспортный узел")
add_place("Патриса Лумумбы", 49.1765, 55.7925, ["Лумумбы"], "Проблемный узел")
add_place("Арт Сити", 49.1760, 55.7885, ["Арт-сити"], "Третье место")
add_place("Арт-центр / фудкорт Арт Сити", 49.1775, 55.7888, ["Фудкорт Арт Сити"], "Третье место")
add_place("Гвардейская", 49.1770, 55.7810, ["Гвардейская"], "Проблемный узел")
add_place("Товарищеская", 49.1430, 55.7860, ["Товарищеская улица"], "Прогулочный узел")
add_place("Улица Зелёная", 49.1410, 55.7900, ["Зеленая"], "Прогулочный узел")
add_place("Айвазовского", 49.1370, 55.7890, ["улица Айвазовского"], "Прогулочный узел")
add_place("Мега", 49.2070, 55.7510, ["ТЦ Мега"], "Торгово-сервисный узел")
add_place("Проспект Победы", 49.2050, 55.7505, ["метро Проспект Победы"], "Проблемный узел")
add_place("Горкинско-Ометьевский лес", 49.1760, 55.7585, ["Горкинско Ометьевский лес"], "Прогулочный узел")
add_place("РКБ", 49.1870, 55.7440, ["Республиканская клиническая больница"], "Транспортный узел")

# Московский / Кировский
add_place("Московский рынок", 49.0765, 55.8125, ["Московский рынок"], "Третье место")
add_place("Фабрика Алафузова", 49.0758, 55.8006, ["Алафузова"], "Городской ориентир")
add_place("ДК Химиков", 49.0738, 55.8314, ["ДК Химиков"], "Прогулочный узел")
add_place("Парк Урицкого", 49.0825, 55.8265, ["Урицкого"], "Прогулочный узел")
add_place("Юдино / Лебяжье", 48.9500, 55.8250, ["Юдино", "Лебяжье"], "Транспортный узел")
add_place("Авиастроительный район", 49.0820, 55.8580, ["Авиастрой"], "Проблемный узел")


# ============================================================
# 4. ИСХОДНЫЕ МАРШРУТЫ
# ============================================================

SAMPLE_ROUTES = [
    {
        "route_id": 1,
        "respondent": "Респондент",
        "route_name": "Дом — центр на метро",
        "route_type": "Дом–работа / учёба",
        "frequency": 3,
        "places": "Дом респондента: Минская улица; Проспект Победы; Суконная слобода; Площадь Тукая / Кольцо",
        "note": "маршрут в центр через метро; площадь Тукая — частый узел"
    },
    {
        "route_id": 2,
        "respondent": "Респондент",
        "route_name": "Дом — Энергоуниверситет",
        "route_type": "Дом–работа / учёба",
        "frequency": 3,
        "places": "Дом респондента: Минская улица; Проспект Победы; Козья слобода; Энергоуниверситет",
        "note": "учебный маршрут на метро или такси"
    },
    {
        "route_id": 3,
        "respondent": "Респондент",
        "route_name": "Маршрут к родным через РКБ",
        "route_type": "Транспортная связка",
        "frequency": 2,
        "places": "Дом респондента: Минская улица; РКБ; Мега",
        "note": "въезд/выезд, связка с пригородными поездками"
    },
    {
        "route_id": 4,
        "respondent": "Респондент",
        "route_name": "Пеший ежедневный маршрут через центр",
        "route_type": "Дом–работа / учёба",
        "frequency": 4,
        "places": "Чеховский рынок; КГАСУ; Улица Петербургская; Площадь Тукая / Кольцо; Театр Камала; Булак; КФУ",
        "note": "ежедневный пеший маршрут через центральные узлы"
    },
    {
        "route_id": 5,
        "respondent": "Респондент",
        "route_name": "Прогулка Парк Горького — набережная",
        "route_type": "Прогулочный маршрут",
        "frequency": 4,
        "places": "Парк Горького; Мост Миллениум; Кремлёвская набережная; НКЦ / Национальная библиотека; Парк Горького",
        "note": "прогулочный маршрут у воды и зелёной зоны"
    },
    {
        "route_id": 6,
        "respondent": "Респондент",
        "route_name": "Дом — театр кукол — родители",
        "route_type": "Транспортная связка",
        "frequency": 2,
        "places": "Парк Горького; Суконная слобода; Театр кукол «Экият»; Озеро Кабан",
        "note": "частая городская связка через Вишневского и Экият"
    },
    {
        "route_id": 7,
        "respondent": "Респондент",
        "route_name": "Советский район — Арт Сити",
        "route_type": "Третьи места / досуг",
        "frequency": 2,
        "places": "Патриса Лумумбы; Арт Сити; Арт-центр / фудкорт Арт Сити",
        "note": "досуг, спорт, фудкорт"
    },
    {
        "route_id": 8,
        "respondent": "Респондент",
        "route_name": "Речпорт — Камала — дом",
        "route_type": "Проблемная связка",
        "frequency": 2,
        "places": "Речной порт; Театр Камала; Булак; ЖД вокзал; Центральный рынок",
        "note": "часть района между рынком и Булаком избегается"
    },
    {
        "route_id": 9,
        "respondent": "Респондент",
        "route_name": "Дом — работа",
        "route_type": "Дом–работа / учёба",
        "frequency": 4,
        "places": "Дом респондента: Аделя Кутуя 110; Ипподром; Патриса Лумумбы; Корстон; Театр Камала; Старо-Татарская слобода; Озеро Кабан",
        "note": "длинный маршрут, пробки и неудобные остановки"
    },
    {
        "route_id": 10,
        "respondent": "Респондент",
        "route_name": "Дом — спорт в Арт Сити",
        "route_type": "Третьи места / досуг",
        "frequency": 3,
        "places": "Дом респондента: Аделя Кутуя 110; Ипподром; Арт Сити; Арт-центр / фудкорт Арт Сити",
        "note": "спорт, фудкорт, повседневная активность"
    },
    {
        "route_id": 11,
        "respondent": "Респондент",
        "route_name": "Дом — подруга",
        "route_type": "Проблемная связка",
        "frequency": 3,
        "places": "Дом респондента: Аделя Кутуя 110; Гвардейская; Дом респондента: Зинина 20; Товарищеская",
        "note": "шум, плохие переходы, неприятная пешеходная среда до приятного района"
    },
    {
        "route_id": 12,
        "respondent": "Респондент",
        "route_name": "Прогулка КГАСУ — Лядской сад",
        "route_type": "Прогулочный маршрут",
        "frequency": 4,
        "places": "КГАСУ; Улица Зелёная; Айвазовского; Лядской сад; Корстон",
        "note": "приятный прогулочный маршрут через тихий центр"
    },
    {
        "route_id": 13,
        "respondent": "Респондент",
        "route_name": "Кофейни и третьи места центра",
        "route_type": "Третьи места / досуг",
        "frequency": 3,
        "places": "Лядской сад; Чеховский рынок; Профсоюзная улица; Смена; Улица Петербургская",
        "note": "кофейни, бары, арт-пространства"
    },
    {
        "route_id": 14,
        "respondent": "Респондент",
        "route_name": "Чистопольская — центр",
        "route_type": "Дом–работа / учёба",
        "frequency": 3,
        "places": "Дом респондента: Чистопольская 36; Козья слобода; Казанский Кремль; Улица Баумана; Площадь Тукая / Кольцо",
        "note": "связка Ново-Савиновского района и центра"
    },
    {
        "route_id": 15,
        "respondent": "Респондент",
        "route_name": "Чистопольская — Энерго",
        "route_type": "Дом–работа / учёба",
        "frequency": 3,
        "places": "Дом респондента: Чистопольская 60; Козья слобода; Энергоуниверситет",
        "note": "учебный маршрут"
    },
    {
        "route_id": 16,
        "respondent": "Респондент",
        "route_name": "Ново-Савиновские сервисы",
        "route_type": "Третьи места / досуг",
        "frequency": 2,
        "places": "Дом респондента: Чистопольская 36; Парк Хаус; Тандем; Ривьера; Центр семьи «Казан»",
        "note": "торгово-развлекательные и прогулочные точки правого берега"
    },
    {
        "route_id": 17,
        "respondent": "Общий",
        "route_name": "Проблемная связка вокзал — рынок — Баумана",
        "route_type": "Проблемная связка",
        "frequency": 4,
        "places": "ЖД вокзал; Центральный рынок; Булак; Улица Баумана; Площадь Тукая / Кольцо",
        "note": "концентрация дискомфорта, транзита, толпы и небезопасных ощущений"
    },
]


if not ROUTES_CSV.exists():
    with open(ROUTES_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "route_id",
                "respondent",
                "route_name",
                "route_type",
                "frequency",
                "places",
                "note"
            ],
            delimiter=";"
        )
        writer.writeheader()
        writer.writerows(SAMPLE_ROUTES)

    print(f"Создан пример CSV маршрутов: {ROUTES_CSV}")
else:
    print(f"Используется существующий CSV маршрутов: {ROUTES_CSV}")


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


def normalize_route_type_value(route_type):
    """
    Объединяет маршруты дом–работа и дом–учёба в одну категорию.
    """
    text = normalize_spaces(route_type)
    text_low = text.lower().replace("ё", "е")

    if text_low in [
        "дом–работа",
        "дом-работа",
        "дом — работа",
        "дом - работа",
        "дом–учеба",
        "дом-учеба",
        "дом–учёба",
        "дом-учёба",
        "дом — учеба",
        "дом — учёба",
        "дом - учеба",
        "дом - учёба",
        "дом–работа / учеба",
        "дом-работа / учеба",
        "дом–работа / учёба",
        "дом-работа / учёба",
    ]:
        return "Дом–работа / учёба"

    if text not in ROUTE_COLORS:
        return "Прогулочный маршрут"

    return text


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

routes_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Повседневные маршруты, WGS84",
    "memory"
)

routes_provider = routes_wgs.dataProvider()
routes_provider.addAttributes([
    QgsField("route_id", QVariant.Int),
    QgsField("respondent", QVariant.String),
    QgsField("route_name", QVariant.String),
    QgsField("route_type", QVariant.String),
    QgsField("frequency", QVariant.Int),
    QgsField("places", QVariant.String),
    QgsField("note", QVariant.String),
])
routes_wgs.updateFields()


nodes_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Городские узлы повседневных маршрутов, WGS84",
    "memory"
)

nodes_provider = nodes_wgs.dataProvider()
nodes_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("node_type", QVariant.String),
    QgsField("weight", QVariant.Int),
    QgsField("routes", QVariant.String),
    QgsField("respondents", QVariant.String),
    QgsField("notes", QVariant.String),
])
nodes_wgs.updateFields()


rows = read_csv_rows(ROUTES_CSV)

# Автоматическая замена старых названий точек и типов в уже созданном CSV.
PLACE_NAME_REPLACEMENTS = {
    "Минская / Вознесение": "Дом респондента: Минская улица",
    "Дом на Аделя Кутуя": "Дом респондента: Аделя Кутуя 110",
    "Дом подруги": "Дом респондента: Зинина 20",
    "Чистопольская": "Дом респондента: Чистопольская 36",
}

for row in rows:
    # Нормализуем названия колонок через прямую проверку возможных вариантов.
    for places_key in ["places", "Точки", "точки", "маршрут", "Маршрут"]:
        if places_key in row and row[places_key]:
            places_value = str(row[places_key])

            for old_name, new_name in PLACE_NAME_REPLACEMENTS.items():
                places_value = places_value.replace(old_name, new_name)

            row[places_key] = places_value

    for type_key in ["route_type", "тип", "Тип"]:
        if type_key in row and row[type_key]:
            row[type_key] = normalize_route_type_value(row[type_key])

node_stats = {}
normalized_routes = []

for row in rows:
    route_id = parse_int(get_row_value(row, ["route_id", "id"], 0), 0)
    respondent = normalize_spaces(get_row_value(row, ["respondent", "респондент"], ""))
    route_name = normalize_spaces(get_row_value(row, ["route_name", "название"], "Маршрут"))

    route_type = normalize_route_type_value(
        get_row_value(row, ["route_type", "тип"], "Прогулочный маршрут")
    )

    frequency = parse_int(get_row_value(row, ["frequency", "частота", "weight"], 1), 1)
    places_text = get_row_value(row, ["places", "точки", "маршрут"], "")
    note = normalize_spaces(get_row_value(row, ["note", "комментарий"], ""))

    place_names = split_places(places_text)

    qgs_points = []
    resolved_places = []

    for raw_place in place_names:
        matched_name, place = match_place(raw_place)

        if place is None:
            print(f"Не найдена точка маршрута: {raw_place} | {route_name}")
            continue

        qgs_points.append(QgsPointXY(place["lon"], place["lat"]))
        resolved_places.append(matched_name)

        if matched_name not in node_stats:
            node_stats[matched_name] = {
                "place": matched_name,
                "lon": place["lon"],
                "lat": place["lat"],
                "node_type": place.get("node_type", "Городской ориентир"),
                "weight": 0,
                "routes": set(),
                "respondents": set(),
                "notes": set(),
            }

        node_stats[matched_name]["weight"] += frequency
        node_stats[matched_name]["routes"].add(route_name)

        if respondent:
            node_stats[matched_name]["respondents"].add(respondent)

        if note:
            node_stats[matched_name]["notes"].add(note)

    if len(qgs_points) >= 2:
        feat = QgsFeature(routes_wgs.fields())
        feat.setGeometry(QgsGeometry.fromPolylineXY(qgs_points))
        feat.setAttributes([
            route_id,
            respondent,
            route_name,
            route_type,
            frequency,
            "; ".join(resolved_places),
            note
        ])
        routes_provider.addFeature(feat)

        normalized_routes.append({
            "route_id": route_id,
            "respondent": respondent,
            "route_name": route_name,
            "route_type": route_type,
            "frequency": frequency,
            "places": "; ".join(resolved_places),
            "note": note
        })


# ============================================================
# Принудительно добавляем дома респондентов как отдельные узлы
# ============================================================

for home_name in HOME_NODE_NAMES:
    if home_name not in PLACES:
        continue

    place = PLACES[home_name]

    if home_name not in node_stats:
        node_stats[home_name] = {
            "place": home_name,
            "lon": place["lon"],
            "lat": place["lat"],
            "node_type": "Дом респондента",
            "weight": 2,
            "routes": set(["дом респондента"]),
            "respondents": set(),
            "notes": set(["точка проживания респондента"]),
        }
    else:
        node_stats[home_name]["node_type"] = "Дом респондента"
        node_stats[home_name]["weight"] = max(
            int(node_stats[home_name]["weight"]),
            2
        )
        node_stats[home_name]["notes"].add("точка проживания респондента")


for node_name, stat in node_stats.items():
    feat = QgsFeature(nodes_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(stat["lon"], stat["lat"])))
    feat.setAttributes([
        stat["place"],
        stat["node_type"],
        int(stat["weight"]),
        "; ".join(sorted(stat["routes"])),
        "; ".join(sorted(stat["respondents"])),
        "; ".join(sorted(stat["notes"]))
    ])
    nodes_provider.addFeature(feat)

routes_wgs.updateExtents()
nodes_wgs.updateExtents()

if routes_wgs.featureCount() == 0:
    raise RuntimeError("Не создано ни одного маршрута. Проверь CSV и справочник точек.")


with open(OUT_ROUTES_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "route_id",
        "respondent",
        "route_name",
        "route_type",
        "frequency",
        "places",
        "note"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    writer.writerows(normalized_routes)

with open(OUT_NODES_NORMALIZED_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = [
        "place",
        "lon",
        "lat",
        "node_type",
        "weight",
        "routes",
        "respondents",
        "notes"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()

    for node_name, stat in sorted(
        node_stats.items(),
        key=lambda x: x[1]["weight"],
        reverse=True
    ):
        writer.writerow({
            "place": stat["place"],
            "lon": stat["lon"],
            "lat": stat["lat"],
            "node_type": stat["node_type"],
            "weight": stat["weight"],
            "routes": "; ".join(sorted(stat["routes"])),
            "respondents": "; ".join(sorted(stat["respondents"])),
            "notes": "; ".join(sorted(stat["notes"]))
        })

print(f"Создано маршрутов: {routes_wgs.featureCount()}")
print(f"Создано узлов: {nodes_wgs.featureCount()}")
print(f"Нормализованные маршруты: {OUT_ROUTES_NORMALIZED_CSV}")
print(f"Нормализованные узлы: {OUT_NODES_NORMALIZED_CSV}")


# ============================================================
# 8. ПЕРЕПРОЕЦИРОВАНИЕ
# ============================================================

routes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": routes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
routes_layer.setName("Повседневные маршруты")


nodes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": nodes_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
nodes_layer.setName("Городские узлы")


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
    QgsField("weight", QVariant.Int),
])
callout_lines_layer.updateFields()


labels_layer = QgsVectorLayer(
    f"Point?crs={TARGET_CRS.authid()}",
    "Подписи городских узлов",
    "memory"
)

labels_provider = labels_layer.dataProvider()
labels_provider.addAttributes([
    QgsField("place", QVariant.String),
    QgsField("node_type", QVariant.String),
    QgsField("weight", QVariant.Int),
    QgsField("label_text", QVariant.String),
])
labels_layer.updateFields()


features_sorted = sorted(
    list(nodes_layer.getFeatures()),
    key=lambda f: int(f["weight"]),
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
        int(f["weight"])
    ])
    callout_provider.addFeature(line_feat)

    label_feat = QgsFeature(labels_layer.fields())
    label_feat.setGeometry(
        QgsGeometry.fromPointXY(label_point)
    )
    label_feat.setAttributes([
        f["place"],
        f["node_type"],
        int(f["weight"]),
        f'{f["place"]}'
    ])
    labels_provider.addFeature(label_feat)

callout_lines_layer.updateExtents()
labels_layer.updateExtents()


# ============================================================
# 10. СТИЛИЗАЦИЯ
# ============================================================

def create_node_symbol(color_rgb, min_weight, max_weight, size_factor=1.0):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": with_alpha(color_rgb, POINT_ALPHA),
        "outline_color": CIRCLE_OUTLINE_COLOR,
        "outline_width": CIRCLE_OUTLINE_WIDTH,
        "outline_style": "solid",
        "size": "3"
    })

    expression = (
        f'scale_linear("weight", {min_weight}, {max_weight}, '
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


def style_nodes(layer):
    weights = [
        int(f["weight"])
        for f in layer.getFeatures()
        if f["weight"] is not None
    ]

    min_weight = min(weights) if weights else 1
    max_weight = max(weights) if weights else 10

    categories = []

    for node_type in NODE_ORDER:
        color = NODE_COLORS[node_type]
        size_factor = NODE_SIZE_FACTORS.get(node_type, 1.0)

        categories.append(
            QgsRendererCategory(
                node_type,
                create_node_symbol(
                    color,
                    min_weight,
                    max_weight,
                    size_factor=size_factor
                ),
                node_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("node_type", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_routes(layer):
    categories = []

    for route_type in ROUTE_ORDER:
        color = ROUTE_COLORS[route_type]

        if route_type == "Проблемная связка":
            line_style = "dash"
            width = "0.95"
            alpha = 190
        elif route_type == "Транспортная связка":
            line_style = "dash"
            width = "0.65"
            alpha = 145
        elif route_type == "Прогулочный маршрут":
            line_style = "solid"
            width = "0.85"
            alpha = 175
        else:
            line_style = "solid"
            width = ROUTE_WIDTH
            alpha = ROUTE_ALPHA

        symbol = QgsLineSymbol.createSimple({
            "color": with_alpha(color, alpha),
            "width": width,
            "line_style": line_style
        })

        categories.append(
            QgsRendererCategory(
                route_type,
                symbol,
                route_type
            )
        )

    renderer = QgsCategorizedSymbolRenderer("route_type", categories)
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


style_routes(routes_layer)
style_nodes(nodes_layer)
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

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(routes_layer)
project.addMapLayer(callout_lines_layer)
project.addMapLayer(nodes_layer)
project.addMapLayer(labels_layer)


# ============================================================
# 12. ЭКСТЕНТ
# ============================================================

if EXTENT_MODE == "central_daily":
    extent = extent_from_wgs84(
        49.070, 55.760,
        49.185, 55.825
    )
    extent.grow(700)

elif EXTENT_MODE == "daily_wide":
    extent = extent_from_wgs84(
        48.930, 55.735,
        49.245, 55.865
    )
    extent.grow(1000)

elif EXTENT_MODE == "city" and boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.grow(1200)

else:
    extent = routes_layer.extent()
    extent.combineExtentWith(nodes_layer.extent())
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
    layout_name = "Карта 8. Повседневные маршруты и городские узлы"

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
    title.setText("Карта 8. Повседневные маршруты и городские узлы")
    title.setFont(QFont("Georgia", 17, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "По результатам интервью и ментальных карт: дом–работа / учёба, прогулки, третьи места и проблемные связки"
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
        "• маршруты дом–работа и дом–учёба объединены в один повседневный тип;\n"
        "• дома респондентов фиксируют исходные точки повседневных траекторий;\n"
        "• комфортные прогулки связаны с водой, парками и тихим центром;\n"
        "• проблемные связки проходят через вокзал, рынок, Булак, Баумана и магистрали."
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
        "Метод: маршруты восстановлены по интервью и ментальным картам. "
        "Цвет линии показывает тип повседневного маршрута; цвет точки — тип городского узла; "
        "размер точки — повторяемость/узловую значимость. "
        "Адреса проживания респондентов показаны как отдельный тип узла. "
        f"Отображено маршрутов: {routes_layer.featureCount()}; узлов: {nodes_layer.featureCount()}."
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


print("Готово. Карта повседневных маршрутов и городских узлов создана с домами респондентов.")
print(f"Папка проекта: {BASE_DIR}")