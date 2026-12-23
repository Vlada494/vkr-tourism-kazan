"""Чтение анкеты, поиск проверяемых фрагментов и подсчёт по уникальным ID."""
import csv
import json
import re
from collections import Counter, defaultdict
from hashlib import sha1

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from sources import file

GROUPS = {
    "Да, живу в Казани": "Нынешние",
    "Раньше жил(а) в Казани, сейчас нет": "Бывшие",
    "Живу рядом с Казанью, но часто бываю в городе": "Живут рядом",
    "Нет, я не живу и не жил(а) в Казани": "Никогда не жили",
}
MULTI = {
    "I": "I J K L M N O P Q R".split(), "T": "T U V W X Y Z".split(),
    "AI": "AI AJ AK AL AM AN AO AP AQ AR AS AT AU".split(),
    "BC": "BC BD BE BF BG BH BI BJ BK BL BM".split(),
}
OTHER = {"S":"R", "AA":"Z", "AV":"AU", "BN":"BM", "BU":"BT"}
GATES = {"BB":"BA", "BP":"BO", "BW":"BV"}
OPEN = {
    "H": "Использование", "AC": "Образ города", "AD": "Структура города", "AE": "Использование",
    "AF": "Перемещения", "AG": "Ответ об избегании", "AH": "Использование",
    "AV": "Ценимое качество", "AW": "Неприятная оценка",
    "AX": "Рекомендация впервые", "AY": "Рекомендация знакомому с городом",
    "AZ": "Редко показывают", "BB": "Туристская многолюдность", "BP": "Ограничить популяризацию",
    "S":"Занятие при перемещении", "AA":"Способ перемещения", "BN":"Возможное последствие",
}
CLOSED = {
    "AB": "Частота посещения центра", "BA":"Воспринимаемая многолюдность (общий вопрос)",
    "BO":"Ограничить популяризацию (общий вопрос)", "BQ":"Интерес вне популярных маршрутов",
    "I":"Занятие при перемещении", "T":"Способ перемещения", "AI":"Ценимое качество",
    "BC":"Возможное последствие",
}
POSITIVE = {"Да","Скорее да"}
Q_PURPOSE = {
    "G":"Контекст места проживания. Открытый текст исключён из аналитической выгрузки",
    "F":"Длительность проживания", "E":"Четыре группы проживания",
    "AH":"Посещение в контексте досуга. Конкретное действие кодируется при прямом указании",
    "AI":"Причины на уровне ответа AH. Возможна связь с единственным однозначным объектом при ручной проверке",
    "AF":"Свидетельства перемещений. Перечни не превращаются в маршруты",
    "AG":"Различение намеренного избегания, неудобства, неосвоенности и отсутствия потребности",
    "BW":"Поле связи. Значения исключены из выгрузки",
    "BV":"Согласие на контакт, исключено из аналитической выгрузки",
    "D":"Аудит длительности без отбраковки",
}
OPEN_COLS = set(OPEN) | {"G","BU","BW"}
TIME = {"AX":"Гипотетическая рекомендация", "AY":"Гипотетическая рекомендация",
        "AZ":"Оценка / предложение", "BP":"Пожелание", "BB":"Оценка на момент опроса",
        "AC":"Образ на момент опроса", "AD":"Образ на момент опроса"}
TYPE = {"object":"Именованный объект","linear":"Протяжённый объект",
        "broad":"Территория","ambiguous":"Неопределённый объект","type":"Тип мест",
        "outside":"За пределами Казани"}

