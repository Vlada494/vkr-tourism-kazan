"""Draw a disjoint holdout, export a blind coding packet, and evaluate either reference."""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from common import HERE,rows,save,csv_out,digest,AUDIT_CODES
from context_v2 import domain,FILES
from themes import taxonomy

PICK=AUDIT_CODES|{"scenic","weather","environment","lodging","transit","service_bad"}
PLATFORMS=("irecommend","otzovik","tourister")
BANDS=((0,2400),(2400,4900),(4900,9000),(9000,1000000))
OLD="Т4_Контрольная_выборка.csv"
EVIDENCE="Т4_Все_тематические_свидетельства.csv"

def draw(source,previous,out,scratch):
    old={r["review_id"] for r in rows(previous/"tables"/OLD)}
    assert len(old)==36
    rev=rows(source/"Таблицы/Реестр_570.csv")
    places=rows(source/"Таблицы/Частоты_M.csv")
    ix={r["id"]:r for r in rev}; sample=[]
    for site in PLATFORMS:
        for i,((lo,hi),n) in enumerate(zip(BANDS,(4,1,0,0))):
            pool=[r for r in rev if r["id"] not in old and r["site"]==site and lo<=len(r["text"])<hi]
            pool.sort(key=lambda r:sha256(("NIR3-T4-v2-holdout-20261111/"+r["id"]).encode()).hexdigest())
            assert len(pool)>=n
            for r in pool[:n]:
                sample.append(dict(no=len(sample)+1,review_id=r["id"],site=site,chars=len(r["text"]),
                                   band=i+1,subset="internal_holdout"))
    for site in PLATFORMS:
        n_before=len(sample)
        for i,((lo,hi),n) in enumerate(zip(BANDS,(4,4,2,1))):
            used=old|{x["review_id"] for x in sample}
            pool=[r for r in rev if r["id"] not in used and r["site"]==site and lo<=len(r["text"])<hi]
            pool.sort(key=lambda r:sha256(("NIR3-T4-v2-independent-20261111/"+r["id"]).encode()).hexdigest())
            for r in pool[:n]:
                sample.append(dict(no=len(sample)+1,review_id=r["id"],site=site,chars=len(r["text"]),
                                   band=i+1,subset="independent_only"))
        missing=11-(len(sample)-n_before)
        if missing:
            used=old|{x["review_id"] for x in sample}
            pool=[r for r in rev if r["id"] not in used and r["site"]==site]
            pool.sort(key=lambda r:(-min(len(r["text"]),4900),sha256(("NIR3-T4-v2-replace/"+r["id"]).encode()).hexdigest()))
            for r in pool[:missing]:
                band=next(i+1 for i,(lo,hi) in enumerate(BANDS) if lo<=len(r["text"])<hi)
                sample.append(dict(no=len(sample)+1,review_id=r["id"],site=site,chars=len(r["text"]),
                    band=band,subset="independent_only"))
    assert len({r["review_id"] for r in sample})==48 and not old&{r["review_id"] for r in sample}
    for site in PLATFORMS:
        hold=[r for r in sample if r["site"]==site and r["subset"]=="independent_only"]
        for r in hold[:4]:r["subset"]="internal_final"
    ts=out/"tables";ts.mkdir(parents=True,exist_ok=True)
    csv_out(ts/"Т4_Новая_контрольная_выборка.csv",sample)
    scratch.mkdir(parents=True,exist_ok=True)
    # This packet contains no model predictions and no assistant labels.
    codes=[dict(code=c,category=t,group=g,domain=domain(g,c),in_control=int(c in PICK)) for g,c,t,_ in taxonomy()]
    texts=[]
    for z in sample:
        r=ix[z["review_id"]]
        t=r["text"];start=0;j=1
        while start<len(t):
            end=min(start+820,len(t))
            if end<len(t):
                cut=t.rfind("\n",start+480,end)
                if cut<0:cut=t.rfind(" ",start+480,end)
                if cut>=0:end=cut+1
            texts.append([z["no"],r["id"],r["site"],j,start,t[start:end]])
            start=end;j+=1
        if z["subset"] in {"internal_holdout","internal_final"}:
            (scratch/f"review_{z['no']:02d}.txt").write_text(t,encoding="utf-8",newline="")
    save(scratch/"blind_packet.json",dict(sample=sample,texts=texts,codes=codes,
            places=[[p["object_id"],p["object"],p["category"],p["parent_id"]] for p in places]))
    print("48 texts: 15 development (round 2), 12 final holdout, 21 reserved for independent coding.",flush=True)

def metric(ref,pred):
    tp=len(ref&pred); fp=len(pred-ref); fn=len(ref-pred)
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)

