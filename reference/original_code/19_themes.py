"""Serial theme extraction from 570 full texts with source offsets and scoped evidence."""
from bisect import bisect_right
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import re
import sys

from common import HERE,GROUPS,SCOPES,rows,csv_out,save,read,digest,audit_draw

RX=lambda p:re.compile(r"(?<!\w)(?:"+p+r")(?!\w)",re.I)
SENT=re.compile(r"[!?.]+(?=\s|$)|[\r\n]+|[;]+")
SPLIT=re.compile(r",\s*(?=(?:но|однако|зато|а\s+(?:мы|я|в|на|потом|затем|здесь|там))\b)",re.I)
CITY=RX(r"казан[ьиью](?![\s-]+(?:арен\w+|пассажирск\w+))|город\w*|столиц\w*\s+(?:республик\w+\s+)?татарстан\w*|по\s+всей\s+казани|по\s+всему\s+городу")
CITY_SUBJ=RX(r"(?:в|по|для|из)\s+(?:самой\s+|всей\s+|всему\s+)?(?:казани|городу|городе)|"
             r"(?:казань|город)\s*(?:[-—,]\s*)?(?:\w+\s+){0,2}(?:чист\w*|красив\w*|благоустроен\w*|великолеп\w*|"
             r"потрясающ\w*|удобн\w*|очень|гостеприимн\w*|ухоженн\w*|зел[её]н\w*|понравил\w*)")
OUTSIDE=RX(r"(?:свияжск|раи[фф]|йошкар|иннополис|болгар|елабуг|чебоксар|саратов|нижегород|"
           r"москв|петербург|питер|тольятти|уф[аеуы]|маха?чкал|бугульм|верхн\w+\s+услон)\w*")
COMPARE=RX(r"как\s+в|чем\s+в|по\s+сравнению\s+с|в\s+отличие\s+от|не\s+то\s+что|например,\s+в")
NEG=RX(r"(?:(?:совсем|вовсе|почти|практически|нам|мы|я|к\s+счастью)\s+)?(?:не|ни|без|нет|отсутстви\w+)"
       r"(?:\s+(?:так|таких|очень|было|были|была|заметил[аи]?|оказал\w+|испыта\w+|столь|самых)){0,4}\s*$")
INTENT=RX(r"совету\w*|рекоменду\w+|рекомендовал[аи]?|(?:если|когда)\s+вы\b|можно\s+(?:было\s+)?"
          r"(?:погулять|покататься|сходить|прокатиться|попробовать|посетить|проехать)|"
          r"не\s+(?:успел\w+|успел|смог\w*|удалось|планир\w+)|планир\w+\s+(?:побывать|посетить|сходить|гулять|поехать)|"
          r"если\s+бы|в\s+следующий\s+раз")
THIRD=RX(r"(?:другие\s+)?(?:туристы|гости|местные|жители|они|он[аи])\s+(?:\w+\s+){0,2}"
         r"(?:посетил\w*|гулял\w*|поехал\w*|посмотрел\w*|съездил\w*|сходил\w*|фотографировал\w*)")
FIRST=RX(r"я|мы|меня|мне|нас|нам|с\s+нами|наш\w*|мо[яёей]|мой|сво\w*")
HISTORIC=RX(r"в\s+(?:[IVXLCDM]+|1[0-9]{3})\s*(?:век\w*|гг?|год\w*)|в\s+советск\w+\s+время|"
            r"в\s+годы\s+(?:войны|революци\w+)|в\s+дореволюционн\w+\s+время|после\s+революци\w+|"
            r"1[0-9]{3}(?:-х|‑х)?\s+год\w+|[IVXLCDM]+\s+век\w*")
LOC_BEFORE=re.compile(r"(?i)\b(?:в|во|на|у|по|до|вдоль|около|возле|к|из|с|со|под|через|с\s+видами\s+на|"
                      r"в\s+районе|неподал[её]ку\s+от)\s+(?:[«\"(]?\s*)?(?:(?:самом|самой|самой)\s+)?$")