# Эти совпадения из ранее созданного словаря имеют более широкий смысл в анкете.
OVERRIDES = {
    "hermitage_garden": (None, r"(?:сад\w*|парк\w*) [«\"]?эрмитаж\w*"),
    "kaban": ("Кабан — озеро или набережная не уточнены", r"\bкабан\w*\b"),
    "kamal_old": (None, r"стар\w* (?:здани\w* )?театр\w* камал\w*|стар\w* камал\w*|камал\w* стар\w*"),
    "tukay_square": (None, r"пл(?:ощадь|ощади|\.)\s*(?:г[ао]бдулл?ы?\s*)?тука[яйю]"),
    "chasha": (None, r"\bчаш(?:а|и|у|е|ей)\b|центр семьи\s*[«\" ]?казан\w*"),
    "uram": (None, r"(?<!зур )\bурам\b"),
    "station": (None, r"центральн\w* (?:жд |ж д |железнодорожн\w* )?вокзал\w*|вокзал\w* (?:казань[- ]1|центральн\w*)"),
    "library": ("Национальная библиотека Республики Татарстан", r"национальн\w* библиотек\w*|нац\.? ?библиотек\w*|нацбиблиотек\w*"),
    "metro_amet": (None, r"(?:метро|м\.)\s*[«\"]?амет[ь]?ев\w*"),
    "metro_kozya": ("Козья слобода — территория или станция", r"козь[яею]\s+сл[ао]бод\w*|козья слабода"),
    "avia_district": (None, r"авиаст+р?о?ител\w* (?:район\w*)?|авиастро[йюея]\b|авиак\b|\bавик\b"),
    "central_market": (None, r"центральн\w* рын\w*|рын\w* центральн\w*|колхозн\w* рын\w*"),
    "smena": (None, r"(?:цск|центр современн\w* культур\w*|арт-пространство)\s*[«\"]?смен\w*|[«\"]смена[»\"]"),
    "pyramid": (None, r"(?:крк|пирамида)\s*[«\"]?пирамида|\bпирамида\b"),
    "fountain_clock": (None, r"час\w* (?:на )?(?:ул\.\s*)?бауман\w*"),
    "kfu": ("Казанский федеральный университет — корпус не уточнён", None),
    "gorky": (None, r"(?:парк\w*|цпкио)\s*(?:им\.?\s*)?горьк\w*|горьковск\w* парк\w*|\bцпкио\b"),
    "gorkomet": (None, r"гор[хк]инск[\w -]*(?:лес|парк)|горьковско[\w -]*(?:лес|парк)|[оа]мет[ь]?евск\w* (?:лес|парк)"),
    "lyadsky": (None, r"ля[дт]ск\w* (?:сад\w*|парк\w*|садик\w*|сквер\w*)|ля[дт]ской\b"),
    "kazanmall": (None, r"казан[ь -]*мо[ллы]+\w*|казан\s*мол\w*|kazan\s*mall"),
    "yuzhny": (None, r"(?:тц\s*[«\"]?южн(?:ый|ом|ого|ому)|\bюжн(?:ый|ом|ого|ому)\b(?!\s+(?:тракт|част|район|вокзал)))"),
    "kremlin_bank": (None, r"кремлевск\w* набережн\w*|набережн\w* кремлевск\w*|набережн\w* (?:около|возле|у) кремл\w*|наб\.\s*(?:кремл\w*)|набережн\w* со стороны кремл\w*"),
}
EXCLUDE = set("salt volna bazaar skazka soloma wheel southern_mall_unknown bell_tower".split())
AMBIG = set("kaban metro_kozya kfu station_unspecified kamal_unspecified kazanka_bank embankment dubrav_street".split())
ADD = [
    ("kaban_low","Озеро Нижний Кабан","broad",r"(?:озер\w* )?нижн\w* кабан\w*"),
    ("kaban_bank","Набережная Кабана","linear",r"наб(?:ережн\w*|\.)\s*(?:оз\.?\s*|озер\w*\s*)?(?:нижн\w*\s+)?кабан\w*"),
    ("kaban_lake","Озеро Кабан — часть не уточнена","ambiguous",r"озер\w* кабан\w*"),
    ("ncc","НКЦ «Казань» — историческое название / зона","ambiguous",r"\bнкц\b"),
    ("koltso_vague","Кольцо — площадь, ТРК или окрестности","ambiguous",r"\bкольц[оаеу]\b"),
    ("hermitage_vague","Эрмитаж — сад или музейный центр","ambiguous",r"\bэрмитаж\w*"),
    ("metro_kozya_exact","Станция метро «Козья слобода»","object",r"(?:метро|м\.)\s*[«\"]?козь[яею] сл[ао]бод\w*"),
    ("amet_area","Аметьево","broad",r"\bамет[ь]?ев[оаеу]\b"),
    ("baumana_short","Улица Баумана","linear",r"(?<!\w)бау(?!\w)"),
    ("kazan_river","Казанка","linear",r"\bказанк\w*"),
    ("volga_river","Волга","linear",r"\bволг[аиуеой]+\b"),
    ("hakim_street","Улица Сибгата Хакима","linear",r"(?:ул\.\s*)?(?:(?:сибгата|с\.)\s*)?хаким[ауе]\b"),
    ("chistopol","Чистопольская улица","linear",r"(?:ул\.\s*)?чистопольск\w*"),
    ("wood_streets","Деревянные улицы — тип мест","type",r"маленьк\w* деревянн\w* улоч\w*"),
    ("center_banks","Участок между ТРК «Кольцо» и Чашей — границы не заданы","ambiguous",r"от трц кольца до чаши"),
    ("near_kremlin","Окрестности Казанского Кремля","ambiguous",r"(?:в район\w*|район|около|возле|вокруг|рядом с) кремл\w*"),
    ("old_kamal_near","Окрестности старого здания театра Камала","ambiguous",r"возле старого театра камала"),
    ("park_types","Парки и скверы","type",r"\bпарки\b|\bскверы\b"),
    ("industrial_types","Промзоны","type",r"\bпромзон\w*\b"),
    ("outskirts_type","Окраины / спальные районы","type",r"спальн\w* район\w*|\bокраин\w*"),
    ("noks_spusk","Ноксинский спуск","linear",r"ноксинск\w* спуск\w*"),
    ("white_flowers","Бульвар «Белые цветы»","linear",r"(?:сквер\s+|бульвар\s+)?белые цветы"),
    ("locomotive","Пляж «Локомотив»","object",r"пляж\w* локомотив\w*"),
    ("arackino","Старое Аракчино","broad",r"стар\w* аракч\w*"),
    ("airport_vague","Аэропорт — не уточнён","ambiguous",r"\bаэропорт\w*"),
    ("rih","Раифа / Раифский монастырь","broad",r"раи[фв]\w* (?:монастыр\w*|источник\w*)|\bраиф[аеуы]\b"),
    ("sv","Свияжск","broad",r"\bсвияж\w*"),
    ("bolgar","Болгар","broad",r"\bболгар[ыае]?\b"),
    ("upper_uslon","Верхний Услон","broad",r"верхн\w* услон\w*"),
    ("sotsgorod","Соцгород","broad",r"\bсоцгород\w*"),
    ("wood_streets_k","Деревянные улицы около КГАСУ","ambiguous",r"деревянн\w* улоч\w* около кгасу"),
    ("tugan","Комплекс «Туган Авылым»","broad",r"(?:парк\s*)?[«\"]?туган авылым"),
    ("chak","Музей чак-чака","object",r"музе\w* чак[ -]?чак\w*"),
    ("moon","Обсерватория — объект не уточнён","ambiguous",r"обс?ерватори\w*"),
    ("volga_bank","Берег Волги — участок не уточнён","ambiguous",r"(?:берег\w*|набережн\w*) волг\w*"),
    ("mama","Мамадышский тракт","linear",r"мамадышск\w* тракт\w*|мама(?:ма)?дышк\w*"),
    ("yudino","Юдино","broad",r"\bюдин[оаеу]\b"),
    ("gorb_bridge","Горбатый мост","linear",r"горбат\w* мост\w*"),
    ("d_univ","Деревня Универсиады","broad",r"деревн\w* универсиад\w*"),
    ("fms","ФМС — отделение не уточнено","ambiguous",r"\bфмс\b"),
    ("pass_pros","Пешеходный переход у проспекта Победы","ambiguous",r"(?:подземн\w* )?переход\w* (?:у )?проспект\w* победы"),
    ("pros_vague","Проспект — не уточнён","ambiguous",r"(?<!универсиады )\bпроспект\b(?!\s+(?:победы|амирхана|универсиады))"),
    ("church_types","Храмы / церкви — тип мест","type",r"\bцеркви\b|\bмонастыри\b|\bмечети\b"),
    ("mall_types","Торговые центры — тип мест","type",r"торгов\w* центр[ыаов]+"),
    ("coffee_types","Кофейни / кафе — тип мест","type",r"\bкофейни\b|\bрестораны\b"),
    ("go_out","Загородные места — без уточнения","type",r"\bза\s*городом\b|\bзагород\b|\bпригороде\b"),
]
for street in (r"Столбова|Столбов[аойу]+",r"Вишневского|Вишневск\w*",r"Фрунзе|Фрунзе",
               r"Декабристов|Декабристов",r"Карла Маркса|(?:к\.\s*|карла\s+)?маркса",
               r"Пушкина|Пушкин[ауеой]+",r"Большая Красная|(?:больш\w*|б\.)\s*красн\w*",
               r"Гвардейская|Гвардейск\w*",r"Ершова|Ершов[ауеой]+",r"Хлебозаводская|Хлебозаводск\w*",
               r"Московская|(?:ул\.\s*|улиц\w*\s+)московск\w*",r"Лобачевского|Лобачевского",
               r"Островского|Островского",r"Татарстан|(?:ул\.\s*|улиц\w*\s+)татарстан",
               r"Амирхана|Амирхан[ауеой]+",r"Муштари|Муштари",r"Айвазовского|Айвазовского",
               r"Волкова|Волков[ауеой]+",r"Нариманова|Нариманов[ауеой]+",r"Карбышева|Карбышева",
               r"Аделя Кутуя|аделя кутуя|кутуйка",r"Тукаевская|Тукаевск\w*",
               r"Габдуллы Тукая|(?:ул(?:ица|ицы|\.)?\s*|габдуллы\s+)тукая",
               r"Модельная|улиц\w* модельн\w*",r"Мазита Гафури|(?:мазита\s+)?гафури",
               r"Техническая|(?:ул(?:ица|ицы|\.)?\s+)техническ\w*",
               r"Большая Крыловка|больш\w* крылов\w*",r"Павлюхина|павлюхин[ауеой]+",
               r"Горького|(?:ул\.|улиц\w*)\s*горького",r"Гоголя|гоголя",r"Жуковского|жуковского",
               r"Ульянова-Ленина|ульянова[ -]ленина",r"Чернышевского|чернышевского",
               r"Шоссейная|шоссейн\w*",r"Касаткина|касаткин\w*",r"Миславского|миславского"):
    name, pat = street.split("|", 1)
    ADD.append(("street_"+name, "Улица "+name, "linear", pat))