def compare(ref,pred,ids,codes,method,version):
    r=[x for x in ref if x["review_id"] in ids and x["code"] in codes and x["scope"]!="outside"]
    p=[x for x in pred if x["review_id"] in ids and x["code"] in codes and x["scope"]!="outside"]
    cg={c:g for g,c,_,_ in taxonomy()}
    scores=[];errors=[]
    for g in ("all","scenario","positive","problem"):
        for unit in ("category","local_exact","city_exact"):
            def make(rr):
                return {((x["review_id"],x["code"],x["object_id"]) if unit=="local_exact" else
                    (x["review_id"],x["code"])):x for x in rr
                    if (g=="all" or cg[x["code"]]==g) and (unit=="category" or x["scope"]==("local" if unit=="local_exact" else "city"))}
            rr,pp=make(r),make(p)
            scores.append(dict(reference=method,algorithm=version,group=g,unit=unit,n_reviews=len(ids),
                               reference_n=len(rr),predicted_n=len(pp),**metric(set(rr),set(pp))))
            if g=="all":
                for k in sorted(set(rr)|set(pp)):
                    x=rr.get(k,{});y=pp.get(k,{})
                    errors.append(dict(reference=method,algorithm=version,unit=unit,review_id=k[0],
                        code=k[1],object_id=k[2] if len(k)>2 else "",outcome="TP" if x and y else "FN" if x else "FP",
                        gold_quote=x.get("quote",""),pred_quote=y.get("quote",""),pred_object=y.get("object","")))
    return scores,errors

def reference(path,sample,records,places):
    data=[];reviewed=set();seen=set();r=None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):continue
        if line.startswith("@"):
            r=sample[line[1:]];k=r["review_id"]
            assert k not in seen;seen.add(k);reviewed.add(k);continue
        assert r
        c,s,q=line.split("|",2);k=r["review_id"];t=records[k]
        assert c in PICK and q and q in t,(r["no"],line)
        assert s in {"city","?","outside"} or s in places or s.startswith("@"),line
        x=t.index(q)
        data.append(dict(review_id=k,no=r["no"],site=r["site"],code=c,
            scope="unlocated" if s=="?" else s if s in {"city","outside"} else "local",
            object_id="" if s in {"city","?","outside"} else s,quote=q,start=x,end=x+len(q)))
    return data,reviewed

def evaluate(source,previous,out,internal,final=None,external=None,complete=None):
    ts=out/"tables";old=previous/"tables"
    s={r["no"]:r for r in rows(ts/"Т4_Новая_контрольная_выборка.csv")}
    records={r["id"]:r["text"] for r in rows(source/"Таблицы/Реестр_570.csv")}
    places={p["object_id"]:p for p in rows(source/"Таблицы/Частоты_M.csv")}
    prior=[x for x in rows(old/"Т4_Контрольная_разметка.csv") if x["split"]=="holdout"]
    oldids={x["review_id"] for x in rows(old/OLD) if x["split"]=="holdout"}
    a,b=reference(internal,s,records,places)
    assert b=={x["review_id"] for x in s.values() if x["subset"]=="internal_holdout"}
    csv_out(ts/"Т4_Контрольная_разметка_ассистента.csv",a)
    bch=[(prior,oldids,AUDIT_CODES,"previous_holdout_now_development"),(a,b,PICK,"round2_now_development")]
    c=[];d=set()
    if final:
        c,d=reference(final,s,records,places)
        assert d=={x["review_id"] for x in s.values() if x["subset"]=="internal_final"}
        bch.append((c,d,PICK,"untuned_final_holdout_assistant"))
        csv_out(ts/"Т4_Финальная_разметка_ассистента.csv",c)
    if external:
        data=rows(external)
        reviewed={x["review_id"] for x in rows(complete) if x["completed"].strip().casefold() in {"1","да","yes"}}
        assert reviewed and reviewed<={x["review_id"] for x in s.values()}
        for e in data:
            if not e["review_id"]:continue
            assert e["review_id"] in reviewed and e["code"] in PICK and e["scope"] in {"city","unlocated","local","outside"}
            assert e["quote"] and e["quote"] in records[e["review_id"]]
            assert (e["object_id"] in places or e["object_id"].startswith("@")) if e["scope"]=="local" else not e["object_id"]
        bch.append(([x for x in data if x["review_id"]],reviewed,PICK,"external_coder_supplied"))
    algs={"v1":rows(old/EVIDENCE),"v2":rows(ts/EVIDENCE)}
    scores=[];errors=[]
    for ref,ids,codes,method in bch:
        for v,p in algs.items():
            q,e=compare(ref,p,ids,codes,method,v);scores+=q;errors+=e
    csv_out(ts/"Т4_Метрики_v1_v2.csv",scores)
    csv_out(ts/"Т4_Ошибки_контроля_v1_v2.csv",errors)
    save(ts/"Т4_Протокол_проверки.json",dict(codes=sorted(PICK),old_reused=12,round2_development=len(b),final_assistant=len(d),independent=None if not external else len(reviewed),
        reference_sha=digest(internal),metrics=[s for s in scores if s["group"]=="all"]))
    for x in scores:
        if x["group"]=="all":print(x,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["draw","score"])
    for k in ("source","previous","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("scratch","internal","final","external","complete"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.action=="draw":draw(a.source,a.previous,a.out,a.scratch)
    else:evaluate(a.source,a.previous,a.out,a.internal,a.final,a.external,a.complete)
