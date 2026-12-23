# ============================================================
# ПАЛИТРА КАРТЫ
# На основе референса:
# terracotta, olive, mustard, burnt orange, teal,
# camel, chocolate, warm beige.
# ============================================================

PALETTE = {
    "terracotta": "164,82,55",       # терракота
    "olive": "107,111,61",          # оливковый
    "mustard": "197,143,58",        # горчичный
    "burnt_orange": "166,72,31",    # жжёный оранжевый
    "teal": "28,78,80",             # тёмный teal
    "camel": "178,125,57",          # camel
    "chocolate": "57,30,20",        # шоколадный
    "warm_beige": "221,190,134",    # тёплый бежевый
    "paper": "247,240,222",         # светлый фон
}

# Отключаем цветную OSM-подложку, чтобы вся карта была в единой палитре.
# Если нужна подложка, поставь True, но тогда карта уже не будет полностью в палитре.
USE_BASEMAP = False

# Цвет фона карты и страницы.
MAP_BACKGROUND = PALETTE["paper"]

# Текст на карте.
TEXT_COLOR = PALETTE["chocolate"]

# Граница города.
BOUNDARY_COLOR = PALETTE["chocolate"]

# Цвет объектов.
OBJECT_COLOR_LOW = PALETTE["warm_beige"]
OBJECT_COLOR_MEDIUM = PALETTE["mustard"]
OBJECT_COLOR_HIGH = PALETTE["camel"]
OBJECT_COLOR_MAX = PALETTE["teal"]