def fold(text):
    return text.casefold().replace("ё","е")

def canonical_key(text):
    return " ".join(re.findall(r"[\w]+", fold(text)))

def digest(text):
    return sha1(text.encode("utf-8")).hexdigest()[:12]

def private(text, addr=""):
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[a-zа-я]{2,}|(?<!\w)@[\w_]{4,}|(?<!\w)(?:\+7|8)[ .()\-]*(?:\d[ .()\-]*){9}\d", "[контакт изъят]", text, flags=re.I)
    # Обобщение точного адреса и адресных привязок в исходных маршрутах.
    if addr and len(addr)>5 and re.search(r"\d",addr):
        text = re.sub(re.escape(addr), "[адрес изъят]", text, flags=re.I)
    text = re.sub(r"(?i)(дом\s*\()[^)]{2,80}\)", r"\1[адрес изъят])", text)
    text = re.sub(r"(?i)(?:адрес дома|номер квартиры):[^\n.;]+", "[адрес изъят]", text)
    return text

class Gazetteer:
    def __init__(self):
        self.refs = defaultdict(dict)
        with file("S18").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream, delimiter=";"):
                for alias in [row["canonical_name"], *json.loads(row["original_aliases"] or "[]")]:
                    self.refs[canonical_key(alias)][row["place_id"]] = row
        rules = []
        with file("S19").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                key = row["key"]
                if key in EXCLUDE:
                    continue
                name, pat = OVERRIDES.get(key,(None,None))
                rules.append((key,name or row["name"],"ambiguous" if key in AMBIG else row["kind"],pat or row["patterns"],row["lookup"]))
        rules += [(*r, "") for r in ADD]
        # Один вариант названия из проекта ищется целиком и только при однозначном совпадении.
        known = {canonical_key(s) for _, name, _, _, lookup in rules for s in (name,lookup)}
        for alias, opts in self.refs.items():
            if (len(opts)==1 and len(alias.split())>=2 and len(alias)>8 and alias not in known
                and not re.search(r"\d|(?:^| )(?:район|окрестности|набережная|кольцо|эрмитаж|театр|улица|метро)(?: |$)",alias)):
                ref = next(iter(opts.values()))
                if ref["geometry_type"] in {"точка", "территория", "линия"} and ref["type"] not in {"маршрут"}:
                    rules.append(("ref_"+ref["place_id"],ref["canonical_name"],
                                  {"точка":"object","территория":"broad","линия":"linear"}[ref["geometry_type"]],
                                  re.escape(alias).replace(r"\ ",r"\s+"),alias))
        self.rules = [(key,name,kind,re.compile(r"(?<!\w)(?:"+pat+r")(?!\w)", re.I),lookup)
                      for key,name,kind,pat,lookup in rules if pat]
        self.variants = {}

    def register(self, name, kind, raw, basis, lookup="", ref_ok=True):
        opts = self.refs.get(canonical_key(name),{}) or self.refs.get(canonical_key(lookup),{})
        ref = next(iter(opts.values())) if len(opts)==1 and kind not in ("ambiguous","type") and ref_ok else None
        if ref and kind=="broad" and re.match(r"(?i)(?:станция )?метро",ref["canonical_name"]):
            ref=None
        if ref and canonical_key(ref["canonical_name"]) in {canonical_key(name),canonical_key(lookup)}:
            name=ref["canonical_name"]
        pid = ref["place_id"] if ref else "L1_"+digest(canonical_key(name) + "|" + kind)
        geom = (ref["geometry_type"] or "нет") if ref else ""
        geo = "Проверить контур и границы" if kind in {"linear","broad"} else "Проверить точку"
        if kind in ("ambiguous","type"):
            geo = "Точная привязка не установлена"
        elif ref and geom not in ("","нет"):
            geo = "Есть геометрия в справочнике, требуется сверка контекста"
        if ref:
            basis += " + однозначное совпадение с S18"
        self.variants[pid,raw] = [pid, raw, name, TYPE.get(kind,kind), ref["place_id"] if ref else "",
                                  basis, "неопределённо" if kind=="ambiguous" else "по формулировке",
                                  geom, geo]
        return pid,name,kind

    def find(self,text):
        candidates = []
        for key,name,kind,pat,lookup in self.rules:
            for m in pat.finditer(fold(text)):
                start,end=m.span()
                # Родовое «центр» в названии центра и ложные буквальные совпадения.
                if key=="center" and (re.match(r"\s+(?:семьи|гребных|современн|искусств|культур|республики|баумана)",fold(text[end:]))
                                      or re.search(r"\b(?:торговый|торговом|арт|тц|трц)\s*$",fold(text[:start]))):
                    continue
                candidates.append((start,end,key,name,kind,lookup))
        chosen=[]
        for cand in sorted(candidates,key=lambda m:(m[0]-m[1],m[0])):
            if not any(cand[0]<end and cand[1]>start for start,end,*_ in chosen):
                chosen.append(cand)
        return sorted(chosen)

    def use(self,m,text):
        a,b,key,name,kind,lookup=m
        return self.register(name,kind,text[a:b],"правило Л1: "+key,lookup,ref_ok=key!="amet_area")

