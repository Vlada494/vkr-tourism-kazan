# -*- coding: utf-8 -*-

# ============================================================
# КАРТА 1. Официальный туристский каркас Казани
# Полная версия с нуля:
# - сбор официальных маршрутов с https://go.kzn.ru/routes;
# - извлечение координат из ссылок Яндекс.Карт;
# - создание линий маршрутов и точек объектов;
# - подсчёт повторяемости объектов;
# - добавление границы Казани;
# - оформление в единой палитре:
#   terracotta, olive, mustard, burnt orange,
#   teal, camel, chocolate, warm beige;
# - кружки без обводки;
# - экспорт PNG/PDF.
# ============================================================

from pathlib import Path
import csv
import json
import re
import time
import html as html_lib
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
    QgsLineSymbol,
    QgsFillSymbol,
    QgsSingleSymbolRenderer,
    QgsCategorizedSymbolRenderer,
    QgsRendererCategory,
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
# 1. ОСНОВНЫЕ НАСТРОЙКИ
# ============================================================

BASE_DIR = Path(r"C:\GIS\Kazan_map_1_palette")
BASE_DIR.mkdir(parents=True, exist_ok=True)

SITE_BASE_URL = "https://go.kzn.ru"
ROUTES_START_URL = "https://go.kzn.ru/routes"

EXPECTED_ROUTES = 33

# Если автоматический сбор не получит маршруты,
# скрипт создаст карту на встроенном демонстрационном наборе.
USE_FALLBACK_IF_SCRAPE_FAILS = True

# Если автоматический сбор найдёт не все страницы,
# сюда можно вручную добавить ссылки на страницы маршрутов.
MANUAL_ROUTE_URLS = [
    # "https://go.kzn.ru/routes/pervyi-raz-v-kazani-den-1",
]

# Рабочая система координат для Казани.
# EPSG:32639 — WGS 84 / UTM zone 39N, единицы измерения — метры.
TARGET_CRS = QgsCoordinateReferenceSystem("EPSG:32639")

# Экспорт.
OUT_PNG = str(BASE_DIR / "map_1_official_tourist_framework_palette.png")
OUT_PDF = str(BASE_DIR / "map_1_official_tourist_framework_palette.pdf")

# Проверочные таблицы.
OUT_ROUTES_CSV = BASE_DIR / "official_routes_parsed.csv"
OUT_POINTS_CSV = BASE_DIR / "official_route_points.csv"
OUT_OBJECTS_CSV = BASE_DIR / "official_route_unique_objects.csv"
OUT_RAW_JSON = BASE_DIR / "official_routes_raw.json"

# Граница Казани.
BOUNDARY_FILE = BASE_DIR / "kazan_boundary.geojson"
DOWNLOAD_BOUNDARY_IF_MISSING = True

BOUNDARY_SEARCH_QUERIES = [
    "Казань, Республика Татарстан, Россия",
    "Kazan, Tatarstan, Russia"
]

# Оформление.
LABEL_MIN_MENTIONS = 4

# Очищать текущий проект QGIS перед построением.
CLEAR_PROJECT = True

# Экспортировать макет.
EXPORT_LAYOUT = True

# Задержка между запросами к сайту.
REQUEST_DELAY_SEC = 0.25

USER_AGENT = (
    "Mozilla/5.0 VKR-Kazan-QGIS-Map/1.0 "
    "(student research; official routes spatial analysis)"
)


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

# По умолчанию подложка отключена, чтобы карта была полностью в палитре.
# Если понадобится контекст улиц, поставь True, но OSM будет выбиваться из палитры.
USE_BASEMAP = False

MAP_BACKGROUND = PALETTE["paper"]
TEXT_COLOR = PALETTE["chocolate"]
BOUNDARY_COLOR = PALETTE["chocolate"]

OBJECT_COLOR_LOW = PALETTE["warm_beige"]
OBJECT_COLOR_MEDIUM = PALETTE["mustard"]
OBJECT_COLOR_HIGH = PALETTE["camel"]
OBJECT_COLOR_MAX = PALETTE["teal"]

