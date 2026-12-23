"""Paragraph and discourse based offline coder; output preserves literal source offsets."""
import argparse
from bisect import bisect_right
from collections import defaultdict,Counter
from pathlib import Path
import re
from common import HERE,SCOPES,GROUPS,rows,read,save,csv_out,digest
import themes as v1

FILES={"scenario":"Туристские_сценарии","positive":"Положительные_оценки","problem":"Проблемы_и_неудобства"}
DOMAIN_CODES={
    "условия поездки":{"lodging","transit","transport_good","traffic","transit_problem"},
    "туристское обслуживание":{"food_quality","service_good","content","affordability","queue","access","prices","street_sales","service_bad","food_bad"},
    "погодные условия":{"weather"},
    "общая реакция":{"overall_positive","dislike"},
    "общение с жителями":{"welcome"},
}
def domain(g,c):
    for name,codes in DOMAIN_CODES.items():
        if c in codes:return name
    return "туристская практика" if g=="scenario" else "городская среда"

TYPES={
    "museum":r"музе\w*|выставк\w*|экспозици\w*|экспонат\w*|галере\w*",
    "eat":r"кафе|кофейн\w*|столов\w*|ресторан\w*|пекарн\w*|блинн\w*|официант\w*|меню|заказ\w*|блюд\w*|обед\w*",
    "hotel":r"отел[ьяюе]\w*|гостиниц\w*|хостел\w*|апартамент\w*|номер\w*|заселени\w*",
    "water":r"набережн\w*|берег\w*|вод[ауы]|озер\w*|рек[аиуе]|канал\w*",
    "road":r"улиц\w*|проспект\w*|пешеходн\w+\s+зон\w*|бульвар\w*",
    "faith":r"мечет\w*|минарет\w*|собор\w*|храм\w*|церк\w*|церков\w*",
    "park":r"парк\w*|сад\w*|сквер\w*|алле[яеию]\w*",
    "leisure":r"аквапарк\w*|джакузи|бассейн\w*|зоопарк\w*|аттракцион\w*|карусел\w*",
    "station":r"станци\w+\s+метро|метро|остановк\w+|автовокзал\w*",
    "library":r"библиотек\w+",
    "theatre":r"театр\w*|спектакл\w*",
    "tower":r"башн\w*|колокольн\w*|смотров\w+\s+площадк\w*",
    "district":r"район\w*|слобод\w*|квартал\w*",
}
TP={k:v1.RX(v) for k,v in TYPES.items()}
KIND={
    "museum":{"museum","gallery","музей"},"eat":{"food","cafe","restaurant","fast_food"},
    "hotel":{"hotel","hostel","гостиница"},"water":{"water","embankment","beach"},
    "road":{"street","linear"},"faith":{"mosque","church","monastery"},
    "park":{"park","garden"},"leisure":{"waterpark","water_park","attraction","zoo"},
    "station":{"transport"},"theatre":{"theatre"},"tower":{"tower","обзорная точка"},
    "district":{"broad","district"},
}
STRICT={"museum":{"museum"},"food":{"eat"},"food_quality":{"eat","hotel"},
        "food_bad":{"eat","hotel"},"lodging":{"hotel"},"transit":{"station"},
        "transport_good":{"station"},"transit_problem":{"station"},
        "water_trip":{"water","station"},"waterfront":{"water","park"},
        "walk":{"road","water","park","district","open"}}
TYPED_RE=v1.RX(r"(?:в|на|у|из|с|по|около)\s+(?:(?:этом|этой|эту|этих|данном|самом|самой|том|той|этом\s+же)\s+)?(?:"+
    "|".join(TYPES.values())+r")")
ANAPHOR=v1.RX(r"там|туда|оттуда|здесь|сюда|внутри|снаружи|наверху|в\s+(?:нём|нем|ней|них)|у\s+(?:него|неё|нее)|"
               r"эт(?:от|а|о|ом|ой|ого|ому|им|у|их)\s+\w+|его\s+(?:фасад|интерьер)|её\s+(?:фасад|интерьер)")