def status(text):
    v=fold(text).strip().strip(".!?,; )")
    if not text.strip():
        return "Пусто"
    if re.fullmatch(r"[\W_]+|0",text.strip()):
        return "Технический символ"
    if v in {"нет", "таких нет", "нет таких", "таких мест нет", "нет таких мест",
             "нет такого списка у меня", "нет, люблю все", "у меня все места в казани вызывают положительные эмоции",
             "пока не столкнулась с такими"}:
        return "Прямое отрицание"
    if re.fullmatch(r"(?:пока\s+(?:сама\s+)?)?не\s*знаю(?: таких мест(?:, особо не гуляю\(?)?|,?\s*не думал[а]?|, изучаю город)?|не помню(?: таких эмоций)?|не могу вспомнить|да хз, я сам особо не шарю|мне не известно, что показывают туристам",v):
        return "Не знаю / не помню"
    if v.startswith("затрудняюсь ответить") or v in {"затрудняюсь","не могу сказать","сложно сказать","не задумывалась над этим, вроде нет"}:
        return "Затруднение"
    if re.fullmatch(r"(?:писал[а]?|сказал[а]?|указал[а]?|ответил[а]?) выше|см\.? выше|как выше|перечисленные ранее районы", v):
        return "Отсылка"
    if v=="не хочу отвечать":
        return "Отказ"
    return "Содержательно"

def split_stat(group, question, status_by):
    available = list(status_by[group,question].values())
    n = len(available)
    missing = available.count("Пусто")
    na = available.count("Не применим")
    valid = n-missing-na-available.count("Технический символ")
    return [n,valid,missing,na,available.count("Технический символ")]