LOC_INCLUDED=re.compile(r"(?i)^\s*(?:по|на|в|у|вдоль)\s+")
COREF=re.compile(r"(?i)^[«\"\s(]*(?:там|туда|внутри|наверху|в\s+(?:нем|нём|ней|этом\s+(?:музее|кафе|храме|парке))|"
                r"этот\s+(?:парк|музей|храм|дворец)|эта\s+(?:улица|набережная))\b")
LOCATIVE=RX(r"в\s+(?:этом\s+)?(?:музе\w+|парке|зоопарке|ресторане|кафе|отел\w+|гостиниц\w+|кремле|зале)|"
            r"на\s+(?:этой\s+)?(?:улиц\w+|набережн\w+|площад\w+)|(?:на\s+входе|внутри|изнутри|в\s+очереди)")
NOISY=RX(r"понравилось\s+не\s+очень|без\s+(?:особых\s+)?проблем")
COREF_BODY=RX(r"этого\s+(?:здания|театра|музея|храма)|там|туда|в\s+(?:этом\s+(?:месте|музее|кафе|парке|ресторане)|"
               r"нём|нем|ней)|у\s+него|вход\s+туда")
NO_USE=RX(r"не\s+(?:пошл[аи]|пош[её]л|сходил[аи]?|побывал[аи]?|посетил[аи]?|зашл[аи]|заш[её]л|заходил[аи]?)"
          r"|не\s+(?:успел\w+|смог\w*|удалось)\s+(?:\w+\s+){0,2}(?:попасть|зайти|посетить)")

# Anchored predicates evaluated only around a real, prevalidated object name.
QUALITY_ADJ=RX(r"красив\w+|прекрасн\w+|великолеп\w+|величествен\w+|эффектн\w+|потрясающ\w+")
CLEAN_ADJ=RX(r"чист\w+|опрятн\w+")
ACCESS_ADJ=RX(r"(?:не\s+работал[аои]?|был[аои]?\s+(?:временно\s+)?закрыт\w*|не\s+открывал\w*|недоступен)")
PREDICATE_PREFIX=re.compile(r"(?i)^\s*[,—–:()«»\"]*\s*(?:(?:это|тоже|был[аои]?|оказал\w+|очень|всегда|"
                            r"очень|довольно|безумно|особенно|нереально|действительно)\s+){0,4}$")
ARCH_KINDS={"landmark","tower","church","mosque","monastery","museum","theatre","monument","complex",
            "embankment","street","bridge","object","архитектурный объект","религиозный объект","территория / комплекс"}
PLACE_TYPES={"walk":{"street","park","garden","embankment","district","broad","water","bridge","square","complex","linear"},
             "waterfront":{"water","embankment","park","garden","beach","district"},
             "museum":{"museum","gallery","музей"},
             "food":{"food","cafe","restaurant","fast_food"},
             "food_quality":{"food","cafe","restaurant","fast_food","hotel"},
             "food_bad":{"food","cafe","restaurant","fast_food","hotel"},
             "lodging":{"hotel","hostel","гостиница"},
             "leisure":{"attraction","park","waterpark","water_park","zoo","stadium"},
             "transit":{"transport","street","bridge"},
             "transport_good":{"transport","street","bridge"},
             "traffic":{"transport","street","bridge","square","embankment"},
             "guided":set(),
             "viewpoint":{"landmark","tower","church","attraction","complex","обзорная точка"},
             "water_trip":{"water","transport","beach","embankment"},
             "service_bad":{"hotel","hostel","food","cafe","restaurant","museum","attraction","transport","theatre"},
             "service_good":{"hotel","hostel","food","cafe","restaurant","museum","attraction","transport","theatre"}}
PRIMARY_PREF={"architecture":ARCH_KINDS,"scenic":{"water","embankment","complex","landmark","tower","bridge","park"},
              "crowds":{"street","embankment","park","square","complex","museum","attraction","theatre","mosque","church"}}