CITY_EXPLICIT=v1.RX(r"(?:казань|город)\s*(?:[—–,\-:]\s*)?(?:весь|вся|в\s+целом|как\s+город|(?:мне\s+)?показал\w+|"
    r"(?:это\s+)?(?:(?:очень|просто|безумно|довольно|невероятно|такой|такая|поразительно)\s+){0,2}(?:красив\w*|чист\w*|опрятн\w*|удобн\w*|"
    r"дорог\w*|уютн\w*|гостеприимн\w*|приятн\w*|благоустроен\w*|зел[её]н\w*|интересн\w*|понрав\w*|впечатл\w*))|"
    r"(?:вс[яюеё]|всей|всему)\s+(?:казан\w*|город\w*)|(?:в\s+городе|в\s+казани)\s+[^.!?\n]{0,20}?(?:везде|всюду|в\s+целом)|"
    r"(?:красив\w+|чист\w+|ухоженн\w+|гостеприимн\w+|уютн\w+)\s+город")
CITY_LOC=v1.RX(r"(?:в|по)\s+(?:самой\s+|всей\s+|всему\s+)?(?:казани|городу|городе)")
ACT=v1.RX(r"посетил[аи]?|сходил[аи]?|зашл[аи]|заш[её]л|были|был[аи]?|побывал[аи]?|осмотрел[аи]?|увидел[аи]?|"
    r"пришл[аи]|приш[её]л|доехал[аи]?|добрал\w+|отправил\w+|стоял[аи]?|повернул[аи]?|погулял[аи]?|"
    r"гулял[аи]?|шли|прогулк\w+|встретил[аи]?|прошл[аи]|прош[её]л|ночевал[аи]?|остановил\w+")
VISIT=v1.RX(r"посетил[аи]?|побывал[аи]?|зашл[аи]|заш[её]л|заходил[аи]?|сходил[аи]?|были|был[аи]?|пров[её]л[аи]?|остановил\w+")
SCENE=v1.RX(r"затем|следующ\w+\s+(?:день|утром)|после\s+(?:этого|обеда|завтрака)|а\s+потом|далее|дальше|"
    r"оттуда\s+мы|выйдя\s+из|покинув|по\s+пути\s+(?:в|к)|по\s+дороге\s+(?:в|к)|переместил\w+|наконец")
SIDE=v1.RX(r"рядом\s+с|напротив|вблизи|недалеко\s+от|возле|неподал[её]ку\s+от|ориентир\w*|возле\s+выхода\s+из")
HEARSAY=v1.RX(r"(?:сестр\w*|подруг\w*|друзья|приятельниц\w*|коллег\w*|знаком\w*)\s+[^.!?\n]{0,30}?"
    r"\b(?:рассказ\w*|нахвал\w*|говорил\w*|советовал\w*|ездила|ездил)|по\s+отзывам|по\s+словам|говорят,?\s+что|"
    r"(?:читал\w+|слышал[аи]?)\s*,?\s+что")
FORWARD=v1.RX(r"рекоменду\w+|совету\w*|обязательн\w+\s+посетите|(?:если|когда)\s+вы|"
    r"можно\s+(?:будет\s+)?(?:сходить|покататься|посетить|прогуляться|попробовать|побывать|погулять)|"
    r"(?:планир\w+|хотелось\s+бы|хочу|хотим|собира\w+)\s+(?:\w+\s+){0,3}(?:сходить|посетить|поехать|побывать|прогуляться|погулять)")
RESULT=v1.RX(r"было|были|увидел[аи]?|понравил\w*|не\s+понравил\w*|встретил\w*|пробыли|показал\w*|"
    r"купил\w*|пришлось|прошли|зашли|гулял\w*|вышли|успел\w*|слушал\w*|любовал\w*|"
    r"разглядел\w*|зам[её]рзл\w*|не\s+смогл\w*|так\s+и\s+сделал\w*|мерцал\w*")
NEGATED=v1.RX(r"не\s+(?:удал\w*|смогл\w*|успел\w*|захотел\w*|собирал\w*|пош\w*|посетил\w*|побывал\w*|зашл\w*|"
    r"заходил\w*|сходил\w*|смотрел\w*|прошл\w*|подним\w*|стали)\s*(?:(?:даже|там|вовсе|туда|так\s+и)\s+){0,2}$")