CATEGORY_COLORS = {
    "Обзорные маршруты": PALETTE["burnt_orange"],
    "Историко-культурные": PALETTE["terracotta"],
    "Религиозные": PALETTE["chocolate"],
    "Природно-водные": PALETTE["teal"],
    "Гастрономические": PALETTE["camel"],
    "Велосипедные и активные": PALETTE["olive"],
    "Семейные, романтические и вечерние": PALETTE["mustard"],
    "Современные, научные и панорамные": PALETTE["olive"],
    "Татарская культура": PALETTE["mustard"],
    "Тематические и специальные": PALETTE["chocolate"],
}


# ============================================================
# 3. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ОФОРМЛЕНИЯ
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


# ============================================================
# 4. СЕТЕВЫЕ И ПАРСИНГОВЫЕ ФУНКЦИИ
# ============================================================

def http_get(url, timeout=45):
    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
        )

        with urllib.request.urlopen(request, timeout=timeout) as response:
            content = response.read()

        return content.decode("utf-8", errors="replace")

    except Exception as e:
        print(f"Не удалось загрузить: {url}")
        print(str(e))
        return ""


def strip_html(raw_html):
    text = re.sub(r"(?is)<script.*?</script>", " ", raw_html)
    text = re.sub(r"(?is)<style.*?</style>", " ", text)
    text = re.sub(r"(?is)<noscript.*?</noscript>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_spaces(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def normalize_name_for_key(name):
    text = str(name).lower()
    text = text.replace("ё", "е")
    text = text.replace("«", "").replace("»", "")
    text = text.replace('"', "").replace("'", "")
    text = text.replace("—", "-").replace("–", "-")
    text = re.sub(r"\s+", " ", text)
    text = text.strip()

    aliases = {
        "центр семьи казан": "центр семьи казан",
        "центр семьи казань": "центр семьи казан",
        "мечеть кул-шариф": "мечеть кул-шариф",
        "мечеть кул шариф": "мечеть кул-шариф",
        "музей-заповедник казанский кремль": "казанский кремль",
        "казанский кремль": "казанский кремль",
        "кремль": "казанский кремль",
        "улица баумана": "улица баумана",
        "баумана": "улица баумана",
        "набережная озера кабан": "набережная озера кабан",
        "озеро кабан": "набережная озера кабан",
        "татарский государственный академический театр им. галиасгара камала": "театр камала",
        "татарский государственный академический театр имени галиасгара камала": "театр камала",
        "театр камала": "театр камала",
        "кремлевская набережная": "кремлёвская набережная",
        "кремлёвская набережная": "кремлёвская набережная",
        "старо-татарская слобода": "старо-татарская слобода",
        "старотатарская слобода": "старо-татарская слобода",
    }

    return aliases.get(text, text)


def extract_hrefs(raw_html):
    hrefs = []

    for match in re.finditer(r"""href=["']([^"']+)["']""", raw_html, flags=re.I):
        href = html_lib.unescape(match.group(1))
        hrefs.append(href)

    return hrefs


def clean_route_url(href):
    if not href:
        return None

    href = html_lib.unescape(href)
    url = urllib.parse.urljoin(SITE_BASE_URL, href)
    parsed = urllib.parse.urlparse(url)

    if not parsed.netloc.endswith("go.kzn.ru"):
        return None

    path = parsed.path.rstrip("/")

    if path == "/routes":
        return None

    if not path.startswith("/routes/"):
        return None

    parts = path.strip("/").split("/")

    if len(parts) != 2:
        return None

    cleaned = urllib.parse.urlunparse((
        parsed.scheme,
        parsed.netloc,
        path,
        "",
        "",
        ""
    ))

    return cleaned


def collect_route_urls_from_page(url):
    html_text = http_get(url)
    time.sleep(REQUEST_DELAY_SEC)

    urls = set()

    if not html_text:
        return urls

    for href in extract_hrefs(html_text):
        route_url = clean_route_url(href)

        if route_url:
            urls.add(route_url)

    return urls


def collect_route_urls_from_sitemap(sitemap_url, depth=0):
    if depth > 2:
        return set()

    xml_text = http_get(sitemap_url)

    if not xml_text:
        return set()

    time.sleep(REQUEST_DELAY_SEC)

    urls = set()
    locs = re.findall(r"<loc>(.*?)</loc>", xml_text, flags=re.I | re.S)

    for loc in locs:
        loc = html_lib.unescape(strip_html(loc)).strip()

        if not loc:
            continue

        if loc.endswith(".xml") and depth < 2:
            urls.update(collect_route_urls_from_sitemap(loc, depth + 1))
            continue

        route_url = clean_route_url(loc)

        if route_url:
            urls.add(route_url)

    return urls


def collect_all_route_urls():
    urls = set()

    for manual_url in MANUAL_ROUTE_URLS:
        route_url = clean_route_url(manual_url)

        if route_url:
            urls.add(route_url)

    candidate_pages = [ROUTES_START_URL]

    for page_num in range(1, 8):
        candidate_pages.extend([
            f"{ROUTES_START_URL}?PAGEN_1={page_num}",
            f"{ROUTES_START_URL}/?PAGEN_1={page_num}",
            f"{ROUTES_START_URL}?page={page_num}",
            f"{ROUTES_START_URL}/?page={page_num}",
        ])

    for page_url in candidate_pages:
        page_urls = collect_route_urls_from_page(page_url)
        urls.update(page_urls)

    sitemap_candidates = [
        f"{SITE_BASE_URL}/sitemap.xml",
        f"{SITE_BASE_URL}/sitemap_index.xml",
    ]

    for sitemap_url in sitemap_candidates:
        sitemap_urls = collect_route_urls_from_sitemap(sitemap_url)
        urls.update(sitemap_urls)

    return sorted(urls)


def extract_title(raw_html):
    match = re.search(r"<h1[^>]*>(.*?)</h1>", raw_html, flags=re.I | re.S)

    if match:
        title = strip_html(match.group(1))
        return normalize_spaces(title)

    text = strip_html(raw_html)
    match = re.search(r"Маршрут\s+(.+?)\s+Схема маршрута", text, flags=re.I | re.S)

    if match:
        title = normalize_spaces(match.group(1))
        title = title.replace("#", "").strip()
        return title

    title_match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.I | re.S)

    if title_match:
        title = strip_html(title_match.group(1))
        title = re.sub(r"\s*\|\s*.*$", "", title)
        return normalize_spaces(title)

    return "Без названия"


