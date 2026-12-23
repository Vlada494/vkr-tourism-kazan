"""Corpus M v2. Offline, serial, with literal offsets and audited candidate decisions."""
from collections import Counter,defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from bisect import bisect_right
import argparse
import csv
import json
import re
import sqlite3
import sys

HERE=Path(__file__).resolve().parent

MERGE={
    "osm_242892fde38591":"catholic_cross","osm_91da513f4ed298":"palace_church",
    "osm_b71d2d952f578c":"wheel","osm_9cdedc9f7c3f65":"white_flowers",
    "osm_3a628154b276f9":"istanbul_park","osm_93295099421856":"museum_emotion",
    "osm_976f88e8542971":"museum_nasyri","osm_507085c4a9e8b1":"mosque_zakaban",
    "osm_eb03e711d05fd9":"mosque_iske","osm_7d7b6e0db9dde5":"mosque_zakaban",
    "mosque_sennaya":"nurulla","mosque_zangar":"blue_mosque",
}
NOT_CONCRETE={
    "kvartal","zar","center","embankment","station_unspecified","osm_9ad46752679595",
    "osm_16cb931130f257","osm_8c9c1c7722ec31","osm_ec1f6ca48395fb",
    "osm_4ba780fb74b048","osm_0520aff17b4ac1","osm_751d9cd1632215","osm_fef022c8701150",
    "osm_788131ea629977","osm_897d80553889c7","osm_abe14d2750fe45",
    "osm_e3f97cecbd4154","osm_70be24e21de910","library_ushkova",
}
GEO_LINK={
    "station_metro_kreml":"metro_kreml","akbars":"arena","kazan_circus":"circus","kazan_mall":"kazanmall",
    "kazanmillennium":"park_millennium","staro_arakchino":"arakchino","vasiliev_museum":"vasiliev",
    "kreml_kazan":"jalil_monument","guse":"guse","uzbek":"alan_ash","shurale":"shurale",
    "KZN_OFF_44c8ba7f60c1":"tatderevnya","KZN_OFF_526b981c5748":"kamal_old",
    "KZN_OFF_0d7ca055fd9c":"elmai","KZN_OFF_0db9d438e756":"cont_park",
    "KZN_OFF_042c7ea847ed":"city_panorama","KZN_OFF_14805c4c3640":"museum_nasyri",
    "KZN_OFF_5cae18fc87b7":"sultanov","KZN_OFF_83f1ba67179e":"blue_mosque",
    "KZN_OFF_94021c998e3f":"palace_water","KZN_OFF_c098847b8302":"martial",
    "KZN_OFF_6ee3e9c6e4bb":"burnaev","KZN_OFF_caa616caf72d":"ushkova",
    "KZN_OFF_f994f65fa682":"galeev","KZN_OFF_db0a8bd10635":"nikolsky",
    "KZN_OFF_b4c450f025cc":"lovers_arch","KZN_OFF_28e062c95caf":"basket",
    "KZN_REV_2a5cb0baf0ba":"mishkin","KZN_REV_4ef2e4e2f959":"food_buyan",
    "KZN_COM_4923a4903e0c":"yunus_square","green_house":"hostel_green",
    "tatar_estate":"tat_estate","tea_house":"kreml_cafe","zoo_generic":"zoo",
}
EXTRA_NAMES={
    "protok_lake":["Проточное озеро"],
    "street_ostrovsky":["улица Островского"],"street_absalyamov":["улица Абдурахмана Абсалямова"],
    "street_baturin":["улица Юрия Батурина"],"street_chetaev":["улица Николая Четаева"],
    "street_amirkhan":["улица Фатыха Амирхана"],"street_paris":["улица Парижской Комунны"],
}
RUS_TYPES={
    "street":"Улицы, площади и бульвары","square":"Улицы, площади и бульвары","linear":"Улицы, площади и бульвары",
    "embankment":"Набережные","bridge":"Транспорт и инженерные объекты","transport":"Транспорт и инженерные объекты",
    "water":"Водоёмы и водотоки","park":"Парки и сады","garden":"Парки и сады","beach":"Парки и сады",
    "district":"Городские территории","broad":"Городские территории","complex":"Комплексы и ансамбли",
    "church":"Религиозные места","mosque":"Религиозные места","monastery":"Религиозные места","place_of_worship":"Религиозные места",
    "museum":"Музеи и выставки","gallery":"Музеи и выставки","theatre":"Театры и культурные площадки",
    "hotel":"Размещение","hostel":"Размещение","food":"Питание","restaurant":"Питание","cafe":"Питание","fast_food":"Питание",
    "monument":"Памятники и арт-объекты","memorial":"Памятники и арт-объекты","artwork":"Памятники и арт-объекты",
    "stadium":"Спорт и развлечения","waterpark":"Спорт и развлечения","water_park":"Спорт и развлечения",
    "zoo":"Спорт и развлечения","attraction":"Спорт и развлечения","mall":"Торговля","landmark":"Архитектурные объекты",
    "tower":"Архитектурные объекты","manor":"Архитектурные объекты",
}
OFF_TYPES={"территория / комплекс":"Комплексы и ансамбли","религиозный объект":"Религиозные места",
           "архитектурный объект":"Архитектурные объекты","протяжённое место":"Улицы, площади и бульвары",
           "гостиница":"Размещение","музей":"Музеи и выставки","памятник":"Памятники и арт-объекты"}