DIAGNOSTIC={
    "access":v1.RX(r"закрыт\w*|не\s+работал\w*|ремонт\w*|реконструкци\w*|реставраци\w*|не\s+(?:пустил\w*|пуска\w*|впуска\w*|впустил\w*)|"
        r"вход|доступ|билет\w*|маск\w*|по\s+записи|в\s+выходн\w*|режим\w+\s+работ\w+|работающ\w+\s+(?:кафе|рестора\w*)|только\s+снаружи|внутрь\s+нельзя|вс[её]\s+занято"),
    "weather":v1.RX(r"мешал\w*|пришлось|не\s+смог\w*|не\s+дошл\w*|ушл\w*|зам[её]рзл\w*|промок\w*|"
        r"скользко|из-за|не\s+(?:порадовал\w*|удал\w*|попал\w*|очень)|укры\w*|спрята\w*|сложно\s+долго\s+гулять"),
}
ALIASES={
    "library":r"(?:национальн\w+\s+(?:культурн\w+\s+центр\w*\s*[«„" + '"' + r"]?\s*казань|библиотек\w+)(?:\s+(?:рт|татарстан\w*))?)|нкц\s*[«„" + '"' + r"]?\s*казань",
    "baumana":r"бауманк\w+|казанск\w+\s+арбат\w*|мини[- ]арбат\w*",
    "kulsharif":r"к[уо]л[\s‑–-]+шариф\w*",
    "kremlin_bank":r"кремл[её]вск\w+\s+набережн\w+",
    "water_riviera":r"аквапарк\w*\s*[«„" + '"' + r"]?\s*ривьер\w*",
    "social_museum":r"музе\w+\s+(?:ссср|советск\w+\s+быта)",
}

def prepare(source):
    tbl=source/"Таблицы"
    records=rows(tbl/"Реестр_570.csv")
    places={r["object_id"]:r for r in rows(tbl/"Частоты_M.csv")}
    texts={r["id"]:r["text"] for r in records}
    assert len(records)==len(texts)==570 and len(places)==348
    loc=defaultdict(list)
    def anchor(k,a,b,how):
        r=places[k]
        return dict(object_id=k,start=a,end=b,kind=r["kind"],object=r["object"],how=how)
    for e in rows(tbl/"Все_свидетельства_M.csv"):
        rid,k,a,b=e["review_id"],e["object_id"],int(e["start"]),int(e["end"])
        assert texts[rid][a:b]==e["surface"]
        loc[rid].append(anchor(k,a,b,"frozen_m"))
    exact=defaultdict(set)
    def form(s):return " ".join(re.findall(r"[\w-]+",s.casefold().replace("ё","е")))
    for k,p in places.items():
        n=form(p["object"])
        if len(n)>=9 and " " in n:exact[n].add(k)
    aliases={k:v1.RX(rx) for k,rx in ALIASES.items() if k in places}
    for r in records:
        t=r["text"];rid=r["id"]
        for k,rx in aliases.items():
            for m in rx.finditer(t):
                overlaps=[h for h in loc[rid] if m.start()<h["end"] and h["start"]<m.end()]
                # Historically the library is the former National Cultural Centre, not the Ushkova building.
                if k=="library" and re.search(r"(?i)культурн|нкц",m[0]):
                    loc[rid]=[h for h in loc[rid] if h not in overlaps or h["object_id"] not in {"ushkova"}]
                    overlaps=[h for h in overlaps if h["object_id"]!="ushkova"]
                if not overlaps:loc[rid].append(anchor(k,m.start(),m.end(),"typed_alias"))
        words=list(re.finditer(r"[\w-]+",t))
        for i,w in enumerate(words):
            for n in range(2,min(7,len(words)-i)+1):
                j=words[i+n-1]
                if j.end()-w.start()>100:break
                q=t[w.start():j.end()]
                if re.search(r"[.!?\n;]",q):break
                hit=exact.get(form(q))
                if not hit or len(hit)!=1:continue
                if any(w.start()<h["end"] and h["start"]<j.end() for h in loc[rid]):continue
                loc[rid].append(anchor(next(iter(hit)),w.start(),j.end(),"unique_catalog_name"))
        loc[rid]=sorted(loc[rid],key=lambda h:(h["start"],-(h["end"]-h["start"]),h["object_id"]))
    return records,places,loc