THEMES = [
    ("Тишина и спокойствие",r"тишин\w*|спокой\w*|без суеты|немноголюд\w*"),
    ("Зелень и природа",r"зелен\w*|природ\w*|лесн\w*"),
    ("Красота",r"красив\w*|живопис\w*|красот\w*"),
    ("Архитектура и наследие",r"архитектур\w*|историческ\w*|деревянн\w*|памятник\w*"),
    ("Атмосфера и уют",r"уют\w*|атмосфер\w*|душевн\w*"),
    ("Дом и привязанность",r"\bдом\b|родн\w*|родин\w*|любим\w*|моя любовь|место сил\w*"),
    ("Память и воспоминания",r"воспомин\w*|детств\w*|место взрослен\w*"),
    ("Многолюдность",r"многолюд\w*|людно|много людей|куча людей|полно народу|толп\w*|переполн\w*"),
    ("Шум",r"\bшум\w*|громк\w* звук\w*"),
    ("Пробки / трафик",r"проб[ко]\w*|трафик\w*|активн\w* движени\w*"),
    ("Недоступность / удалённость",r"трудно добирать\w*|неудобно добирать\w*|далеко|отдален\w*|удален\w*|ехать час"),
    ("Неудобная пешеходная среда",r"огради\w*|перекры\w*|в обход|неудобн\w* переход\w*|потеряешься|теряешься|надземн\w* переход\w*"),
    ("Грязь, запах",r"гряз\w*|неприятн\w* запах\w*|плохо пахн\w*|помойк\w*"),
    ("Ощущение опасности",r"опас\w*|страш\w*|плох\w* освещ\w*|темно"),
    ("Нет дел / потребности",r"нечего там делать|делать там нечего|туда не надо|нет нужды|не нужны|за ненадобностью|не по\s*пути|не попути|нет желания"),
    ("Незнакомая территория",r"неизвестн\w*|незнаком\w*|не знаю этот район|не очень изучен\w*|наименее изученн\w*"),
    ("Благоустройство / застройка",r"благоустр\w*|застрой\w*|обветшал\w*|заброш\w*|устарев\w*|плох\w* ремонт\w*"),
    ("Пешеходная прогулка",r"\b(?:прогулк\w*|гуля\w*|пешком|прогуля\w*)\b"),
    ("Кофе и еда",r"кофейн\w*|пью кофе|попить кофе|поесть|завтрака\w*|обеда\w*"),
    ("Работа",r"\bработаю\b|на работ\w*|для работ\w*"),
    ("Спорт",r"трениров\w*|бега[юе]\w*|спортзал\w*"),
    ("Встречи",r"встречаю\w*|встречи с|встретить\w* с"),
]
POS_THEMES = {t for t,_ in THEMES[:7]}
NEG_THEMES = {t for t,_ in THEMES[7:17]}
ACT_THEMES = {t for t,_ in THEMES[17:]}
TOURISM = re.compile(r"турист\w*|наплыв гостей|навязчив\w* экскурси\w*", re.I)
SKIP_LOC = {"AG57","AG58","AG60","AG66","AG73","AW29","BB73","AZ73","AH73"}
CELL_DROPS = {
    "AG33":{"uritsky"}, "AG55":{"riverport"}, "AW63":{"center"},
    "AY3":{"baumana"}, "H23":{"kremlin"}, "AD29":{"park_types"},
}
CELL_ADDITIONS = {
    "AH12":[("Соль","Бар «Соль»","object"),("ичиго","Ichigo","ambiguous")],
    "AH39":[("Солома кафе","Ресторан «Солома»","object")],
    "AH63":[("нефть на университетской","Кофейня «Нефть» на Университетской","object"),
            ("соль","Бар «Соль»","object"),("варка","Варка — филиал не уточнён","ambiguous")],
    "AH69":[("Смене","Центр современной культуры «Смена»","object")],
    "AH72":[("Смена","Центр современной культуры «Смена»","object"),
            ("Серф на Подлужной","Surf Coffee на Подлужной","object"),("Нескучный сад","«Нескучный сад»","object"),
            ("Итле Бистро на Чуйкова","Итле Бистро на Чуйкова","object")],
    "AH74":[("Соль","Бар «Соль»","object"),("Пески","Кофейня «Пески»","ambiguous")],
    "AY63":[("смена","Центр современной культуры «Смена»","object")],
    "AY70":[("Смена","Центр современной культуры «Смена»","object")],
    "AZ72":[("Смена","Центр современной культуры «Смена»","object")],
    "AF63":[("смены","Центр современной культуры «Смена»","object")],
    "AW12":[("Психушка на Волкова","Психиатрическое учреждение на Волкова — объект не проверен","ambiguous")],
    "AW25":[("НС район","Ново-Савиновский район","broad")],
    "AG21":[("Проспект","Проспект — не уточнён","ambiguous")],
    "AX29":[("музей изобразительных искусств","ГМИИ РТ — площадка не уточнена","ambiguous")],
    "AX6":[("Декабристов","Улица Декабристов","linear")],
    "BB63":[("бау","Улица Баумана","linear")],
}
LINKED_REASONS = {
    "AG23":[("admiral","немного устаревший район с малым количеством инфраструктуры и мест"),
            ("street_Амирхана","слишком активное движение и большое количество пробок как правило")],
    "AG33":[("street_Хлебозаводская","ограничили доступ через ЖД переезд")],
    "AG54":[("gorki_area","Из-за пробок"),("azino","Из-за пробок")],
    "AG65":[("baumana","из-за большого количества людей")],
    "AW33":[("street_Хлебозаводская","пешком в обход особенно тяжело")],
    "AW72":[("yuzhny","ветренно и пусть"),("baumana","многолюдностью и громкими звуками"),
            ("chistopol","неприятными запахами")],
}
LINKED_ACTS = {"H29":{"center":"работаю"}, "AH46":{"center":"Прогулки"}}