def extract_scheme_names(raw_html):
    text = strip_html(raw_html)

    match = re.search(
        r"Схема маршрута\s*(.*?)\s*Маршрут на карте",
        text,
        flags=re.I | re.S
    )

    if not match:
        match = re.search(
            r"Схема маршрута\s*(.*?)\s*(Показать на карте|Поделиться|Другие маршруты)",
            text,
            flags=re.I | re.S
        )

    if not match:
        return []

    scheme = normalize_spaces(match.group(1))
    scheme = html_lib.unescape(scheme)

    items = re.findall(
        r"(?:^|\s)(\d{1,2})\s+(.+?)(?=\s+\d{1,2}\s+|$)",
        scheme
    )

    names = []

    for _, name in items:
        name = normalize_spaces(name)
        name = re.sub(r"\s*Избранное\s*$", "", name)
        name = re.sub(r"\s*Подробнее\s*$", "", name)
        name = normalize_spaces(name)

        if name:
            names.append(name)

    return names


def extract_yandex_rtext_coordinates(raw_html):
    candidates = []

    texts = [
        raw_html,
        html_lib.unescape(raw_html),
        urllib.parse.unquote(html_lib.unescape(raw_html)),
    ]

    for text in texts:
        for match in re.finditer(r"rtext=([^&\"'<\s]+)", text, flags=re.I):
            candidates.append(match.group(1))

        for match in re.finditer(r"rtext%3D([^&\"'<\s]+)", text, flags=re.I):
            candidates.append(match.group(1))

    best_coords = []

    for candidate in candidates:
        decoded = urllib.parse.unquote(candidate)
        decoded = html_lib.unescape(decoded)

        pairs = decoded.split("~")
        coords = []

        for pair in pairs:
            pair = pair.strip()
            pair = pair.replace("%2C", ",")
            pair = urllib.parse.unquote(pair)

            match_pair = re.match(
                r"^\s*([0-9]+(?:\.[0-9]+)?)\s*,\s*([0-9]+(?:\.[0-9]+)?)\s*$",
                pair
            )

            if not match_pair:
                continue

            lat = float(match_pair.group(1))
            lon = float(match_pair.group(2))

            if 54.0 <= lat <= 57.0 and 47.0 <= lon <= 51.0:
                coords.append((lat, lon))

        if len(coords) > len(best_coords):
            best_coords = coords

    return best_coords