OUTSIDE_SURFACE=re.compile(r"(?i)василия блаженного|христа спасителя|мариинск\w+\s+театр|московск\w+\s+(?:кремл|никольск)|"
                           r"пизанск\w+\s+башн|зимн\w+\s+дворц|больш\w+\s+покровск|пети.пале|собор\s+московского|"
                           r"иссык|байкал|амазонк|вайнера|соловецк|истикляль|гроба господня|сердце чечни|аль.масджид|"
                           r"улиц\w+\s+(?:петербурга|санкт-петербурга|саратова)|кам[аеуы]\b")
PROBLEM_SURFACE=re.compile(r"(?i)казанск\w+\s+паркинг|метро\s+.{0,4}отваливалась|памятник\s+подразумевает|"
                           r"памятни\w+\s+(?:всемирного|юнеско)|парковк\w*|стоянк\w*")
GENERIC=re.compile(r"(?i)\b(?:внутри|внутрь|снаружи|сам[аои]|данн\w*|эт[ауои]\w*|вся|все|возле|"
                   r"часть|перед|после|главн\w+|знаменит\w+|центральн\w+|сам\w+|друг\w+|интересн\w+|красив\w+|"
                   r"строи\w*|находится|находилась|посещен\w+|располож\w+|напротив|помимо|много|множество)\b")
NOREAL=re.compile(r"(?i)\bне\s+(?:(?:так\s+и|ещ[её]|даже)\s+)?(?:посетил\w*|побывал\w*|ходил\w*|был[аи]?|"
                  r"были|попал\w*|заш(?:[её]л|л[аи])|заходил\w*|сходил\w*|удалось|успел\w*|смог\w*|поехал\w*)\b")
TYPE_WORD=re.compile(r"^(?:гостиница|отель|хостел|кафе|бар|ресторан|сквер|парк|стадион|комплекс|музей|мечеть|театр|"
                     r"площадь|улица|бульвар|церковь|храм|собор|трц|трк|тц|памятник|скульптура)\s+")
SOURCE_PROOF="архив НИР-3: реестр и геометрии мест"
KEYS=("kremlin","baumana","kulsharif","chasha","farmers","kaban","st_slaboda","kremlin_bank","allreligions")