def typ(h):
    k=h["kind"]
    out={g for g,values in KIND.items() if k in values}
    if k in {"complex","square","bridge"}:out.add("open")
    if h["object_id"] in {"library"}:out.add("library")
    if h["object_id"] in {"water_riviera","zoo"}:out.add("leisure")
    if k=="museum":out.add("museum")
    return out

def frames():
    x=defaultdict(list)
    for line in (HERE/"context_frames.psv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            c,p=line.split("|",1);x[c].append(v1.RX(p))
    return x

def precedes_loc(t,s,h):
    left=t[max(s,h["start"]-55):h["start"]]
    return bool(v1.LOC_BEFORE.search(left) or re.match(r"(?i)^(?:на|по|в)\s+",t[h["start"]:h["end"]]))

def scene_head(t,s,e,current):
    line=t[s:e].strip(" \r\n.!?:;–—")
    if not current:return False
    q=current[0]
    before=t[s:q["start"]]
    named_heading=bool(re.fullmatch(r"[\s«„\"—–:\-0-9.]*",before) and
        re.match(r"\s+(?:Это|Мы|Здесь|Сюда|Несмотря|А\s+теперь)\b",t[q["end"]:e]))
    return named_heading or (len(line)<=100 and len({h["object_id"] for h in current})==1 and not ACT.search(line) and not re.search(r"[?;]",line))

def explicit_city(t,s,e,a,b,code,cur):
    near=t[s:e]
    if CITY_EXPLICIT.search(near):
        # Allow a different clearly named subject after a comma/conjunction.
        return not any(h["start"]>=a-32 and re.search(r"(?i)\b(?:зато|но|а\s+в|а\s+на|при\s+этом)\b",t[s:h["start"]]) for h in cur)
    if not CITY_LOC.search(near):return False
    if re.search(r"(?i)\b(?:вид\s+на|въезд\s+в|приехал[аи]?\s+в)\s+(?:казан\w+|город)",near):return False
    return not cur and (not TYPED_RE.search(near) or code in {"transport_good","architecture","cleanliness","welcome","affordability","traffic","culture","walkability"})

def segments(t):
    # HTML imports sometimes join sentences without a separating space.
    for a,b in v1.segments(t):
        s=a
        for m in re.finditer(r"(?<=[а-яёa-z]{2})[.](?=[А-ЯЁA-Z][а-яёa-z]{1,})",t[a:b]):
            pos=a+m.start()
            if re.search(r"(?i)\b(?:ул|гл|им|наб|рис|руб|см|тыс)$",t[max(a,pos-7):pos]):continue
            yield s,pos+1;s=pos+1
        if s<b:yield s,b

def frame_allowed(g,c,t,s,e,a,b,rule):
    span=t[s:e];left=t[max(s,a-84):a];cue=t[a:b]
    if HEARSAY.search(t[s:b]) and not re.search(r"(?i)\b(?:мы|я|мне|нам)\b",t[max(s,a-16):b]):
        return False
    if c in DIAGNOSTIC and not DIAGNOSTIC[c].search(span):
        if c=="weather" and re.search(r"(?i)очень\s+(?:холодно|жарко|ветрено)",span):pass
        else:return False
    if c=="access" and re.search(r"(?i)\b(?:не\s+удал\w*|не\s+смог\w*)\s+(?:туда\s+)?попасть",cue) and not re.search(
        r"(?i)закрыт|не\s+работа|билет|вход|ремонт|реставраци|реконструкци|не\s+пуст",span):return False
    if g=="scenario":
        if NEGATED.search(left[-54:]) or re.match(r"(?i)не\s+(?:удал|смог|посет|сход|пош|подн)",cue):return False
        if re.search(r"(?i)\b(?:если|когда)\s+вы\b",span):return False
        follow=t[b:min(len(t),e+175)].split("\n\n",1)[0]
        if FORWARD.search(left+cue):
            plan=FORWARD.search(left+cue)
            if not RESULT.search((left+cue)[plan.end():]) and not RESULT.search(follow[:110]):
                return False
        if re.search(r"(?i)\bрешил[аи]?\b",t[max(s,a-20):b]) and not RESULT.search(follow):return False
        if v1.HISTORIC.search(span) and not v1.FIRST.search(span):return False
        if v1.THIRD.search(span) and not v1.FIRST.search(span):return False
        # Past narration may follow a recommendation in the same paragraph.
        if rule!="lexical_v1":return not v1.NEG.search(left[-32:])
    if c=="crowds" and re.search(r"(?i)\b(?:веселится|веселились|отлично\s+развлека)\w*",span) and not re.search(
        r"(?i)мешал|не\s+пройти|не\s+протолкнуться|слишком",span):return False
    if c=="cleanliness" and re.search(r"(?i)\bчисто\s+для|чистопол\w+\b",cue):return False
    if rule=="lexical_v1":
        return v1.text_cues(c,g,t,s,e,a,b)
    if g=="positive" and c!="cleanliness" and (v1.NEG.search(left[-36:]) or re.search(r"(?i)\bне\s+(?:впечатли|понрави|порази)",cue)):return False
    return not (v1.HISTORIC.search(span) and not v1.FIRST.search(span) and c in {"access","environment"})

def choose(t,s,e,a,b,c,cur,prior,i,paras,forced=None):
    sentence=t[s:e];near=t[max(s,a-65):min(e,b+52)]
    if explicit_city(t,s,e,a,b,c,cur):
        return "city",None,"city_scope",s,e,"high"
    if not cur and not v1.COMPARE.search(near):
        for foreign in v1.OUTSIDE.finditer(near):
            if re.search(r"(?i)\b(?:в|из|до|под)\s+$",near[max(0,foreign.start()-16):foreign.start()]):
                return "outside",None,"external_scope",s,e,"medium"
    if c=="weather":
        return "unlocated",None,"weather_is_context",s,e,"medium"
    expected=STRICT.get(c,set())
    if c=="walk" and re.search(r"(?i)\b(?:вокруг|по\s+территори\w+)\b",near):expected=expected|{"faith","tower","museum"}
    if c in {"food","food_quality"} and ANAPHOR.search(near) and not TYPED_RE.search(near):expected=expected|{"road","open","district"}
    natural={k for k,p in TP.items() if p.search(near)}
    # Explicit kind in the clause distinguishes, e.g., a mosque in a larger complex.
    if expected and expected&natural:natural &= expected
    candidates=[]
    for h in cur:
        x,y=h["start"],h["end"]; kinds=typ(h)
        if expected and not kinds&expected:continue
        d=v1.proximity(x,y,a,b)
        if d>100:continue
        prefix=t[max(s,x-52):x]
        middle=t[min(y,b):max(a,x)]
        embedded=x<b and a<y
        prep=precedes_loc(t,s,h)
        sided=bool(SIDE.search(prefix[-35:])) and not embedded and c not in {"scenic","photo"}
        if sided:continue
        if c=="architecture" and natural and kinds and not natural&kinds and re.search(r"(?i)\bи\b",middle):continue
        if re.search(r"[;!?]|\b(?:но|однако|зато|напротив|рядом\s+с|вместо)\b",middle,re.I):continue
        if c=="walk" and re.search(r"(?i)\b(?:до|к|возле|напротив)\s*$",prefix) and not embedded:continue
        if c in {"museum","food","lodging","transit","walk"} and v1.NO_USE.search(t[max(s,x-55):min(e,y+36)]):
            if not ACT.search(t[max(s,x-26):x]):continue
        if natural and kinds and not (natural&kinds) and c in {"crowds","queue","access","food_quality","cleanliness","scenic","prices"} and not embedded:
            continue
        direct=embedded or bool(prep and d<=64) or (d<=34 and not re.search(r"[;,]",middle))
        if forced==h["object_id"] and d<=90:direct=True
        if not direct:continue
        val=(78 if embedded else 52 if prep else 42)-min(d,55)*.65+(21 if natural&kinds else 0)
        if forced==h["object_id"]:val+=54
        candidates.append((val,h,("explicit_relation" if (embedded or prep) else "local_predicate"),s))
    near_kind={k for k,p in TP.items() if p.search(near)}
    types_in_ref=near_kind if TYPED_RE.search(near) or c in {"access","queue","cleanliness","food_quality","affordability","prices","content"} else set()
    if expected and types_in_ref & expected:types_in_ref &= expected
    coref=bool(ANAPHOR.search(near) or re.search(r"(?i)\b(?:отсюда|тут|е[её]\s+(?:внутренн|внешн|убранств)|так\s+делал)",near))
    ellipsis=(not cur and c in {"cleanliness","affordability","queue","access","prices","food_quality","content","overall_positive","dislike","service_good","service_bad"})
    resumed=bool(ACT.search(near)) and bool(types_in_ref)
    if not candidates or coref:
        for j,(ps,pe,hh,head) in reversed(list(enumerate(prior))[-7:]):
            gap=s-pe
            if gap>520:break
            para_gap=paras[i]-paras[j]
            if para_gap>2:break
            between=t[pe:s]
            if CITY_EXPLICIT.search(between) or (SCENE.search(between) and ACT.search(between)):break
            if re.search(r"(?i)\b(?:в|на)\s+(?:друг\w+|следующ\w+|соседн\w+)\s+(?:кафе|музе\w+|улиц\w+|отел\w+|парк\w+)",between+sentence):break
            if not (coref or resumed or (ellipsis and (para_gap==0 or head or gap<4))):continue
            for h in hh:
                kinds=typ(h)
                if expected and not expected&kinds:continue
                if types_in_ref and not types_in_ref&kinds and not (c in {"access","affordability"} and coref and not expected):continue
                if cur and not (coref or types_in_ref) and any(q["object_id"]!=h["object_id"] for q in cur):continue
                if h["end"]<a-550 or re.search(r"(?i)рядом\s+с\s*$",t[max(ps,h["start"]-28):h["start"]]):continue
                if not coref and not resumed and not head and (gap>155 or len({q["object_id"] for q in hh})>1):continue
                if para_gap>0 and not (head or coref or types_in_ref or (gap<4 and not cur)):continue
                val=39+(22 if coref else 0)+(28 if types_in_ref&kinds else 0)+(12 if head else 0) - min(35,gap*.065)-6*para_gap
                candidates.append((val,h,"typed_coreference" if types_in_ref&kinds else "paragraph_topic",ps))
            if hh and not coref and not resumed and not types_in_ref:break
    if not candidates and not cur:
        for j,(ps,pe,hh,head) in reversed(list(enumerate(prior))[-7:]):
            if s-pe>420 or paras[i]-paras[j]>1:break
            between=t[pe:s]
            if SCENE.search(between) and ACT.search(between):break
            if hh and head:
                h=hh[0];kinds=typ(h)
                conflict=(expected and not expected&kinds) or (types_in_ref and not types_in_ref&kinds)
                if not conflict and (coref or ellipsis or re.search(r"(?i)\b(?:убранств\w+|фасад\w*|по\s+территори\w+|вид\s+с|пешком|вокруг)\b",near)):
                    candidates.append((47,h,"paragraph_heading",ps))
                break
            if CITY_EXPLICIT.search(t[ps:pe]) and not hh and c in {"architecture","cleanliness","amenities","welcome","atmosphere"} and not re.search(r"(?i)\b(?:здани\w+|фасад\w*|внутри|отел\w+|местечк\w+)\b",near):
                return "city",None,"city_topic",ps,e,"medium"
    unique={}
    for val,h,role,p in sorted(candidates,key=lambda x:(-x[0],-x[1]["start"],x[1]["object_id"])):
        unique.setdefault(h["object_id"],(val,h,role,p))
    ranked=list(unique.values())
    if ranked and ranked[0][0]>=30:
        v,h,role,p=ranked[0]
        if len(ranked)>1 and ranked[1][0]>v-11:
            return "ambiguous",None,"competing_targets",s,e,"low"
        return "local",h,role,p,e,("high" if role=="explicit_relation" or v>=72 else "medium")
    if CITY_LOC.search(sentence) and not (types_in_ref or cur):
        return "city",None,"city_scope",s,e,"medium"
    if cur or coref:
        return "ambiguous",None,"target_unresolved",s,e,"low"
    return "unlocated",None,"no_named_target",s,e,"medium"

def extract(r,loc,patterns,extra):
    t=r["text"]; parts=list(segments(t));starts=[s for s,e in parts]
    buckets=defaultdict(list)
    for h in loc:
        i=max(0,bisect_right(starts,h["start"])-1)
        if i<len(parts) and h["end"]<=parts[i][1]:buckets[i].append(h)
    blanks=[m.end() for m in re.finditer(r"\n[ \t]*\n",t)]
    paras=[bisect_right(blanks,s) for s in starts]
    prior=[];out=[]
    for i,(s,e) in enumerate(parts):
        cur=buckets[i]; span=t[s:e]
        events=[]
        for g,c,title,rx in patterns:
            for p,rule in [(rx,"lexical_v1"),*((p,"frame") for p in extra[c])]:
                for m in p.finditer(t,s,e):
                    events.append((g,c,title,m.start(),m.end(),rule,None))
        titles={c:(g,tt) for g,c,tt,rx in patterns}
        for g,c,a,b,rule in v1.target_cues(t,s,e,cur):
            events.append((g,c,titles[c][1],a,b,rule,None))
        for h in cur:
            kinds=typ(h)
            x,y=h["start"],h["end"]
            p=max(s,x-95); left=t[p:x]
            actions=list(VISIT.finditer(left))
            if not actions:continue
            act=actions[-1]
            gap=left[act.end():]
            if len(gap)>56 or re.search(r"[!?;]|\b(?:после|рядом|напротив|зато)\b",gap,re.I):continue
            for k,c in (("museum","museum"),("eat","food"),("leisure","leisure"),("hotel","lodging")):
                if k in kinds:
                    g,title=titles[c]
                    events.append((g,c,title,p+act.start(),y,"typed_action",h["object_id"]))
        accepted=[]
        for g,c,title,a,b,rule,forced in events:
            if not frame_allowed(g,c,t,s,e,a,b,rule):continue
            scope,h,attachment,x,y,conf=choose(t,s,e,a,b,c,cur,prior,i,paras,forced)
            # A water-specific walk can inherit the same explicitly linked shoreline.
            pairs=[(c,title)]
            if c=="walk" and h and typ(h)&{"water"} and h["kind"]!="water":pairs.append(("waterfront",titles["waterfront"][1]))
            x,y=v1.cut(t,x,y,min(a,h["start"]) if h else a,max(b,h["end"]) if h else b)
            if h and not x<=h["start"]<h["end"]<=y:
                scope,h,attachment,conf="unlocated",None,"quote_excludes_anchor","low"
            for c,title in pairs:
                base=domain(g,c)
                contextual=("туристское обслуживание" if h and base=="городская среда" and c in {"cleanliness","amenities","atmosphere","noise"} and typ(h)&{"eat","hotel"} else base)
                accepted.append(dict(review_id=r["id"],site=r["site"],group=g,code=c,category=title,domain=base,context_domain=contextual,
                    scope=scope,scope_label=SCOPES[scope],confidence=conf,object_id=h["object_id"] if h else "",
                    object=h["object"] if h else "",match_start=a,match_end=b,reason=t[a:b],quote_start=x,quote_end=y,
                    quote=t[x:y],anchor_start=h["start"] if h else "",anchor_end=h["end"] if h else "",
                    anchor_surface=t[h["start"]:h["end"]] if h else "",attachment=attachment,rule=rule,
                    anchor_source=h["how"] if h else "",paragraph=paras[i]+1))
        specific={(x["group"],x["scope"],x["object_id"]) for x in accepted if x["code"] not in {"overall_positive","dislike"}}
        best=[]
        for z in sorted(accepted,key=lambda x:(x["code"],x["scope"]!="local",x["confidence"]!="high",
                                               x["rule"]=="lexical_v1",x["match_end"]-x["match_start"],x["match_start"])):
            if z["code"] in {"overall_positive","dislike"} and ((z["group"],z["scope"],z["object_id"]) in specific
                 or any(x["group"]==z["group"] and x["code"] not in {"overall_positive","dislike"} and
                   v1.proximity(x["match_start"],x["match_end"],z["match_start"],z["match_end"])<=16 for x in accepted)):continue
            if any(x["code"]==z["code"] and (x["object_id"]==z["object_id"] or not z["object_id"] and x["scope"]=="local") and
                v1.proximity(x["match_start"],x["match_end"],z["match_start"],z["match_end"])==0 for x in best):continue
            best.append(z)
        out.extend(sorted(best,key=lambda z:(z["match_start"],z["code"],z["object_id"])))
        prior.append((s,e,cur,scene_head(t,s,e,cur)))
    return out

def run(source,out):
    records,places,loc=prepare(source)
    patterns=v1.taxonomy();extras=frames()
    ev=[]
    for i,r in enumerate(records,1):
        for j,x in enumerate(extract(r,loc[r["id"]],patterns,extras),1):
            t=r["text"]
            assert t[x["quote_start"]:x["quote_end"]]==x["quote"]
            assert t[x["match_start"]:x["match_end"]]==x["reason"]
            assert x["quote_start"]<=x["match_start"]<x["match_end"]<=x["quote_end"]
            if x["scope"]=="local":
                a,b=x["anchor_start"],x["anchor_end"]
                assert x["quote_start"]<=a<b<=x["quote_end"] and t[a:b]==x["anchor_surface"]
                assert x["object_id"] in places
            else:assert not x["object_id"]
            x["evidence_id"]=f"{r['id']}:R{j:03d}"
            ev.append(x)
        if i%150==0:print(i,flush=True)
    freq,local=v1.aggregate(ev,records,places,patterns)
    ts=out/"tables";ts.mkdir(parents=True,exist_ok=True)
    for f in freq:f["domain"]=domain(f["group"],f["code"])
    for f in local:f["domain"]=domain(f["group"],f["code"])
    for g,name in FILES.items():csv_out(ts/(name+".csv"),[r for r in freq if r["group"]==g])
    csv_out(ts/"Т4_Все_тематические_свидетельства.csv",ev)
    csv_out(ts/"Т4_Темы_по_местам.csv",local)
    ds=defaultdict(set);cover=defaultdict(set)
    for x in ev:
        if x["scope"]!="outside":
            cover[x["review_id"]].add(x["code"]);ds[x["group"],x["context_domain"]].add(x["review_id"])
    csv_out(ts/"Т4_Покрытие_570.csv",[dict(review_id=r["id"],site=r["site"],date=r.get("date",""),
         processed=1,unique_themes=len(cover[r["id"]])) for r in records])
    csv_out(ts/"Т4_Домены.csv",[dict(group=g,domain=d,unique_reviews=len(rr)) for (g,d),rr in sorted(ds.items())])
    src=source/"Таблицы"
    summary=dict(reviews=len(records),coded=sum(bool(x) for x in cover.values()),catalog=len(places),
         evidence=len(ev),scopes=dict(Counter(x["scope"] for x in ev)),
         local_reviews=len({x["review_id"] for x in ev if x["scope"]=="local"}),
         local_places=len({x["object_id"] for x in ev if x["scope"]=="local"}),
         city_reviews=len({x["review_id"] for x in ev if x["scope"]=="city"}),
         source_sha={f.name:digest(f) for f in (src/"Реестр_570.csv",src/"Частоты_M.csv",src/"Все_свидетельства_M.csv")},
         algorithm_sha={f.name:digest(f) for f in (Path(__file__),HERE/"context_frames.psv",HERE/"themes.py",HERE/"themes.psv",HERE/"theme_extensions.psv")})
    save(ts/"t4_summary.json",summary);print(summary,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("source","out"):p.add_argument("--"+a,type=Path,required=True)
    a=p.parse_args();run(a.source,a.out)