def classify_route(title):
    t = str(title).lower()
    t = t.replace("ё", "е")
    t = t.replace("«", "").replace("»", "")
    t = t.replace("—", "-").replace("–", "-")

    if "первый раз" in t or "обзор" in t:
        return "Обзорные маршруты"

    if any(k in t for k in [
        "сквозь века",
        "лядского",
        "том сойер",
        "старинные усадьбы",
        "исторический маршрут",
        "усадьбы",
        "писател"
    ]):
        return "Историко-культурные"

    if any(k in t for k in [
        "минаретов",
        "православ",
        "двух религ",
        "религ",
        "мечет",
        "храм"
    ]):
        return "Религиозные"

    if any(k in t for k in [
        "на воде",
        "зеленая казань",
        "зелёная казань",
        "парковое",
        "фонтан",
        "набереж",
        "вода"
    ]):
        return "Природно-водные"

    if any(k in t for k in [
        "гастро",
        "органами чувств",
        "архитектура казани на вкус",
        "вкус"
    ]):
        return "Гастрономические"

    if any(k in t for k in [
        "веломаршрут",
        "велофест",
        "спортивное",
        "спорт",
        "велосипед"
    ]):
        return "Велосипедные и активные"

    if any(k in t for k in [
        "детей",
        "приключений",
        "ночного",
        "огни",
        "романтичес",
        "летний день",
        "семей"
    ]):
        return "Семейные, романтические и вечерние"

    if any(k in t for k in [
        "высоты",
        "технолог",
        "трансформац",
        "научная",
        "лобачевского",
        "нанотехнолог",
        "панорам"
    ]):
        return "Современные, научные и панорамные"

    if any(k in t for k in [
        "татарск",
        "старо-татар",
        "татарской души",
        "узоры"
    ]):
        return "Татарская культура"

    return "Тематические и специальные"


def parse_route_page(url):
    raw_html = http_get(url)
    time.sleep(REQUEST_DELAY_SEC)

    if not raw_html:
        return None

    title = extract_title(raw_html)
    names = extract_scheme_names(raw_html)
    coords = extract_yandex_rtext_coordinates(raw_html)
    category = classify_route(title)

    if len(coords) == 0:
        print(f"Нет координат rtext: {title} | {url}")
        return {
            "url": url,
            "title": title,
            "category": category,
            "names": names,
            "coords": [],
            "points": [],
            "status": "no_coords"
        }

    points = []
    max_len = max(len(names), len(coords))

    for i in range(max_len):
        name = names[i] if i < len(names) else f"Точка {i + 1}"
        coord = coords[i] if i < len(coords) else None

        if coord is None:
            continue

        lat, lon = coord

        points.append({
            "seq": i + 1,
            "name": name,
            "lat": lat,
            "lon": lon
        })

    return {
        "url": url,
        "title": title,
        "category": category,
        "names": names,
        "coords": coords,
        "points": points,
        "status": "ok"
    }


# ============================================================
# 5. ДЕМОНСТРАЦИОННЫЙ FALLBACK, ЕСЛИ САЙТ НЕ ОТДАЛ МАРШРУТЫ
# ============================================================

