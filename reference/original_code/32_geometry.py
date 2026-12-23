"""Ссылки на сохранённые геометрии без изменений GPKG и сетки."""
import re
import sqlite3
import struct
from collections import defaultdict

LAYERS = {
    "t2_wide_lines":("name","geometry_source","spatial_status","verification"),
    "places_lines":("canonical_name","geometry_source","status","verification"),
    "qa_verified_areas":("name","source_url","status","basis"),
    "places_areas":("canonical_name","geometry_source","status","verification"),
    "t2_wide_areas":("name","geometry_source","spatial_status","verification"),
    "t2_compact_areas":("name","geometry_source","spatial_status","verification"),
    "qa_verified_points":("name","source_url","status","basis"),
    "places_points":("canonical_name","geometry_source","status","verification"),
    "t2_points":("name","geometry_source","spatial_status","verification"),
}
GEOM_TYPES = {4:"Точка",5:"Линия",6:"Территория",1:"Точка",2:"Линия",3:"Территория"}
TYPE_BY_LAYER={table:("Линия" if table.endswith("lines") else "Точка" if table.endswith("points") else "Территория") for table in LAYERS}
# Идентификаторы объекта Л1 и геометрии могут отличаться. Эти случаи требуют
# явной сверки имени и типа. Идентификатор места Л1 при этом сохраняется.
SPECIAL_ALIASES = {
    "L1_dd47752dfe56":"kaban_bank",
}
AREA_IDS={"allreligions","arsk_cemetery","gorky","gorkomet","blacklake","victorypark","blue_lakes",
          "german_switzerland","st_slaboda","admiral","kaban","fuchs","lenin_garden","lyadsky",
          "riverport","kremlin","svobody","uram","uritsky","chempark","krylya"}
POINT_REPRESENTATION={"allreligions"} # Указан именованный комплекс как объект посещения.
VAGUE = re.compile(r"не уточн|не установлен|не задан|без точн|тип мест|группа без|субъективн|^окрестност|^район проживания",re.I)
UNCERTAIN_GEO = re.compile(r"приближен|приблизител|ориентаци|требует уточнен|недостаточ|не локализован|схематич|не подтвержд|архивная геометрия",re.I)
NEEDS_CANDIDATE=re.compile(r"филиал|бер[её]зовая роща|парк урай|максимилианс",re.I)
OUTSIDE=re.compile(r"вне Казани|за пределами Казани|^Раифа|^Раифский монастырь|^Свияжск|^Верхний Услон|^Болгар(?:\b|$)",re.I)

def read_geometry(blob, srid):
    if not blob or len(blob)<15 or blob[:2]!=b"GP" or blob[3]&16:
        return ""
    order="<" if blob[3]&1 else ">"
    if struct.unpack_from(order+"i",blob,4)[0]!=srid:
        return ""
    start=8+{0:0,1:32,2:48,3:48,4:64}[(blob[3]>>1)&7]
    endian="<" if blob[start] else ">"
    wkb_type=struct.unpack_from(endian+"I",blob,start+1)[0]%1000
    return GEOM_TYPES.get(wkb_type,"")

def classify(name,kind,pid):
    if kind=="l":
        return "Линия"
    if pid in AREA_IDS and pid not in POINT_REPRESENTATION or kind in {"a","x"} or re.search(r"\b(?:парк|сад|район|лес|кладбище|сквер|роща|площадь|пляж)\b",name,re.I) and kind=="o" and not re.search(r"^(?:метро|станция)",name,re.I):
        return "Территория"
    return "Точка" if kind=="o" else "Неопределённый"

def load_geometry(path, fold):
    by_id=defaultdict(list)
    by_name=defaultdict(list)
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
        srids=dict(db.execute("select table_name,srs_id from gpkg_geometry_columns"))
        for table,(name_col,source_col,state_col,verify_col) in LAYERS.items():
            sql=f"select fid,place_id,{name_col},{source_col},precision,{state_col},{verify_col},geom from {table}"
            for fid,pid,name,source,precision,state,verification,blob in db.execute(sql):
                dtype=read_geometry(blob,srids[table])
                if not dtype or dtype!=TYPE_BY_LAYER[table]:
                    continue
                row=(table,fid,pid,name,source or "",precision or "",state or "",verification or "",dtype,srids[table])
                by_id[pid].append(row)
                by_name[fold(name)].append(row)
    return by_id,by_name

def make_catalog(place_meta, counts, geometry, fold):
    by_id,by_name=geometry
    catalog={}
    for pid in sorted({r[3] for r in counts}):
        name,kind,_=place_meta[pid]
        shape=classify(name,kind,pid)
        source_id=SPECIAL_ALIASES.get(pid,pid)
        direct=by_id.get(source_id,[])
        exact=by_name.get(fold(name),[])
        candidates=direct or (exact if len({c[2] for c in exact})==1 else [])
        distinct="; ".join(dict.fromkeys(f"{c[0]}:{c[1]} ({c[8]})" for c in candidates))
        state,confidence,reason="Б","Объект назван","В выбранном GPKG нет подтверждённой геометрии нужного типа"
        confirmed=None
        if kind=="u" and NEEDS_CANDIDATE.search(name):
            confidence="Название есть. Нужно подтвердить референт"
            reason="Уточнить одноимённый объект, филиал или предложенный вариант. Геометрия не назначена"
        elif kind in {"u","t","x"} or pid in {"L1_427970b4afde","L1_5b7f000b8ee5"} or OUTSIDE.search(name):
            state,confidence="В","Точная локализация отсутствует или вне сетки"
            reason="Сохранять в сводке и тексте. Координаты и hex_id отсутствуют"
            if kind=="x" or OUTSIDE.search(name):
                reason="Именованное загородное место. В сетку Казани не включать"
        elif VAGUE.search(name) and not pid.startswith("QA_") and pid not in SPECIAL_ALIASES:
            state,confidence,reason="В","Субъективная / неопределённая зона","Не назначать точку, линию или гексагон по общему описанию"
        elif pid=="kaban":
            reason="Слой объединяет контуры озёр Кабан. Для названного Нижнего Кабана нужен отдельный проверенный контур"
        elif pid in SPECIAL_ALIASES:
            reason="Найдена справочная береговая линия. Нужны подтверждённые озеро, берег и участки набережной"
        else:
            good=[c for c in candidates if c[8]==shape and c[4] and c[5] and not UNCERTAIN_GEO.search(" ".join(c[4:8]))]
            if good:
                confirmed=good[0]
                state="А"
                confidence="ID / точное имя и тип геометрии совпадают"
                reason={"Точка":"Использовать опорную точку объекта. Посещения внутри его границ из неё не следуют",
                        "Линия":"Использовать существующую ось. Частота относится к названию всей линии, если участок в ответе не указан",
                        "Территория":"Использовать существующий контур. Показатель относится к именованной территории"}[shape]
            elif candidates:
                reason="Сохранённая геометрия неподходящего типа, без достаточного происхождения или с пометкой о предварительности"
        if confirmed:
            table,fid,geo_id,geo_name,origin,precision,_,_,_,srid=confirmed
            chosen=[f"S17:{table}:{fid}",table,fid,geo_id,geo_name,srid,origin,precision]
        else:
            chosen=["","","","","",None,"",""]
        catalog[pid]=[pid,name,shape,state,"да" if confirmed else "нет",*chosen,confidence,reason,distinct]
    return catalog