def clauses(text):
    # Запятая может соединять перечисление и его общее пояснение.
    return [(m.start(),m.group()) for m in re.finditer(r"[^;\n]+",text)]

def position(start,text,needle):
    return start+text.find(needle)

def measure(col,clause):
    if col=="BB" and "туристическая улица" in fold(clause) and not re.search("баумана, но",fold(clause)):
        return "Улица воспринимается как туристская"
    if col!="AG":
        return OPEN[col]
    v=fold(clause)
    if re.search(r"стараюсь (?:не|избегать)|избегаю|предпочитаю не ходить",v):
        return "Явное избегание"
    if re.search(r"неизвестн|не знаю этот район|наименее изученн",v):
        return "Незнакомая территория"
    if re.search(r"делать (?:там )?нечего|делать там нечего|нет желани|не нужн|не по\s*пути|туда не надо|ненадобност",v):
        return "Нет потребности"
    if re.search(r"редко|несколько раз|не езжу",v):
        return "Редкое посещение / не посещает"
    if re.search(r"не люблю",v):
        return "Неприятная оценка"
    return "Названо в вопросе об избегании"

def applies(col,row):
    if col in OTHER:
        return row.get(OTHER[col])=="Другое"
    if col in GATES:
        return row.get(GATES[col]) in ({"Да"} if col=="BW" else POSITIVE)
    if col in {"F","G"}:
        return GROUPS[row["E"]] in {"Нынешние","Бывшие"}
    return True

def contextual_places(gaz, text, anchor):
    matches=[m for m in gaz.find(text) if m[2] not in CELL_DROPS.get(anchor,set())]
    for raw,name,kind in CELL_ADDITIONS.get(anchor,[]):
        start=text.index(raw)
        end=start+len(raw)
        matches=[m for m in matches if m[1]<=start or m[0]>=end]
        matches.append((start,end,"ячейка "+anchor,name,kind,""))
    return sorted(matches)

def context(col,text,group,anchor):
    if col=="BB" and anchor=="BB73":
        return "Образ на момент опроса"
    if col in TIME:
        return TIME[col]
    if re.search(r"\b(?:ранее|раньше|в детстве|когда учил[асься]+)\b",fold(text)):
        return "Прошлый опыт явно назван"
    return "Текущее по формулировке" if group=="Нынешние" and col in {"H","AE","AF","AH"} else "Время не уточнено"

def questions(headers, records):
    names={}
    options_by={}
    cols_by={col:[col] for col in headers}
    col_to_multi = {c:p for p,cols in MULTI.items() for c in cols}
    for parent,cols in MULTI.items():
        options_by[parent] = [headers[c].split(" / ",1)[1].strip() for c in cols]
        cols_by[parent]=cols
    for col,header in headers.items():
        multi=col_to_multi.get(col)
        q=multi or col
        if multi and col!=multi:
            continue
        if multi:
            full=header.split(" / ",1)[0].strip()
            typ="Множественный выбор"
        else:
            full=header
            typ="Метаданные" if col in "A B C D".split() else "Уточнение" if col in {*GATES,*OTHER} else "Открытый" if col in OPEN_COLS else "Одиночный выбор"
        rule=("Если "+GATES[col]+" = «Да»"+(" или «Скорее да»" if col!="BW" else "")) if col in GATES else (
             "Если "+OTHER[col]+" = «Другое»" if col in OTHER else
             "Нынешние и бывшие жители (по смыслу)" if col in {"F","G"} else "Все группы, видимость формы не сохранена")
        opts=options_by.get(q,sorted({str(r[col]).strip() for _,r in records if r[col] is not None}) if typ=="Одиночный выбор" else [])
        fields=" | ".join(c+" = "+headers[c].split(" / ",1)[-1].strip() for c in cols_by[q]) if multi else col
        children=" / ".join(c for c,p in {**GATES,**OTHER}.items() if p in cols_by[q])
        names[q]=["Q_"+q,full,fields,typ,rule," | ".join(opts),children,
                  Q_PURPOSE.get(q,OPEN.get(q,CLOSED.get(q,"Характеристика анкеты")))]
    return names,col_to_multi