FALLBACK_ROUTES = [
    {
        "url": "fallback",
        "title": "Первый раз в Казани",
        "category": "Обзорные маршруты",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Казанский Кремль", "lat": 55.7985, "lon": 49.1064},
            {"seq": 2, "name": "Мечеть Кул-Шариф", "lat": 55.7980, "lon": 49.1052},
            {"seq": 3, "name": "Улица Баумана", "lat": 55.7895, "lon": 49.1160},
            {"seq": 4, "name": "Площадь Тукая", "lat": 55.7869, "lon": 49.1228},
            {"seq": 5, "name": "Озеро Кабан", "lat": 55.7758, "lon": 49.1195},
        ],
    },
    {
        "url": "fallback",
        "title": "Старо-Татарская слобода и Кабан",
        "category": "Татарская культура",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Площадь Тукая", "lat": 55.7869, "lon": 49.1228},
            {"seq": 2, "name": "Театр Камала", "lat": 55.7830, "lon": 49.1185},
            {"seq": 3, "name": "Озеро Кабан", "lat": 55.7758, "lon": 49.1195},
            {"seq": 4, "name": "Старо-Татарская слобода", "lat": 55.7808, "lon": 49.1158},
            {"seq": 5, "name": "Мечеть Аль-Марджани", "lat": 55.7797, "lon": 49.1188},
        ],
    },
    {
        "url": "fallback",
        "title": "Казань на воде",
        "category": "Природно-водные",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Казанский Кремль", "lat": 55.7985, "lon": 49.1064},
            {"seq": 2, "name": "Кремлёвская набережная", "lat": 55.8033, "lon": 49.1110},
            {"seq": 3, "name": "Центр семьи «Казан»", "lat": 55.8128, "lon": 49.1065},
            {"seq": 4, "name": "НКЦ / Национальная библиотека", "lat": 55.7975, "lon": 49.1330},
        ],
    },
    {
        "url": "fallback",
        "title": "Православная Казань",
        "category": "Религиозные",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Благовещенский собор", "lat": 55.7989, "lon": 49.1058},
            {"seq": 2, "name": "Казанско-Богородицкий монастырь", "lat": 55.7956, "lon": 49.1122},
            {"seq": 3, "name": "Петропавловский собор", "lat": 55.7929, "lon": 49.1151},
            {"seq": 4, "name": "Богоявленский собор", "lat": 55.7895, "lon": 49.1175},
        ],
    },
    {
        "url": "fallback",
        "title": "Казань органами чувств",
        "category": "Гастрономические",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Музей чак-чака", "lat": 55.7793, "lon": 49.1145},
            {"seq": 2, "name": "Старо-Татарская слобода", "lat": 55.7808, "lon": 49.1158},
            {"seq": 3, "name": "Дом чая", "lat": 55.7880, "lon": 49.1160},
            {"seq": 4, "name": "Улица Баумана", "lat": 55.7895, "lon": 49.1160},
        ],
    },
    {
        "url": "fallback",
        "title": "Вечерняя Казань",
        "category": "Семейные, романтические и вечерние",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Казанский Кремль", "lat": 55.7985, "lon": 49.1064},
            {"seq": 2, "name": "Дворец земледельцев", "lat": 55.8007, "lon": 49.1116},
            {"seq": 3, "name": "Кремлёвская набережная", "lat": 55.8033, "lon": 49.1110},
            {"seq": 4, "name": "Центр семьи «Казан»", "lat": 55.8128, "lon": 49.1065},
        ],
    },
    {
        "url": "fallback",
        "title": "Казань с высоты",
        "category": "Современные, научные и панорамные",
        "status": "ok",
        "points": [
            {"seq": 1, "name": "Центр семьи «Казан»", "lat": 55.8128, "lon": 49.1065},
            {"seq": 2, "name": "Колесо обозрения «Вокруг света»", "lat": 55.8167, "lon": 49.1325},
            {"seq": 3, "name": "Ак Барс Арена", "lat": 55.8215, "lon": 49.1601},
        ],
    },
]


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
# 7. СБОР ДАННЫХ С ОФИЦИАЛЬНОГО ПОРТАЛА
# ============================================================

print("Сбор ссылок на официальные маршруты...")

route_urls = collect_all_route_urls()

print(f"Найдено URL страниц маршрутов: {len(route_urls)}")

if len(route_urls) < EXPECTED_ROUTES:
    print(
        f"Предупреждение: найдено меньше {EXPECTED_ROUTES} маршрутов. "
        "Скрипт продолжит работу."
    )

routes_data = []

for i, url in enumerate(route_urls, start=1):
    print(f"[{i}/{len(route_urls)}] Обработка маршрута: {url}")

    route = parse_route_page(url)

    if route is None:
        continue

    routes_data.append(route)

routes_ok = [
    r for r in routes_data
    if r.get("status") == "ok" and len(r.get("points", [])) >= 2
]

print(f"Маршрутов с координатами: {len(routes_ok)}")

if len(routes_ok) == 0 and USE_FALLBACK_IF_SCRAPE_FAILS:
    print("Автоматический сбор не дал маршрутов. Используется встроенный демонстрационный набор.")
    routes_ok = FALLBACK_ROUTES
    routes_data = FALLBACK_ROUTES