EVIDENCE_FIELDS=("evidence_id","review_id","site","group","code","category","scope","scope_label","confidence",
                 "object_id","object","match_start","match_end","reason","quote_start","quote_end","quote",
                 "anchor_start","anchor_end","anchor_surface","attachment","rule")


def taxonomy():
    data=[]
    extra=defaultdict(list)
    for line in (HERE/"theme_extensions.psv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            c,p=line.split("|",1);extra[c].append(p)
    for l in (HERE/"themes.psv").read_text(encoding="utf-8").splitlines():
        if not l.strip() or l.startswith("#"):continue
        g,c,t,p=l.split("|",3); assert g in GROUPS
        data.append((g,c,t,RX("|".join([p.strip(),*extra[c]]))))
    assert len({c for g,c,t,p in data})==len(data)
    return data

def segments(t):
    ends=[0]
    for m in SENT.finditer(t):
        if m[0]==".":
            s=t[max(0,m.start()-7):m.start()]
            if re.search(r"(?:\b(?:г|р|ул|наб|им|д|т|п|см|рис|руб|тыс|кв|ч)|\b[А-ЯЁ])$",s):
                continue
        ends.append(m.end())
    if ends[-1]<len(t):ends.append(len(t))
    out=[]
    for a,b in zip(ends,ends[1:]):
        begin=a
        for m in SPLIT.finditer(t,a,b):
            if t[begin:m.end()].strip():out.append((begin,m.end()))
            begin=m.end()
        if begin<b and t[begin:b].strip():out.append((begin,b))
    return out

def proximity(x,y,a,b):
    return max(0,a-y,x-b)

def cut(t,a,b,ma,mb):
    if b-a>650:
        a=max(a,ma-275); b=min(b,mb+275)
    while a<ma and t[a].isspace():a+=1
    while b>mb and t[b-1].isspace():b-=1
    return a,b

def decide_scope(code,text,sa,sb,a,b,anchors,prev):
    scope=text[sa:sb]; before=text[sa:a]; nearby=text[max(sa,a-105):min(sb,b+100)]
    external=next(iter(OUTSIDE.finditer(nearby)),None)
    city_name=bool(RX(r"казан[ьиью](?![\s-]+арен\w+)").search(nearby))
    if external and not city_name and not anchors:
        x=nearby[:external.start()]
        if not COMPARE.search(x[-55:]) and (re.search(r"(?i)\b(?:в|из|на|до|под)\s*$",x[-28:]) or
                                           re.search(r"(?i)свияж|раи[ф]|болгар|елабуг",external[0])):
            return "outside",None,"explicit_external_place",sa,sb,"high"
    prefer=PLACE_TYPES.get(code) or PRIMARY_PREF.get(code)
    city_explicit=bool(CITY_SUBJ.search(nearby))
    city_in_match=bool(CITY.search(text[a:b])) and not RX(r"вид\w*\s+на\s+город").search(text[a:b])
    ranked=[]
    for h in anchors:
        x,y=h["start"],h["end"]; dd=proximity(x,y,a,b)
        if dd>100:continue
        cue=LOC_BEFORE.search(text[max(sa,x-48):x]) or LOC_INCLUDED.match(text[x:y])
        between=text[min(y,b):max(a,x)]
        if re.search(r"(?i)[;!?]|\b(?:между|напротив|недалеко\s+от|помимо|рядом\s+с)\b",between):
            continue
        if code in PLACE_TYPES and x<a and NO_USE.search(text[max(sa,x-34):min(a,y+20)]):
            continue
        if code=="guided" and y<a and re.search(r"(?i)посетил[аи]?",text[sa:x]) and "," in between:
            continue
        if code in {"architecture","scenic"} and re.search(r"(?i)\b(?:фото\w*|фотографи\w*|снимк\w*)\b",text[a:max(b,y)]) and not cue:
            continue
        if prefer and h["kind"] not in prefer and code in {"food","food_quality","food_bad","museum","lodging","transit",
                                                          "transport_good","waterfront","water_trip","service_good","service_bad"}:
            continue
        crossing=bool(re.search(r"(?i)\b(?:город|казан[ьи]|везде|всюду)\b",between)) and not cue
        if crossing and (city_explicit or dd>16):continue
        link=(dd<=26 or bool(cue and dd<=62))
        if not link:continue
        if city_in_match and not (x<b and a<y):
            continue
        if city_explicit and dd>18 and not (cue and dd<=30):
            continue
        score=110-dd+(22 if cue else 0)+(30 if dd==0 else 0)+(10 if prefer and h["kind"] in prefer else 0)
        ranked.append((score,h,dd,bool(cue)))
    if ranked:
        ranked.sort(key=lambda r:(-r[0],r[2],r[1]["start"],r[1]["object_id"]))
        _,h,dist,cue=ranked[0]
        competing=[r for r in ranked if r[1]["object_id"]!=h["object_id"] and ranked[0][0]-r[0]<16]
        if competing:
            return "ambiguous",None,"multiple_nearby_places",sa,sb,"low"
        return "local",h,"in_clause_relation" if cue else "adjacent_predicate",sa,sb,"high" if cue or dist<18 else "medium"
    if city_in_match or city_explicit or (CITY.search(nearby) and not LOCATIVE.search(nearby) and not anchors):
        return "city",None,"explicit_city_scale",sa,sb,"high"
    if prev and (COREF.match(scope) or COREF_BODY.search(scope[:140])):
        pa,pb,ph=prev
        valid=[h for h in ph if (not prefer or h["kind"] in prefer or code not in {"museum","food","waterfront","lodging","water_trip"})]
        unique={h["object_id"] for h in ph}
        bare=bool(ph and len(text[pa:pb].strip())<max(55,ph[-1]["end"]-ph[-1]["start"]+15))
        if len(unique)==1 and valid and (not anchors or {h["object_id"] for h in anchors}<=unique) and sa-pb<7 and a-pa<340 and (
            bare or not re.search(r"\n\s*\n",text[max(0,pb-2):sa+2])):
            h=valid[-1]
            return "local",h,"adjacent_coreference",pa,sb,"medium"
    if anchors and (len({h["object_id"] for h in anchors})>1 or city_name):
        return "ambiguous",None,"reference_not_established",sa,sb,"low"
    return "unlocated",None,"no_reliable_place",sa,sb,"medium"

def text_cues(code,typ,t,sa,sb,a,b):
    before=t[max(sa,a-85):a]
    tail=before[-35:]
    phrase=t[a:b]
    local=t[max(sa,a-90):min(sb,b+90)]
    if code=="architecture" and (re.match(r"(?i)интересн\w+\s+город",phrase) or
        re.search(r"(?i)(?:красив\w+|прекрасн\w+)\s+(?:фотографи\w+|фото|снимк\w+)",local)):
        return False
    if code=="cleanliness" and re.search(r"(?i)\bчисто\s+для\b",local):
        return False
    if code=="affordability" and re.search(r"(?i)вбил\w+\s+в\s+поиск|параметры\s+поиска|искал\w+\s+(?:\w+\s+){0,3}по\s+адекватн",local):
        return False
    if typ in {"positive","scenario"} and NEG.search(tail):
        return False
    if typ=="problem" and code not in {"access","utilities","accessibility","dislike"}:
        if NEG.search(tail) or re.match(r"(?i)^\s+(?:не\s+(?:было|видел\w*|заметил\w*)|нет|отсутств\w+)",t[b:sb]):
            return False
    if typ=="scenario":
        if INTENT.search(before) or NOISY.search(phrase):
            return False
        if THIRD.search(local) and not FIRST.search(local):
            return False
        if re.search(r"(?i)\b(?:хотел[аи]?|собирал\w+|мечтал[аи]?|решил[аи]?)\s+(?:\w+\s+){0,2}$",before[-45:]):
            return False
    if typ=="problem" and HISTORIC.search(local) and not FIRST.search(local) and code in {"access","environment","weather"}:
        return False
    if typ=="problem" and re.search(r"(?i)\b(?:почитали|читали|говорят|по\s+отзывам|слышал\w*)\s*[, ]*\s*(?:что|будто)\b",before):
        return False
    if code=="access" and re.search(r"(?i)\b(?:только-только\s+открывал\w+|ещё\s+не\s+открыли\s+утром)\b",local):
        return False
    if code=="crowds" and re.search(r"(?i)\bприезжа\w+\s+(?:сюда\s+)?(?:очень\s+)?много\s+турист\w+\b",local) and not re.search(r"(?i)слишком|меша\w+|неудобно",local):
        return False
    return True

def target_cues(t,sa,sb,anchors):
    for h in anchors:
        x,y=h["start"],h["end"]
        right=t[y:min(sb,y+64)]
        left=t[max(sa,x-50):x]
        for group,code,p in (("positive","architecture",QUALITY_ADJ),("positive","cleanliness",CLEAN_ADJ),
                              ("problem","access",ACCESS_ADJ)):
            if code=="architecture" and h["kind"] not in ARCH_KINDS:continue
            for m in p.finditer(right):
                if m.start()<36 and PREDICATE_PREFIX.fullmatch(right[:m.start()]):
                    yield group,code,y+m.start(),y+m.end(),"object_predicate"
            if group=="positive":
                for m in p.finditer(left):
                    if len(left)-m.end()<17 and re.fullmatch(r'[\s«"(]*(?:(?:мечет[ьи]|театр\w*|дворец|собор\w*|город)\s*)?',left[m.end():],re.I):
                        yield group,code,max(sa,x-50)+m.start(),max(sa,x-50)+m.end(),"object_adjective"

def extract(review,locations,patterns,by_code):
    t=review["text"]
    segs=segments(t); starts=[a for a,b in segs]
    idx=defaultdict(list)
    for h in locations:
        i=max(0,bisect_right(starts,h["start"])-1)
        if h["end"]<=segs[i][1]:idx[i].append(h)
    allrows=[]
    seen=set()
    for i,(sa,sb) in enumerate(segs):
        current=idx[i]
        prev=(segs[i-1][0],segs[i-1][1],idx[i-1]) if i else None
        cues=[]
        for typ,code,title,rx in patterns:
            for m in rx.finditer(t,sa,sb):
                cues.append((typ,code,m.start(),m.end(),"lexical"))
        cues.extend(target_cues(t,sa,sb,current))
        if prev and re.search(r"(?i)\b(?:там|туда|вдоль\s+воды)\b",t[sa:sb]):
            waters={h["object_id"] for h in prev[2] if h["kind"] in {"embankment","water","beach"}}
            if len(waters)==len({h["object_id"] for h in prev[2]})==1:
                for typ,code,a,b,rule in list(cues):
                    if code=="walk":cues.append(("scenario","waterfront",a,b,"waterfront_coreference"))
        # Explicit visit to a named museum, without the generic word "музей" in the same phrase.
        for h in current:
            if h["kind"] in {"museum","gallery","музей"}:
                left=t[max(sa,h["start"]-63):h["start"]]
                if m:=re.search(r"(?i)\b(?:посетил[аи]?|побывал[аи]?\s+в|были\s+в|зашл[аи]\s+в|сходил[аи]?\s+в)\s+[«\"]?\s*$",left):
                    cues.append(("scenario","museum",max(sa,h["start"]-63)+m.start(),h["end"],"named_museum"))
        accepted=[]
        for typ,code,a,b,rule in sorted(set(cues),key=lambda z:(z[2],z[3]-z[2],z[1],z[4])):
            if not text_cues(code,typ,t,sa,sb,a,b):continue
            scope,h,attach,x,y,confidence=decide_scope(code,t,sa,sb,a,b,current,prev)
            k=h["object_id"] if h else ""
            if (code,k,a,b,scope) in seen:continue
            seen.add((code,k,a,b,scope))
            xx,yy=cut(t,x,y,min(a,h["start"]) if h else a,max(b,h["end"]) if h else b)
            if h and not xx<=h["start"]<h["end"]<=yy:
                h=None;k="";scope="unlocated";attach="anchor_outside_evidence";confidence="low"
            accepted.append(dict(review_id=review["id"],site=review["site"],group=typ,code=code,category=by_code[code][1],
                scope=scope,scope_label=SCOPES[scope],confidence=confidence,object_id=k,object=h["object"] if h else "",
                match_start=a,match_end=b,reason=t[a:b],quote_start=xx,quote_end=yy,quote=t[xx:yy],
                anchor_start=h["start"] if h else "",anchor_end=h["end"] if h else "",
                anchor_surface=t[h["start"]:h["end"]] if h else "",attachment=attach,rule=rule))
        specific={(r["group"],r["scope"],r["object_id"]) for r in accepted if r["code"] not in {"overall_positive","dislike"}}
        for r in accepted:
            if r["code"] in {"overall_positive","dislike"} and (r["group"],r["scope"],r["object_id"]) in specific:
                continue
            if any(x["code"]==r["code"] and x["object_id"]==r["object_id"] and x["scope"]==r["scope"] and
                   x["match_start"]<r["match_end"] and r["match_start"]<x["match_end"] for x in allrows[-15:]):
                continue
            allrows.append(r)
    return allrows

def aggregate(allrows,records,places,patterns):
    revs={x["id"]:x for x in records}
    occ=defaultdict(list)
    map_revs=defaultdict(set)
    for e in allrows:
        occ[e["code"]].append(e)
        if e["scope"]=="local":
            assert e["object_id"] in places
            map_revs[e["code"],e["object_id"]].add(e["review_id"])
    local=[]
    for (c,k),ids in sorted(map_revs.items()):
        p=places[k]
        example=next(e["evidence_id"] for e in occ[c] if e["object_id"]==k)
        local.append(dict(group=next(g for g,cc,t,_ in patterns if cc==c),code=c,object_id=k,object=p["object"],
                          unique_reviews=len(ids),spatial=int(p["geo_type"]!="нет"),geo_type=p["geo_type"],
                          precision=p["precision"],review_ids="|".join(sorted(ids)),example_id=example))
    freq=[]
    for typ,code,title,_ in patterns:
        sets={s:{e["review_id"] for e in occ[code] if e["scope"]==s} for s in SCOPES}
        inc=set().union(*(rs for s,rs in sets.items() if s!="outside"))
        locs=sorted((r for r in local if r["code"]==code),key=lambda x:(-x["unique_reviews"],x["object_id"]))
        geos={r for z in locs if z["spatial"] for r in z["review_ids"].split("|")}
        freq.append(dict(group=typ,code=code,category=title,unique_reviews=len(inc),local_reviews=len(sets["local"]),
                         city_reviews=len(sets["city"]),both_city_local=len(sets["city"]&sets["local"]),
                         unspecified_reviews=len(inc-sets["local"]-sets["city"]),ambiguous_reviews=len(sets["ambiguous"]),
                         outside_reviews=len(sets["outside"]),mapped_reviews=len(geos),mapped_objects=sum(z["spatial"] for z in locs),
                         local_objects=len(locs),top_places="; ".join(f'{z["object"]} ({z["unique_reviews"]})' for z in locs[:5])))
    return sorted(freq,key=lambda r:(r["group"],-r["unique_reviews"],r["code"])),local

def run(source,out):
    tbl=source/"Таблицы"
    registry=rows(tbl/"Реестр_570.csv")
    assert len(registry)==len({r["id"] for r in registry})==570
    texts={r["id"]:r for r in registry}
    places={r["object_id"]:r for r in rows(tbl/"Частоты_M.csv")}
    loc=defaultdict(list)
    for r in rows(tbl/"Все_свидетельства_M.csv"):
        x,y=int(r["start"]),int(r["end"])
        assert texts[r["review_id"]]["text"][x:y]==r["surface"] and r["object_id"] in places
        p=places[r["object_id"]]
        loc[r["review_id"]].append(dict(start=x,end=y,object_id=r["object_id"],object=p["object"],kind=p["kind"]))
    patterns=taxonomy();by_code={c:(g,t) for g,c,t,_ in patterns}
    output=[]
    for i,r in enumerate(registry,1):
        t=r["text"];assert len(t)==int(r["chars"])
        findings=extract(r,loc[r["id"]],patterns,by_code)
        for j,e in enumerate(findings,1):
            e["evidence_id"]=f'{r["id"]}:T{j:03d}'
            assert t[e["match_start"]:e["match_end"]]==e["reason"] and t[e["quote_start"]:e["quote_end"]]==e["quote"]
            assert e["quote_start"]<=e["match_start"]<e["match_end"]<=e["quote_end"]
            if e["scope"]=="local":
                assert t[e["anchor_start"]:e["anchor_end"]]==e["anchor_surface"] and e["object_id"]
                assert e["quote_start"]<=e["anchor_start"]<e["anchor_end"]<=e["quote_end"]
            else:assert not e["object_id"]
        output.extend(findings)
        if i%125==0:print(f"Т4: {i}/570",flush=True)
    freq,local=aggregate(output,registry,places,patterns)
    t=out/"tables";t.mkdir(parents=True,exist_ok=True)
    csv_out(t/"Т4_Все_тематические_свидетельства.csv",output,EVIDENCE_FIELDS)
    for g,name in (("scenario","Туристские_сценарии"),("positive","Положительные_оценки"),("problem","Проблемы_и_неудобства")):
        csv_out(t/(name+".csv"),[r for r in freq if r["group"]==g])
    csv_out(t/"Т4_Темы_по_местам.csv",local)
    coded=defaultdict(set)
    for e in output:
        if e["scope"]!="outside":coded[e["review_id"]].add(e["code"])
    csv_out(t/"Т4_Покрытие_570.csv",[dict(review_id=r["id"],site=r["site"],chars=r["chars"],processed=1,unique_themes=len(coded[r["id"]])) for r in registry])
    csv_out(t/"Т4_Контрольная_выборка.csv",audit_draw(registry))
    chosen={}
    for group in GROUPS:
        candidates=[]
        for r in freq:
            if r["group"]!=group or r["code"] in {"overall_positive","dislike"}:
                continue
            min_object=1 if group=="problem" else 2
            backed=[z for z in local if z["code"]==r["code"] and z["spatial"] and z["unique_reviews"]>=min_object]
            used={rid for z in backed for rid in z["review_ids"].split("|")}
            if len(used)>=4 and len(backed)>=(3 if group=="problem" else 2):
                candidates.append(dict(code=r["code"],category=r["category"],shown_reviews=len(used),
                                       shown_objects=len(backed),mapped_reviews=r["mapped_reviews"],min_per_object=min_object))
        candidates.sort(key=lambda d:(-d["shown_reviews"],-d["shown_objects"],d["code"]))
        chosen[group]=candidates[:3]
    meta=dict(n_reviews=len(registry),n_reviews_coded=len(coded),theme_count=len(patterns),evidence=len(output),
              scopes=dict(Counter(e["scope"] for e in output)),map_categories=chosen,
              review_themes={g:len({e["review_id"] for e in output if e["group"]==g and e["scope"]!="outside"}) for g in GROUPS},
              source_sha256={k:digest(tbl/k) for k in ("Реестр_570.csv","Частоты_M.csv","Все_свидетельства_M.csv")},
              code_sha256={f.name:digest(f) for f in (Path(__file__),HERE/"themes.psv",HERE/"theme_extensions.psv",HERE/"common.py")})
    save(t/"t4_summary.json",meta)
    print(meta,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.out)