def load_survey(gaz):
    sheet=load_workbook(file("S01"),read_only=True,data_only=True).active
    allrows=list(sheet.values)
    headers={get_column_letter(j):h for j,h in enumerate(allrows[0],1)}
    records=[(i,dict(zip(headers,r))) for i,r in enumerate(allrows[1:],2)]
    names,col_to_multi=questions(headers,records)
    participants, evidence, answer_rows, reviews, routes = [],[],[],[],[]
    status_by=defaultdict(dict)
    themed=defaultdict(set)
    response_values=defaultdict(set)
    seen_ids=set()
    evidence_ids=set()
    duplicates=defaultdict(list)
    route_rows = {
        2,3,4,5,12,13,18,20,21,22,23,25,27,28,29,31,38,39,41,42,44,45,47,48,
        50,51,55,59,60,61,62,63,64,65,66,68,69,70,71,72,73,
    }
    loc_sets=defaultdict(list)

    def add(rid,group,col,anchor,frag,cat,place=None,raw="",scope="",when="",relation="",conf="",notes="",act="",reason="",themes=()):
        ev_id="E_"+digest("\x1f".join((rid,anchor,frag,cat,raw,act,reason,scope)))
        if ev_id in evidence_ids:
            return ev_id
        evidence_ids.add(ev_id)
        pid,name,kind=place or ("","","")
        if pid:
            loc_sets[group,col,cat,pid,name,kind].append((rid,ev_id))
        evidence.append([ev_id,rid,group,"Q_"+col,anchor,cat,frag,raw,pid,name,scope,
                         act,reason,when,relation,conf,notes])
        for theme in themes:
            themed[group,col,cat,theme].add((rid,ev_id))
        return ev_id

    for rn,row in records:
        sid = str(row["A"])
        assert sid not in seen_ids, f"Повтор ID {sid}"
        seen_ids.add(sid)
        rid = f"R{rn-1:03}"
        group = GROUPS[row["E"]]
        participants.append([rid,sid,rn,group,row["E"],str(row["B"]),str(row["C"]),str(row["D"]),row["F"],row["BR"],row["BS"],row["BT"]])
        duplicates[tuple(str(row[c]).strip() for c in headers if c not in {"A","B","C","D","G","BV","BW"})].append(rid)
        for q, definition in names.items():
            if q in {"A","B","C","D"}:
                continue
            cols = MULTI.get(q,[q])
            actual=[(c,private(str(row[c]),str(row.get("G") or ""))) for c in cols if row[c] is not None and q not in {"G","BW"}]
            if q in {"G","BW"} and row[q] is not None:
                actual=[(q,"[значение исключено]")]
            if q in OPEN:
                actual=[(c,re.sub(r"(?i)(чернышевского) 9\b",r"\1 [номер изъят]",v)) for c,v in actual]
            if q=="AW":
                actual=[(c,re.sub(r"(?i)(зур урам) 1к\b",r"\1 [номер изъят]",v)) for c,v in actual]
            if q=="AE" and rn==28:
                actual=[(c,re.sub(r"(?i)(декабристов) 2\b",r"\1 [номер изъят]",v)) for c,v in actual]
            main_status=status(actual[0][1]) if actual and q not in MULTI else "Содержательно" if actual else "Пусто"
            applicable=applies(q,row)
            if not applicable:
                if actual:
                    reviews.append(["Ветвление",f"{q}{rn}",rid,"Уточнение заполнено вне условной ветви",actual[0][1],"Сохранено в ответах. Исключено из показателя уточнения"])
                main_status="Не применим"
            status_by[group,q][rid]=main_status
            status_by["Все",q][rid]=main_status
            answer_rows.append([rid,group,"Q_"+q,", ".join(f"{c}{rn}" for c,_ in actual) or f"{q}{rn}",
                                main_status," | ".join(t for _,t in actual), " | ".join(c for c,_ in actual)])
            if q in CLOSED and actual and applicable:
                if q=="BC" and row["BL"] and len(actual)>1:
                    reviews.append(["Сочетание вариантов",f"BC{rn}:BM{rn}",rid,"Одновременно отмечены возможные помехи и «Жителям это не мешает»",
                                    " | ".join(t for _,t in actual),"Обе позиции сохранены. Уточнить, подразумеваются ли разные ситуации"])
                for c,val in actual:
                    v=val.strip()
                    response_values[group,q,v].add(rid)
                    if q not in {"AB","BA","BO","BQ"} and v!="Другое":
                        add(rid,group,q,c+str(rn),val,CLOSED[q],scope="Группа мест / ответ AH" if q=="AI" else "Город / общая ситуация",
                            when="Гипотеза" if q=="BC" else "На момент опроса",
                            relation="Условие вопроса" if q=="BC" else "",
                            conf="Прямой выбор",act=v if q in {"I","T"} else "",
                            reason=v if q in {"AI","BC"} else "",themes=(v,))
            if q not in OPEN or not actual or not applicable:
                continue
            col,txt=actual[0]
            anchor=col+str(rn)
            if main_status!="Содержательно":
                if main_status=="Отсылка":
                    reviews.append(["Отсылка",anchor,rid,"Указано «выше» без однозначного адреса",txt,
                                    "Сверить с AG той же строки. Перенос оценки и повторный счёт не выполнены"])
                continue
            matches=contextual_places(gaz,txt,anchor) if q not in {"S","AA","AV","BN"} else []
            active_matches=[] if anchor in SKIP_LOC else matches
            group_reason=[]
            if q in {"AG","AW","AC","AV","BP","H","AE","AF","AH"}:
                allowed = NEG_THEMES if q in {"AG","AW"} else POS_THEMES|NEG_THEMES if q=="AC" else (
                    POS_THEMES if q in {"AV","BP"} else ACT_THEMES)
                for theme,pattern in THEMES:
                    m=re.search(r"(?<!\w)(?:"+pattern+r")(?!\w)",fold(txt))
                    if theme in allowed and m:
                        group_reason.append((theme,txt[m.start():m.end()]))
            if not active_matches or group_reason or q in {"AC","AF","BP"}:
                # Ответ уровня группы не разносит причины по перечисленным местам.
                cat=measure(q,txt)
                if anchor=="BB73":
                    cat="Улица воспринимается как туристская"
                add(rid,group,q,anchor,txt,cat,
                    scope="Группа мест / ответ целиком" if active_matches or q in {"AG","AW","AF","BP","AV"} else "Город / ответ целиком",
                    when=context(q,txt,group,anchor),
                    relation="Из вопроса" if q in {"AZ","BB","BP","BN"} else "Выражена в тексте" if TOURISM.search(txt) else "",
                    conf="Контекст ответа",
                    reason=" | ".join(part for theme,part in group_reason if theme not in ACT_THEMES) or (txt if q=="AV" else ""),
                    act=" | ".join(part for theme,part in group_reason if theme in ACT_THEMES),
                    notes="Причины и занятия сохранены на уровне ответа" if group_reason else "",
                    themes=[theme for theme,_ in group_reason] or ([txt] if q=="AV" else []))
            for start,end,key,name,kind,lookup in active_matches:
                clause=next((s for pos,s in clauses(txt) if pos<=start<pos+len(s)),txt)
                if q=="H" and re.search(r"(?i)ранее",txt) and start < fold(txt).index("ранее"):
                    clause=txt[:fold(txt).index("ранее")]
                elif q=="H" and "ранее" in fold(txt):
                    clause=txt[fold(txt).index("ранее"):]
                place=gaz.use((start,end,key,name,kind,lookup),txt)
                cat=measure(q,clause)
                if q in {"H","AE","AH"} and "Прошлый" in context(q,clause,group,anchor):
                    cat="Использование в прошлом"
                if q=="AG" and anchor in {"AG23","AG44"}:
                    cat="Явное избегание"
                elif q=="AG" and anchor in {"AG11","AG31","AG45","AG59","AG63","AG68","AG72","AG74"}:
                    cat="Неприятная оценка"
                elif q=="AG" and anchor in {"AG2","AG4","AG12","AG35","AG51","AG75"}:
                    cat="Нет потребности"
                act = ""
                reason = ""
                reason_categories=[]
                if len(active_matches)==1 and q in {"AG","AW","BP","H","AE","AH"} and anchor not in {"AW63","AG68"}:
                    act = " | ".join(p for t,p in group_reason if t in ACT_THEMES)
                    reason = " | ".join(p for t,p in group_reason if t not in ACT_THEMES)
                    reason_categories=[t for t,p in group_reason if t in NEG_THEMES]
                if anchor in LINKED_REASONS:
                    reason=dict(LINKED_REASONS[anchor]).get(key,"")
                    assert not reason or reason in txt, (anchor, reason)
                    reason_categories=[reason] if reason else []
                    if reason and reason not in clause:
                        clause=txt
                act=LINKED_ACTS.get(anchor,{}).get(key,act)
                if act and act not in clause:
                    clause=txt
                raw=txt[start:end]
                flag="Проверить точное место" if kind=="ambiguous" else ""
                ev_id=add(rid,group,q,anchor,clause,cat,place,raw,"Тип мест" if kind=="type" else "Одно место / территория",
                    context(q,clause,group,anchor),"Из вопроса" if q in {"AZ","BB","BP"} else
                    "Выражена в тексте" if len(active_matches)==1 and TOURISM.search(clause) else "",
                    "Неопределённый объект" if kind=="ambiguous" else "Совпадение с правилом",flag,act,reason)
                if reason_categories and q in {"AG","AW"} and kind!="type":
                    add(rid,group,q,anchor,clause,"Конкретное неудобство",place,raw,"Одно место / территория",
                        context(q,clause,group,anchor),"Выражена в тексте" if TOURISM.search(clause) else "",
                        "Связь в одном ответе", "Один извлечённый объект. Контекст доступен для проверки", "",reason)
                if q=="AH" and len(active_matches)==1 and kind in {"object","linear","broad"} and any(row[c] for c in MULTI["AI"] if c!="AU"):
                    if canonical_key(clause) in {canonical_key(raw), "в "+canonical_key(raw), "на "+canonical_key(raw)}:
                        add(rid,group,q,anchor,clause,"Положительная оценка",place,raw,"Одно место / территория",
                            "На момент опроса","", "Связь с AI–AT по структуре анкеты",
                            "В AH названо только одно однозначное место. Причины в отдельных свидетельствах AI–AT")
                if kind=="ambiguous":
                    reviews.append(["Название",anchor,rid,name,raw,ev_id])
            if q=="AF" and rn in route_rows:
                routes.append(["RT_"+digest(rid+"|"+anchor),rid,"Опрос S01",anchor,txt,
                               "Указано перемещение. Точки и способ оставлены в цитате",
                               context(q,txt,group,anchor),"Маршрут по тексту, геометрия отсутствует",""])
            if anchor in SKIP_LOC:
                reviews.append(["Смысл",anchor,rid,"Контекст требует отдельного чтения",txt,
                                "Не засчитываются все встречающиеся названия по умолчанию"])
            if not active_matches and q not in {"AC","AV","S","AA","BN"} and anchor not in SKIP_LOC:
                reviews.append(["Без установленного объекта",anchor,rid,"Ответ сохранён, сопоставление с местом требует чтения",txt,
                                "Может содержать неназванный объект, тип места или название вне словаря"])
            if active_matches and q in {"H","AD","AE","AG","AH","AW","AX","AY","AZ","BB","BP"}:
                for match in re.finditer(r"[^,;\n]+",txt):
                    part=match.group().strip()
                    if len(part)>2 and not any(a<match.end() and b>match.start() for a,b,*_ in active_matches):
                        if re.match(r"(?i)^(?:и\s+)?[A-ZА-ЯЁ]|^(?:парк|музей|ул\.|сквер|бар|кафе|театр|тц)\b",part):
                            reviews.append(["Фрагмент вне словаря",anchor,rid,"Проверить остаток перечисления",part,
                                            "Часть ответа сохранена полностью на листе 14"])
    for matching in duplicates.values():
        if len(matching)>1:
            reviews.append(["Повтор анкеты","S01",", ".join(matching),"Совпали аналитические ответы","","Сохранены для сверки"])
    return participants,names,evidence,answer_rows,reviews,routes,status_by,themed,response_values,loc_sets