if len(routes_ok) == 0:
    raise RuntimeError(
        "Не удалось получить ни одного маршрута с координатами. "
        "Проверь интернет, доступность сайта go.kzn.ru или добавь ссылки в MANUAL_ROUTE_URLS."
    )

with open(OUT_RAW_JSON, "w", encoding="utf-8") as f:
    json.dump(routes_data, f, ensure_ascii=False, indent=2)

print(f"Сырой JSON сохранён: {OUT_RAW_JSON}")


# ============================================================
# 8. СОЗДАНИЕ СЛОЁВ WGS84
# ============================================================

routes_layer_wgs = QgsVectorLayer(
    "LineString?crs=EPSG:4326",
    "Официальные туристские маршруты, WGS84",
    "memory"
)

routes_provider = routes_layer_wgs.dataProvider()
routes_provider.addAttributes([
    QgsField("route_id", QVariant.Int),
    QgsField("route_name", QVariant.String),
    QgsField("category", QVariant.String),
    QgsField("point_n", QVariant.Int),
    QgsField("url", QVariant.String),
])
routes_layer_wgs.updateFields()


route_points_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Точки официальных маршрутов, WGS84",
    "memory"
)

route_points_provider = route_points_wgs.dataProvider()
route_points_provider.addAttributes([
    QgsField("route_id", QVariant.Int),
    QgsField("route_name", QVariant.String),
    QgsField("category", QVariant.String),
    QgsField("seq", QVariant.Int),
    QgsField("object_name", QVariant.String),
    QgsField("url", QVariant.String),
])
route_points_wgs.updateFields()


unique_objects_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Уникальные объекты официальных маршрутов, WGS84",
    "memory"
)

unique_provider = unique_objects_wgs.dataProvider()
unique_provider.addAttributes([
    QgsField("object_name", QVariant.String),
    QgsField("mentions", QVariant.Int),
    QgsField("routes_n", QVariant.Int),
    QgsField("categories", QVariant.String),
    QgsField("routes", QVariant.String),
])
unique_objects_wgs.updateFields()


label_points_wgs = QgsVectorLayer(
    "Point?crs=EPSG:4326",
    "Подписи ключевых объектов, WGS84",
    "memory"
)

label_provider = label_points_wgs.dataProvider()
label_provider.addAttributes([
    QgsField("object_name", QVariant.String),
    QgsField("mentions", QVariant.Int),
])
label_points_wgs.updateFields()


# ============================================================
# 9. ЗАПОЛНЕНИЕ СЛОЁВ
# ============================================================

object_stats = {}
route_rows = []
point_rows = []

for route_id, route in enumerate(routes_ok, start=1):
    title = route["title"]
    category = route.get("category", classify_route(title))
    url = route.get("url", "")
    points = route["points"]

    qgs_points = []

    for point in points:
        lon = float(point["lon"])
        lat = float(point["lat"])
        qgs_points.append(QgsPointXY(lon, lat))

    if len(qgs_points) < 2:
        continue

    line_feature = QgsFeature(routes_layer_wgs.fields())
    line_feature.setGeometry(QgsGeometry.fromPolylineXY(qgs_points))
    line_feature.setAttributes([
        route_id,
        title,
        category,
        len(points),
        url
    ])
    routes_provider.addFeature(line_feature)

    route_rows.append({
        "route_id": route_id,
        "route_name": title,
        "category": category,
        "points_count": len(points),
        "url": url
    })

    for point in points:
        seq = int(point["seq"])
        object_name = normalize_spaces(point["name"])
        lon = float(point["lon"])
        lat = float(point["lat"])

        pt_feature = QgsFeature(route_points_wgs.fields())
        pt_feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
        pt_feature.setAttributes([
            route_id,
            title,
            category,
            seq,
            object_name,
            url
        ])
        route_points_provider.addFeature(pt_feature)

        point_rows.append({
            "route_id": route_id,
            "route_name": title,
            "category": category,
            "seq": seq,
            "object_name": object_name,
            "lat": lat,
            "lon": lon,
            "url": url
        })

        key = normalize_name_for_key(object_name)

        if key not in object_stats:
            object_stats[key] = {
                "object_name": object_name,
                "sum_lat": 0.0,
                "sum_lon": 0.0,
                "mentions": 0,
                "routes": set(),
                "categories": set(),
            }

        object_stats[key]["sum_lat"] += lat
        object_stats[key]["sum_lon"] += lon
        object_stats[key]["mentions"] += 1
        object_stats[key]["routes"].add(title)
        object_stats[key]["categories"].add(category)


