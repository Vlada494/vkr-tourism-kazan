"""Record mutually exclusive exclusion reasons at review and review–object levels."""
from pathlib import Path
from collections import defaultdict,Counter
import argparse
from common import HERE,rows,csv_out,save,read
from context_v2 import FILES

FIXED={"scenario":("walk","museum","waterfront"),"positive":("architecture","scenic","affordability"),
       "problem":("crowds","access")}
PREFERRED=("порог отображения","слабая привязка","нет геометрии","условная геометрия",
           "категория вне карт","исключено после сверки","перепривязка при сверке",
           "акватория не является прогулочным местом","контур берега не является прогулочной осью",
           "не подтверждено наблюдение с благоустроенной набережной")
REVIEW_PROBLEMS={"crowds","access"}
WATER_BODIES={"volga","kazanka","kaban","sredniy_kaban","upper_kaban"}
VALID_SHORE_AXES={"kremlin_bank"}

def is_conditional(p):
    return "условн" in p["precision"].casefold()

def run(source,previous,out,draft=False):
    t=out/"tables";p=previous/"tables"
    es=rows(t/"Т4_Все_тематические_свидетельства.csv")
    places={x["object_id"]:x for x in rows(source/"Таблицы/Частоты_M.csv")}
    text={r["id"]:r["text"] for r in rows(source/"Таблицы/Реестр_570.csv")}
    candidates=[r for r in es if r["scope"]=="local" and r["code"] in REVIEW_PROBLEMS]
    if draft:
        cols=("evidence_id","code","review_id","object","object_id","quote","anchor_surface","attachment","confidence")
        csv_out(t/"Т4_Кандидаты_карты_проблем.csv",[{k:r[k] for k in cols} for r in candidates],cols)
        return
    judge={}
    for line in (HERE/"problem_v2.psv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):continue
        eid,status,note=line.split("|",2)
        assert eid not in judge and status in {"reviewed","excluded"} and note
        judge[eid]=(status,note)
    assert set(judge)=={r["evidence_id"] for r in candidates},set(judge)^{r["evidence_id"] for r in candidates}
    examples={}
    for line in (HERE/"cartographic_spotcheck.psv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            eid,state,note=line.split("|",2)
            assert eid not in examples and state in {"excluded","verified"}
            examples[eid]=(state,note)
    assert set(examples)<={r["evidence_id"] for r in es if r["scope"]=="local"}
    screened={}
    audited=[]
    eligible=defaultdict(list)
    by_id={e["evidence_id"]:e for e in es}
    shore_audit=[]
    for line in (HERE/"shore_review.psv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):continue
        eid,k,anchor,cue,state,note=line.split("|",5)
        e=by_id[eid]
        assert e["code"]=="scenic"
        t0=text[e["review_id"]]
        p0=int(e["match_start"]);left=max(0,p0-800);right=p0+400
        cue_pos=t0.find(cue,left,right)
        assert cue_pos>=0 and t0.find(cue,cue_pos+1,right)<0
        anchor_pos=t0.rfind(anchor,left,cue_pos+len(cue))
        assert anchor_pos>=0
        q0,q1=min(anchor_pos,cue_pos),max(anchor_pos+len(anchor),cue_pos+len(cue))
        assert q1-q0<=800
        if state=="mapped":
            assert k in VALID_SHORE_AXES and places[k]["geo_type"]=="линия"
            eligible["scenic",k].append({**e,"object_id":k,"object":places[k]["object"],
                "anchor_surface":anchor,"quote":t0[q0:q1],"quote_start":q0,"quote_end":q1})
        else:assert state=="no_geometry" and k not in VALID_SHORE_AXES
        shore_audit.append(dict(evidence_id=eid,review_id=e["review_id"],previous_scope=e["scope"],
            previous_object_id=e["object_id"],observation_place_id=k,observation_place=places[k]["object"],
            status=state,decision=note,quote_start=q0,quote_end=q1,quote=t0[q0:q1]))
    csv_out(t/"Т4_Сверка_береговых_привязок.csv",shore_audit)
    for e in es:
        if e["scope"]!="local":continue
        g,c,k,i=e["group"],e["code"],e["object_id"],e["evidence_id"]
        verdict,note=judge.get(i,("automatic",""))
        if i in judge:
            audited.append(dict(evidence_id=i,review_id=e["review_id"],code=c,status=verdict,object_id=k,
                 object=e["object"],decision=note,quote_start=e["quote_start"],quote_end=e["quote_end"],quote=e["quote"]))
        if c not in FIXED[g]:reason="категория вне карт"
        elif c in {"walk","waterfront","scenic"} and (k in WATER_BODIES or places[k]["kind"]=="water"):
            reason="акватория не является прогулочным местом"
        elif c in {"walk","waterfront","scenic"} and k=="kaban_bank":
            reason="контур берега не является прогулочной осью"
        elif c=="scenic":reason="не подтверждено наблюдение с благоустроенной набережной"
        elif c=="waterfront" and k not in VALID_SHORE_AXES:reason="контур берега не является прогулочной осью"
        elif places[k]["geo_type"]=="нет":reason="нет геометрии"
        elif is_conditional(places[k]):reason="условная геометрия"
        elif verdict=="excluded":reason="исключено после сверки"
        elif examples.get(i,("",""))[0]=="excluded":reason="исключено после сверки"
        elif verdict=="automatic" and (e["confidence"]!="high" or e["attachment"] not in {"explicit_relation","typed_coreference"}):reason="слабая привязка"
        else:
            reason="на карте"
            eligible[c,k].append(e)
        screened[i]=reason
    points=[];proofs=[];meta=[]
    for g,cats in FIXED.items():
        for c in cats:
            ids=set();n=0;title=""
            threshold=1 if g=="problem" else 2
            for (cc,k),ee in sorted(eligible.items()):
                if cc!=c:continue
                ir={r["review_id"] for r in ee}
                if len(ir)<threshold:
                    for r in ee:screened[r["evidence_id"]]="порог отображения"
                    continue
                ids|=ir;n+=1
                title=ee[0]["category"];p0=places[k]
                status="reviewed" if g=="problem" or c=="scenic" else "automatic_strong"
                points.append(dict(group=g,code=c,category=title,object_id=k,object=p0["object"],n=len(ir),
                    geo_type=p0["geo_type"],precision=p0["precision"],status=status,
                    evidence_ids="|".join(r["evidence_id"] for r in ee),review_ids="|".join(sorted(ir))))
                for r in ee:
                    proofs.append(dict(evidence_id=r["evidence_id"],review_id=r["review_id"],group=g,code=c,category=title,
                      object_id=k,object=p0["object"],geo_type=p0["geo_type"],precision=p0["precision"],status=status,
                      confidence="reviewed" if c=="scenic" else r["confidence"],anchor=r["anchor_surface"],quote_start=r["quote_start"],quote_end=r["quote_end"],
                      quote=r["quote"]))
            if n:meta.append(dict(group=g,code=c,category=title,shown_reviews=len(ids),shown_objects=n,min_per_object=threshold))
    assert len(meta)==sum(len(c) for c in FIXED.values()),meta
    csv_out(t/"Т4_Объекты_на_картах.csv",points)
    csv_out(t/"Т4_Свидетельства_на_картах.csv",proofs)
    csv_out(t/"Т4_Проверка_привязок_на_карте_проблем.csv",audited)
    csv_out(t/"Т4_Проверенные_примеры.csv",[dict(evidence_id=r["evidence_id"],review_id=r["review_id"],
        code=r["code"],object_id=r["object_id"],object=r["object"],status=examples[r["evidence_id"]][0],
        explanation=examples[r["evidence_id"]][1],display=screened[r["evidence_id"]],quote=r["quote"])
        for r in es if r["evidence_id"] in examples])
    save(t/"t4_maps.json",meta)
    assert all(text[e["review_id"]][int(e["quote_start"]):int(e["quote_end"])]==e["quote"] for e in proofs)
    # The diagram counts distinct reviews. A review can have omitted triples and still appear on the map.
    def tally(version,ev,mp,all_freq,mr,decision):
        groups=defaultdict(list)
        shown=defaultdict(set)
        exact={(r["code"],r["review_id"],r["object_id"]) for r in mp}
        for r in mp:shown[r["code"]].add(r["review_id"])
        for r in ev:
            if r["scope"]=="local":groups[r["code"],r["review_id"],r["object_id"]].append(r)
        outcomes={}
        for key,ee in groups.items():
            c,r,k=key
            status="на карте" if key in exact else ""
            counts=sorted({decision(e,c,k,key) for e in ee},key=lambda x:PREFERRED.index(x) if x in PREFERRED else 999)
            if not status:
                choices=[x for x in counts if x!="на карте"]
                status=choices[0] if choices else "перепривязка при сверке"
            outcomes[key]=(status,ee,counts)
        sr=[];dr=[];tr=[];dc=defaultdict(list)
        for (c,r,k),(s,ee,detail) in outcomes.items():
            dc[c,r].append(s)
            tr.append(dict(version=version,code=c,review_id=r,object_id=k,object=places[k]["object"],outcome=s,
                all_evidence_reasons="; ".join(detail),evidence_ids="|".join(e["evidence_id"] for e in ee)))
        for c,r,k in sorted(exact-set(outcomes)):
            ee=[z for z in mp if (z["code"],z["review_id"],z["object_id"])==(c,r,k)]
            tr.append(dict(version=version,code=c,review_id=r,object_id=k,object=places[k]["object"],
                outcome="добавлено при сверке",all_evidence_reasons="уточнено место наблюдения",
                evidence_ids="|".join(e["evidence_id"] for e in ee)))
        for f in all_freq:
            c=f["code"];auto={r for cc,r in dc if cc==c};mapids=shown[c]
            by_reason=Counter()
            for r in sorted(auto|mapids):
                ss=dc.get((c,r),[])
                if r in mapids:
                    s="на карте" if r in auto else "добавлено при сверке"
                else:
                    s=next((x for x in PREFERRED if x in ss),"перепривязка при сверке")
                    by_reason[s]+=1
                dr.append(dict(version=version,code=c,review_id=r,local=int(r in auto),mapped=int(r in mapids),
                    outcome=s,other_reasons="; ".join(sorted(set(ss)-{s}))))
            assert len(auto)==int(f["local_reviews"])
            assert len(auto-mapids)==sum(by_reason.values())
            sr.append(dict(version=version,group=f["group"],code=c,category=f["category"],local_reviews=len(auto),
                shown_reviews=len(mapids),shown_from_local=len(auto&mapids),excluded=len(auto-mapids),
                added_on_map=len(mapids-auto),**{k:by_reason[k] for k in PREFERRED}))
        return sr,dr,tr
    def freq(root):
        return [r for name in FILES.values() for r in rows(root/(name+".csv"))]
    old=rows(p/"Т4_Все_тематические_свидетельства.csv")
    oldmp=rows(p/"Т4_Свидетельства_на_картах.csv")
    oldmeta={r["code"]:r for r in read(p/"t4_maps.json")}
    oldrev={r["evidence_id"]:r for r in rows(p/"Т4_Проверка_привязок_на_карте_проблем.csv")}
    oldloc={(r["code"],r["object_id"]):int(r["unique_reviews"]) for r in rows(p/"Т4_Темы_по_местам.csv")}
    def old_dec(e,c,k,key):
        if c not in oldmeta:return "категория вне карт"
        qa=oldrev.get(e["evidence_id"],{})
        if qa.get("status")=="excluded":return "исключено после сверки"
        if qa.get("status")=="corrected":return "перепривязка при сверке"
        if places[k]["geo_type"]=="нет":return "нет геометрии"
        if oldloc[c,k]<int(oldmeta[c]["min_per_object"]):return "порог отображения"
        return "на карте"
    a,b,c=tally("v1",old,oldmp,freq(p),oldmeta,old_dec)
    d,e,f=tally("v2",es,proofs,freq(t),meta,lambda e,*_:screened[e["evidence_id"]])
    csv_out(t/"Т4_Сверка_диаграмм_и_карт.csv",a+d)
    csv_out(t/"Т4_Сверка_по_отзывам.csv",b+e)
    csv_out(t/"Т4_Сверка_по_местам.csv",c+f)
    prevcat={r["code"]:r for r in freq(p)}
    delta=[]
    for z in freq(t):
        old=prevcat[z["code"]]
        delta.append(dict(code=z["code"],category=z["category"],domain=z["domain"],group=z["group"],
            **{f"{k}_{v}":int(q[k]) for k in ("unique_reviews","local_reviews","city_reviews") for v,q in (("v1",old),("v2",z))}))
    csv_out(t/"Т4_Частоты_v1_v2.csv",delta)
    print(meta,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source","previous","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--draft",action="store_true")
    a=p.parse_args();run(a.source,a.previous,a.out,a.draft)