def read_csv(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def out_csv(path,rows,cols=None):
    rows=list(rows)
    cols=cols or list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=cols,lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def obj(s):
    return re.sub(r"\W+"," ",(s or "").casefold().replace("ё","е")).strip()

def namekeys(s):
    n=obj(s)
    if not n:
        return set()
    trimmed=TYPE_WORD.sub("",n)
    return {n,trimmed} if len(trimmed)>4 else {n}

def open_ro(p):
    c=sqlite3.connect(p.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    c.row_factory=sqlite3.Row
    return c

def sha(p):
    h=sha256()
    with p.open("rb") as f:
        while data:=f.read(1024*1024):
            h.update(data)
    return h.hexdigest()

def kmap(k):
    return MERGE.get(k,k)

def geography(gis,osm):
    with open_ro(gis) as c:
        g={r["place_id"]:dict(r) for r in c.execute("SELECT * FROM gazetteer")}
    pi=defaultdict(set)
    for k,p in g.items():
        if p["status"] in {"вне территории","неоднозначно"}:
            continue
        for n in [p["canonical_name"],*json.loads(p["original_aliases"] or "[]")]:
            norm=obj(n)
            if norm and len(norm)>5:
                pi[norm].add(k)
    o=defaultdict(list)
    for fname in ("osm_named_public_places.json","osm_city_named_streets.json","osm_local_linear_geometries.json"):
        for row in json.loads((osm/fname).read_text(encoding="utf-8"))["elements"]:
            tags=row.get("tags",{})
            for n in {tags.get("name:ru"),tags.get("name"),tags.get("old_name"),tags.get("alt_name"),tags.get("official_name")}:
                if n:
                    for norm in namekeys(n):
                        o[norm].append(row)
    return g,pi,o


def analyze(a):
    sys.path.insert(0,str(a.previous/"project"))
    from corpus import extract,sample
    from entities import Recognizer,Place,terms,WORD,stem
    from context import sentences,RECO,PLAN,VISIT,TRANSIT,FACT,FIRST,OBS_WEAK
    previous=a.previous/"csv"
    old=read_csv(previous/"objects.csv")
    old_counts={r["object_id"]:int(r["M"]) for r in old if r["scope"]=="kazan"}
    old_pairs={(r["review_id"],r["object_id"]) for r in read_csv(previous/"pairs.csv") if r["scope"]=="kazan"}
    rec=Recognizer()
    g,pi,osm=geography(a.gis,a.osm)
    with open_ro(a.gis) as c:
        named_streets={r[0] for r in c.execute("select distinct name from osm_context_streets") if r[0]}
    with open_ro(a.gis.with_name("osm_full_context.gpkg")) as c:
        named_water={r[0] for r in c.execute("select distinct name from water") if r[0]}
    loc_names={obj(n):n for n in sorted(named_streets|named_water)}
    for line in (HERE/"refinements.psv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        k,n,t,p=line.split("|",3)
        oldp=rec.places.get(k)
        p=p[1:] if p.startswith("!") else "|".join(filter(None,(p,oldp.pattern if oldp else "")))
        rec.places[k]=Place(k,n or oldp.name,t or oldp.kind,oldp.parent if oldp else "","ревизия M: словарь и корпус",p)
    rec.patterns=[(p.id,re.compile(r"(?<!\w)(?:"+p.pattern+r")(?!\w)",re.I)) for p in rec.places.values() if p.pattern]
    direct=defaultdict(list)
    xwalk={}
    known_norm=defaultdict(set)
    for k,p in rec.places.items():
        if k not in NOT_CONCRETE and p.scope=="kazan":
            known_norm[obj(p.name)].add(kmap(k))
    for k,p in g.items():
        norm=obj(p["canonical_name"])
        guess=GEO_LINK.get(k)
        if not guess and k in rec.places:
            guess=kmap(k)
        if not guess and len(known_norm[norm])==1:
            guess=next(iter(known_norm[norm]))
        if not guess and p["same_site_place_id"] in rec.places:
            guess=kmap(p["same_site_place_id"])
        if not guess and p["status"] in {"привязано","широкая география"} and p["geometry_type"]!="нет":
            if not re.search(r"(?i)не уточн|неопредел|без участка|неоднознач",p["canonical_name"]):
                guess=k
                kind="street" if p["geometry_type"]=="линия" else p["type"] or "object"
                rec.places[k]=Place(k,p["canonical_name"],kind,p["parent_place_id"] or "",SOURCE_PROOF)
        if guess in rec.places:
            xwalk[k]=guess
            direct[guess].append(k)
    # A single folded index covers inflected street and venue names. Street type is mandatory.
    for k,p in list(rec.places.items()):
        if p.kind!="street" or p.pattern:
            continue
        variants={p.name}
        if (m:=re.search(r"(?i)\b(?:улица|переулок|проспект|бульвар|набережная|тракт|шоссе|площадь|проезд)\b",p.name)):
            remainder=(p.name[:m.start()]+p.name[m.end():]).strip()
            variants|={m[0]+" "+remainder,remainder+" "+m[0]}
        for v in variants:
            ts=terms(v)
            if len(ts)>1:
                rec.index[ts[0]].append((ts,k))
    street_elements=json.loads((a.osm/"osm_city_named_streets.json").read_text(encoding="utf-8"))["elements"]
    for e in street_elements:
        n=e.get("tags",{}).get("name:ru") or e.get("tags",{}).get("name","")
        m=re.search(r"(?i)\b(?:улица|переулок|проспект|бульвар|набережная|площадь|проезд|тракт|шоссе)\b",n)
        if not m:
            continue
        rest=(n[:m.start()]+n[m.end():]).strip()
        if not rest:
            continue
        ns=known_norm[obj(n)]
        canon=next(iter(ns)) if len(ns)==1 else None
        if not canon:
            ns={x for fmt in (f"{m[0]} {rest}",f"{rest} {m[0]}") for x in known_norm[obj(fmt)]}
            canon=next(iter(ns)) if len(ns)==1 else None
        if not canon:
            canon="street_"+sha256(obj(n).encode()).hexdigest()[:14]
            rec.places.setdefault(canon,Place(canon,n,"street","","локальный снимок осей OSM"))
        for v in (f"{m[0]} {rest}",f"{rest} {m[0]}"):
            ts=terms(v)
            if len(ts)>1 and (ts,canon) not in rec.index[ts[0]]:
                rec.index[ts[0]].append((ts,canon))
    old_p={r["object_id"]:r for r in old}
    rows,meta=extract(a.html)
    by_id={r["id"]:r for r in rows}
    hits=defaultdict(dict)
    by_orig=defaultdict(list)
    geo_cache={}

    def geo_options(k):
        if k in geo_cache:
            return geo_cache[k]
        p=rec.places[k]
        ids=direct[k]
        raw_n=[p.name,*p.forms,*EXTRA_NAMES.get(k,[])]
        raw_n+= [g[x]["canonical_name"] for x in ids]
        match={}
        # Bare name cross-matches only inside a compatible type.
        osm_kind={"food":{"restaurant","fast_food","cafe","pub","bar","food_court"},
                  "restaurant":{"restaurant"},"cafe":{"cafe"},"hotel":{"hotel","hostel"},"hostel":{"hotel","hostel"},
                  "monument":{"artwork","monument","memorial"},"museum":{"museum"},"gallery":{"gallery"},
                  "park":{"park","garden"},"garden":{"garden","park"},"church":{"place_of_worship","church"},
                  "mosque":{"place_of_worship"},"theatre":{"theatre"},"water":{"water","lake","river","pond"},
                  "mall":{"mall","department_store","supermarket"},"embankment":{"footway","pedestrian"},
                  "street":{"footway","pedestrian","residential","primary","secondary","tertiary","service","living_street","unclassified","trunk","road"},
                  "stadium":{"stadium","sports_centre"}}
        typ=osm_kind.get(p.kind)
        for n in raw_n:
            for nm in namekeys(n):
                for e in osm.get(nm,()):
                    t=e.get("tags",{})
                    named={obj(t.get("name")),obj(t.get("name:ru")),obj(t.get("official_name")),obj(t.get("alt_name"))}
                    tags={t.get(key) for key in ("tourism","leisure","amenity","natural","water","waterway","historic","shop","highway")}
                    if (typ and tags&typ or obj(n) in named) and (p.kind!="street" or "highway" in t):
                        match[f'{e["type"]}/{e["id"]}']=e
        loc=sorted({loc_names[obj(n)] for n in raw_n if obj(n) in loc_names and
                    ((p.kind in {"street","linear","embankment","bridge"} and loc_names[obj(n)] in named_streets)
                     or (p.kind=="water" and loc_names[obj(n)] in named_water))})
        geo_cache[k]=(ids,match,loc)
        return geo_cache[k]

    def city(k,text,start,end):
        p=rec.places[k]
        s=text[start:end]
        left=text[max(0,start-42):start]
        right=text[end:end+47]
        broadleft=text[max(0,start-112):start]
        if k in NOT_CONCRETE or p.scope!="kazan":
            return False
        if (k!="syuyumbike" or "казанск" not in s.lower()) and OUTSIDE_SURFACE.search(s):
            return False
        if re.search(r"(?i)\b(?:московск\w*|суздальск\w*|новгородск\w*|петербургск\w*|саратовск\w*|свияжск\w*)\s*$",left) or re.match(r"(?i)\s+в\s+(?:москве|петербурге|нижнем\s+новгороде|саратове|суздале|свияжске)\b",right):
            return False
        if k=="kaban" and re.search(r"(?i)(?:верхн\w*|средн\w*|систем\w*\s+оз[её]р|групп\w*\s+оз[её]р|тр[её]х\s+оз[её]р)\s*$",left):
            return False
        if k=="kaban" and not re.search(r"(?i)оз[её]р|нижн",s) and not re.search(r"(?i)оз[её]р|набережн|берег|камал|бул[ао]к|вод[аыеу]|катамаран|слобод|фонтан|пруд",left+right):
            return False
        if k=="chasha" and obj(s) in {"чаша","чаше","чашу","чашей","чаши"}:
            if not re.search(r"(?i)загс|казан|семьи|бракосоч|смотров|центр",left+right) or re.match(r"(?i)\s+(?:фонтана|бассейна|весов|огня)",right):
                return False
        if k=="syuyumbike" and not re.search(r"(?i)башн|пизан",s):
            if re.search(r"(?i)(?:цариц\w*|ханш\w*|казанского\s+ханства|кафе\s+(?:в городе\s+)?это)[^.!?\n]{0,26}$",broadleft) and not re.search(r"(?i)башн\w*\s+[«\" ]*$",left):
                return False
        if k=="bogorod" and re.search(r"(?i)раи[фф]",left[-22:]+s):return False
        if k=="petersburg" and (re.search(r"(?i)санкт[\s-]*петербург",left[-20:]+s) or re.match(r"(?i)\s+(?:консерватори|метро|музе|вокзал)",right)):
            return False
        if k in {"mega","yuzhny"} and not (re.search(r"(?i)т[ркц]{1,3}|торгов|икея|ikea|[«\"„]",s) or re.search(r"(?i)(?:в|до)\s+[«\" ]*$",left) and s[:1].isupper()):
            return False
        if k=="cat" and not re.search(r"(?i)памятник|скульптур",s) and re.search(r"(?i)магнит|сувенир|статуэт|кошач",left+right):
            return False
        if k in {"kamal_old","kamal_new"}:
            expr=r"(?i)(?:стар\w+|прежн\w+)\s+(?:здани\w+\s+)?театр" if k=="kamal_old" else r"(?i)нов\w+\s+(?:здани\w+\s+)?(?:татарск\w+\s+государственн\w+\s+академическ\w+\s+)?театр"
            if not re.search(expr,left+s):return False
        if k=="library" and (re.search(r"(?i)ушков|кремл[её]вск\w+\s*,?\s*33",text[max(0,start-380):end+180]) or
                             re.search(r"(?i)красивый особняк на улице кремл",text[:300])):
            return False
        if k=="osm_695859718facf7" and not re.search(r"(?i)земледел|казан|федосеев|казанк",left+right):
            return False
        return True

    def bounds(text,a,b,segs,ss):
        i=max(0,bisect_right(ss,a)-1)
        lo,hi=segs[i]
        return max(lo,a-260),max(b,min(hi,b+260))

    def add(r,k,start,end,method,segs=None,ss=None,around=None):
        k=kmap(k)
        t=r["text"]
        if k=="temple_cross" and re.search(r"(?i)католическ|улиц\w+\s+островского|островского\s*,?\s*73",
                                           t[max(0,start-60):min(len(t),end+60)]):
            k="catholic_cross"
        if k not in rec.places or not (0<=start<end<=len(t)) or not city(k,t,start,end):
            return False
        # Never use a context-only inherited label as the name.
        if not around:
            if not segs:
                segs=sentences(t);ss=[x[0] for x in segs]
            around=bounds(t,start,end,segs,ss)
        x,y=around
        while x<start and t[x].isspace():x+=1
        while y>end and t[y-1].isspace():y-=1
        local=t[max(x,start-115):min(y,end+120)]
        before=t[max(x,start-95):start]
        if NOREAL.search(local) and not re.search(r"(?i)но\s+(?:потом|всё.таки)\s+(?:попал|заш|посет)",local):
            status="N"
        elif RECO.search(before) or re.search(r"(?i)\b(?:рекомендую|советую|стоит посетить)\b",t[end:min(y,end+50)]):
            status="R"
        elif PLAN.search(before):
            status="P"
        elif TRANSIT.search(before) or re.search(r"(?i)\b(?:издалека|мимо|вид\s+из)\b",local):
            status="O"
        elif VISIT.search(before) or (FIRST.search(local) and OBS_WEAK.search(local)):
            status="E"
        elif FACT.search(local):
            status="F"
        else:
            status="A"
        entry=dict(review_id=r["id"],site=r["site"],object_id=k,start=start,end=end,surface=t[start:end],
                   quote_start=x,quote_end=y,quote=t[x:y],context=status,method=method)
        validkey=(k,start,end)
        if validkey not in hits[r["id"]]:
            hits[r["id"]][validkey]=entry
        return True

    for i,r in enumerate(rows,1):
        t=r["text"]
        found,_=rec.identify(t)
        segs=sentences(t);ss=[x[0] for x in segs]
        for e in found:
            add(r,e["object_id"],e["start"],e["end"],e["method"],segs,ss)
        if i%100==0:
            print(f"Тексты {i}/570",flush=True)
    # Cross-check audited older mention labels against literal text and their stored alias list.
    with open_ro(a.gis) as c:
        for z in c.execute("SELECT * FROM mention_register"):
            r=by_id.get(z["publication_id"])
            k=xwalk.get(z["place_id"])
            gp=g.get(z["place_id"])
            alias=z["original_name"] or ""
            quote=z["quote"] or ""
            if not r or not k or not gp or not alias or len(alias.strip())<4 or not quote:
                continue
            # Quotes must be in this corpus version, and a spelled-out alias must occur in the quote.
            t=r["text"]; x=t.find(quote)
            l=quote.find(alias)
            if x<0 or l<0 or obj(alias) in {"мечеть","набережная","кремлевская","татарская","центр","казань","казан","чаша","кольцо","кот","парк","улица","собор"}:
                continue
            start=x+l;end=start+len(alias)
            if any(x0<end and start<x1 for ck,x0,x1 in hits[r["id"]] if ck==k or (x0<=start and x1>=end)):
                continue
            names={obj(x) for x in [gp["canonical_name"],*json.loads(gp["original_aliases"] or "[]")]}
            if obj(alias) not in names or PROBLEM_SURFACE.search(alias):
                continue
            if k in {"kaban","kremlin","syuyumbike","chasha","kremlin_bank"} and not any(len(x)>3 for x in terms(alias)):
                continue
            if add(r,k,start,end,"сверенный архивный алиас",around=(x,x+len(quote))):
                by_orig[k].append(z["evidence_id"])
    # Audit the complete frozen queue; links require a current anchored occurrence.
    decisions=[]
    old_queue=read_csv(previous/"ner_queue.csv")
    for n,q in enumerate(old_queue,1):
        r=by_id[q["review_id"]]; t=r["text"]; start,end=int(q["start"]),int(q["end"])
        if t[start:end]!=q["surface"]:
            raise ValueError("Очередь не соответствует HTML")
        candidates=[e for e in hits[r["id"]].values() if min(end,e["end"])-max(start,e["start"])>=3]
        if candidates:
            e=max(candidates,key=lambda e:(min(end,e["end"])-max(start,e["start"]),-e["start"]))
            code,k,why="resolved",e["object_id"],e["method"]
        else:
            # A unique typed gazetteer name may be absent from every prior regex.
            key=obj(q["surface"])
            opts={xwalk[x] for x in pi.get(key,()) if x in xwalk and g[x]["status"] in {"привязано","широкая география"}}
            if len(opts)==1 and not OUTSIDE_SURFACE.search(q["surface"]) and not GENERIC.search(q["surface"]):
                k=next(iter(opts))
                if add(r,k,start,end,"точное имя в локальном реестре"):
                    code,why="resolved","точное имя в локальном реестре"
                else:
                    code,k,why="ambiguous","","контекст не позволяет подтвердить городское место"
            elif OUTSIDE_SURFACE.search(q["surface"]):
                code,k,why="outside","","внешний объект или сравнение, без отождествления"
            elif GENERIC.search(q["surface"]) or PROBLEM_SURFACE.search(q["surface"]):
                code,k,why="generic","","нарицательное выражение или отсылка без однозначного имени"
            else:
                code,k,why="ambiguous","","нет однозначного соответствия в проверенных локальных именах"
        decisions.append(dict(queue_id=n,review_id=r["id"],site=r["site"],start=start,end=end,surface=q["surface"],
                        disposition=code,object_id=k,reason=why,quote=t[max(0,start-80):min(len(t),end+80)]))
    # For additions unsupported by any independent local name, require corroborating reviews.
    docs=defaultdict(set)
    for rid,es in hits.items():
        for e in es.values():
            docs[e["object_id"]].add(rid)
    disabled=set()
    for k,rs in docs.items():
        ids,osm_keys,local_names=geo_options(k)
        if k not in old_counts and k not in MERGE.values() and not ids and not osm_keys and not local_names and len(rs)<2:
            disabled.add(k)
    for d in decisions:
        if d["object_id"] in disabled:
            d.update(disposition="ambiguous",object_id="",reason="имя встретилось единожды, независимого подтверждения нет")
    e_rows=[];pair_rows=[];new_counts=Counter();review_counts=Counter(); contexts=Counter()
    pp={"N":"явно не посещено","O":"наблюдение / транзит","R":"рекомендация","P":"план",
        "F":"справочный контекст","E":"собственный опыт описан","A":"контекст не уточнён"}
    pri={k:i for i,k in enumerate("AFEROPN")}
    for rid,es in hits.items():
        groups=defaultdict(list)
        for (k,s,e),item in sorted(es.items(),key=lambda z:(z[0][1],z[0][2],z[0][0])):
            if k in disabled:
                continue
            t=by_id[rid]["text"]
            assert t[s:e]==item["surface"] and t[item["quote_start"]:item["quote_end"]]==item["quote"]
            item["object"]=rec.places[k].name
            groups[k].append(item)
            e_rows.append(item)
        for k,eg in sorted(groups.items()):
            rep=max(eg,key=lambda e:(pri[e["context"]],-(e["quote_end"]-e["quote_start"]),-e["start"]))
            ctx=sorted({e["context"] for e in eg})
            pair_rows.append(dict(**rep,context_label=pp[rep["context"]],all_contexts="|".join(ctx),occurrences=len(eg)))
            new_counts[k]+=1
            review_counts[rid]+=1
            contexts.update(ctx)
    assert len({(r["review_id"],r["object_id"]) for r in pair_rows})==len(pair_rows)==sum(new_counts.values())
    actual={(r["review_id"],r["object_id"]) for r in pair_rows}
    # Internal paired check against prior reference, grouped after alias merge.
    mapping={str(i["sample_no"]):i for i in sample(rows)}
    ref=defaultdict(set);ids=set();curr=None
    for l in (a.previous/"project/data/annotations.txt").read_text(encoding="utf-8").splitlines():
        if l.startswith("@"):
            curr=mapping[l[1:]]
            if curr["split"]=="audit":ids.add(curr["review_id"])
        elif l and not l.startswith("#") and curr["split"]=="audit":
            k,s,q=l.split("|",2); k=kmap(k)
            if k in rec.places and rec.places[k].scope=="kazan" and k not in NOT_CONCRETE:
                assert q in by_id[curr["review_id"]]["text"]
                ref[curr["review_id"]].add(k)
    gold={(rid,k) for rid,ks in ref.items() for k in ks}
    checks=[]; discrepancies=[]
    for mode,c in (("previous",old_pairs),("revised",actual)):
        p={(rid,kmap(k)) for rid,k in c if rid in ids}
        tp=len(gold&p);fp=len(p-gold);fn=len(gold-p)
        checks.append(dict(version=mode,n_reviews=len(ids),TP=tp,FP=fp,FN=fn,
                     precision=tp/(tp+fp),recall=tp/(tp+fn),f1=2*tp/(2*tp+fp+fn)))
        for rid,k in sorted(p^gold):
            discrepancies.append(dict(version=mode,review_id=rid,object_id=k,object=rec.places[k].name if k in rec.places else k,
                                      status="не было в старой разметке" if (rid,k) in p else "пропуск"))
    # Distinguish genuinely new pairs from ID harmonization in change accounting.
    normalized_old={(rid,kmap(k)) for rid,k in old_pairs if kmap(k) not in NOT_CONCRETE}
    changes=[]
    for k in sorted(new_counts.keys() | old_counts.keys(),key=lambda k:(-max(new_counts[k],old_counts.get(k,0)),k)):
        n0=old_counts.get(k,0);n1=new_counts[k]
        name=rec.places[k].name if k in rec.places else old_p[k]["object"]
        changes.append(dict(object_id=k,object=name,M_previous=n0,M=n1,delta=n1-n0,
            reason="объединение с "+MERGE[k] if k in MERGE else
            "отсечена неопределённость / постороннее значение" if k in NOT_CONCRETE else
            "новые варианты, проверка локального имени и омонимов" if n0!=n1 else "без изменения"))
    cat=[]
    for k,n in sorted(new_counts.items(),key=lambda z:(-z[1],rec.places[z[0]].name,z[0])):
        p=rec.places[k]; cand,osm_keys,local_names=geo_options(k)
        cat.append(dict(object_id=k,object=p.name,category=RUS_TYPES.get(p.kind,OFF_TYPES.get(p.kind,"Другие именованные объекты")),
                        kind=p.kind,parent_id=kmap(p.parent),M=n,share_pct=round(n*100/len(rows),3),
                        M_previous=old_counts.get(k,0),identity_evidence=SOURCE_PROOF if cand else
                        "локальный снимок OSM" if osm_keys or local_names else "имя по тексту корпуса",
                        gazetteer_ids=cand,osm_candidates=sorted(osm_keys),geo_names=[g[x]["canonical_name"] for x in cand],
                        local_names=local_names))
    out=a.out; out.mkdir(parents=True,exist_ok=True)
    out_csv(out/"Пары_M.csv",pair_rows)
    out_csv(out/"Все_свидетельства_M.csv",e_rows)
    out_csv(out/"Ревизия_953_кандидатов.csv",decisions)
    out_csv(out/"Изменения_частот.csv",changes)
    out_csv(out/"Проверка_M.csv",checks)
    out_csv(out/"Расхождения_контроля.csv",discrepancies)
    out_csv(out/"Реестр_570.csv",[{**r,"places_M":review_counts[r["id"]]} for r in rows])
    (out/"object_catalog.json").write_text(json.dumps(cat,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"gazetteer_crosswalk.json").write_text(json.dumps(xwalk,ensure_ascii=False,indent=2,sort_keys=True),encoding="utf-8")
    meta.update(reviews=len(rows),reviews_with_M=len(review_counts),objects=len(new_counts),pairs=len(pair_rows),
        occurrences=len(e_rows),contexts=dict(contexts),queue=dict(Counter(x["disposition"] for x in decisions)),
        previously_unmatched_pairs=len(actual-normalized_old),removed_pairs=len(normalized_old-actual),checks=checks,
        input_hashes={p.name:sha(p) for p in (a.gis,a.gis.with_name("osm_full_context.gpkg"),a.html,a.previous/"manifest.json",HERE/"refinements.psv",Path(__file__),
            *(a.osm/n for n in ("osm_named_public_places.json","osm_city_named_streets.json","osm_local_linear_geometries.json")))})
    (out/"content_summary.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:meta[k] for k in ("reviews","reviews_with_M","objects","pairs","queue","checks")},ensure_ascii=False))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("html","previous","gis","osm","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    analyze(p.parse_args())