object_rows = []

for key, stat in object_stats.items():
    mentions = int(stat["mentions"])
    avg_lat = stat["sum_lat"] / mentions
    avg_lon = stat["sum_lon"] / mentions
    routes_list = sorted(stat["routes"])
    categories_list = sorted(stat["categories"])

    feat = QgsFeature(unique_objects_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(avg_lon, avg_lat)))
    feat.setAttributes([
        stat["object_name"],
        mentions,
        len(routes_list),
        "; ".join(categories_list),
        "; ".join(routes_list)
    ])
    unique_provider.addFeature(feat)

    object_rows.append({
        "object_name": stat["object_name"],
        "mentions": mentions,
        "routes_n": len(routes_list),
        "categories": "; ".join(categories_list),
        "routes": "; ".join(routes_list),
        "lat": avg_lat,
        "lon": avg_lon
    })


# Подписи — только повторяющиеся объекты.
for row in object_rows:
    if int(row["mentions"]) < LABEL_MIN_MENTIONS:
        continue

    feat = QgsFeature(label_points_wgs.fields())
    feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(row["lon"], row["lat"])))
    feat.setAttributes([
        row["object_name"],
        int(row["mentions"])
    ])
    label_provider.addFeature(feat)


routes_layer_wgs.updateExtents()
route_points_wgs.updateExtents()
unique_objects_wgs.updateExtents()
label_points_wgs.updateExtents()

print(f"Уникальных объектов: {len(object_rows)}")


# ============================================================
# 10. СОХРАНЕНИЕ CSV
# ============================================================

with open(OUT_ROUTES_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = ["route_id", "route_name", "category", "points_count", "url"]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(route_rows)

with open(OUT_POINTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = ["route_id", "route_name", "category", "seq", "object_name", "lat", "lon", "url"]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(point_rows)

with open(OUT_OBJECTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = ["object_name", "mentions", "routes_n", "categories", "routes", "lat", "lon"]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(
        sorted(
            object_rows,
            key=lambda x: x["mentions"],
            reverse=True
        )
    )

print(f"CSV маршрутов сохранён: {OUT_ROUTES_CSV}")
print(f"CSV точек сохранён: {OUT_POINTS_CSV}")
print(f"CSV уникальных объектов сохранён: {OUT_OBJECTS_CSV}")


# ============================================================
# 11. ПЕРЕПРОЕЦИРОВАНИЕ В EPSG:32639
# ============================================================

routes_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": routes_layer_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
routes_layer.setName("Официальные туристские маршруты")


route_points_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": route_points_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
route_points_layer.setName("Точки официальных маршрутов")


unique_objects_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": unique_objects_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
unique_objects_layer.setName("Объекты официальных маршрутов")


label_points_layer = processing.run(
    "native:reprojectlayer",
    {
        "INPUT": label_points_wgs,
        "TARGET_CRS": TARGET_CRS,
        "OUTPUT": "TEMPORARY_OUTPUT"
    }
)["OUTPUT"]
label_points_layer.setName("Подписи ключевых объектов")


# ============================================================
# 12. СТИЛИЗАЦИЯ СЛОЁВ
# ============================================================

def style_routes(layer):
    categories = []
    used_categories = sorted(set([f["category"] for f in layer.getFeatures()]))

    for category in used_categories:
        base_color = CATEGORY_COLORS.get(category, PALETTE["chocolate"])

        symbol = QgsLineSymbol.createSimple({
            "color": with_alpha(base_color, 185),
            "width": "0.75"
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


def make_object_symbol(size, color):
    return marker_without_outline(
        size=size,
        color=with_alpha(color, 210)
    )


def style_unique_objects(layer):
    ranges = [
        QgsRendererRange(
            1,
            1.5,
            make_object_symbol(3.0, OBJECT_COLOR_LOW),
            "1 маршрут"
        ),
        QgsRendererRange(
            1.5,
            3.5,
            make_object_symbol(4.5, OBJECT_COLOR_MEDIUM),
            "2–3 маршрута"
        ),
        QgsRendererRange(
            3.5,
            5.5,
            make_object_symbol(6.3, OBJECT_COLOR_HIGH),
            "4–5 маршрутов"
        ),
        QgsRendererRange(
            5.5,
            1000,
            make_object_symbol(8.5, OBJECT_COLOR_MAX),
            "6 и более маршрутов"
        ),
    ]

    renderer = QgsGraduatedSymbolRenderer("mentions", ranges)
    renderer.setMode(QgsGraduatedSymbolRenderer.Custom)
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


def style_label_points(layer):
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
    label_format.setSize(8)
    label_format.setColor(qcolor(TEXT_COLOR))

    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.15)
    buffer.setColor(qcolor(MAP_BACKGROUND))

    label_format.setBuffer(buffer)

    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "object_name"
    set_label_placement_over_point(label_settings)
    label_settings.setFormat(label_format)

    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


style_routes(routes_layer)
style_unique_objects(unique_objects_layer)
style_label_points(label_points_layer)


# ============================================================
# 13. ПРОЕКТ, ФОН И ГРАНИЦА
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
    print("Подложка отключена: карта оформляется в единой палитре.")

boundary_layer = prepare_city_boundary()

if boundary_layer is not None:
    style_city_boundary(boundary_layer)
    project.addMapLayer(boundary_layer)

project.addMapLayer(routes_layer)
project.addMapLayer(unique_objects_layer)
project.addMapLayer(label_points_layer)

# Слой route_points_layer можно добавить для проверки,
# но на итоговой карте он обычно не нужен.
# project.addMapLayer(route_points_layer)


# ============================================================
# 14. ЭКСТЕНТ КАРТЫ
# ============================================================

if boundary_layer is not None:
    extent = boundary_layer.extent()
    extent.combineExtentWith(routes_layer.extent())
else:
    extent = routes_layer.extent()

extent.grow(1500)

try:
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().refresh()
except Exception:
    pass


# ============================================================
# 15. МАКЕТ И ЭКСПОРТ
# ============================================================

if EXPORT_LAYOUT:
    layout_name = "Карта 1. Официальный туристский каркас Казани"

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

    # Бежевый фон страницы.
    add_page_background(layout)

    # Заголовок.
    title = QgsLayoutItemLabel(layout)
    title.setText("Карта 1. Официальный туристский каркас Казани")
    title.setFont(QFont("Georgia", 18, QFont.Bold))
    set_layout_label_color(title, TEXT_COLOR)
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(
        QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
    )

    # Подзаголовок.
    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(
        "Официальные маршруты портала go.kzn.ru: линии маршрутов и повторяемость объектов"
    )
    subtitle.setFont(QFont("Arial", 9))
    set_layout_label_color(subtitle, TEXT_COLOR)
    subtitle.adjustSizeToText()
    layout.addLayoutItem(subtitle)
    subtitle.attemptMove(
        QgsLayoutPoint(10, 19, QgsUnitTypes.LayoutMillimeters)
    )

    # Основная карта.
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

    # Легенда.
    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Условные обозначения")
    legend.setLinkedMap(map_item)
    style_legend_palette(legend)
    layout.addLayoutItem(legend)

    legend.attemptMove(
        QgsLayoutPoint(315, 35, QgsUnitTypes.LayoutMillimeters)
    )

    legend.attemptResize(
        QgsLayoutSize(90, 150, QgsUnitTypes.LayoutMillimeters)
    )

    # Масштабная линейка.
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
        QgsLayoutPoint(315, 195, QgsUnitTypes.LayoutMillimeters)
    )

    # Методическая подпись.
    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Метод: автоматическое извлечение схем маршрутов и координат rtext из ссылок Яндекс.Карт. "
        "Размер точки показывает количество официальных маршрутов, в которых встречается объект. "
        f"Обработано маршрутов с координатами: {len(routes_ok)}; уникальных объектов: {len(object_rows)}."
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


print("Готово. Карта 1 официального туристского каркаса Казани создана в заданной палитре.")
print(f"Папка проекта: {BASE_DIR}")