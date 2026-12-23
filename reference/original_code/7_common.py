from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import csv
import json
import sqlite3

HERE=Path(__file__).resolve().parent
GROUPS={"scenario":"Туристские сценарии","positive":"Положительные оценки","problem":"Проблемы и неудобства"}
SCOPES={"local":"конкретное место","city":"Казань в целом","unlocated":"место не названо",
        "ambiguous":"привязка неоднозначна","outside":"за пределами Казани"}
AUDIT_CODES={"walk","guided","museum","food","waterfront","architecture","cleanliness","food_quality",
             "affordability","transport_good","crowds","queue","access","prices","traffic"}

def rows(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def csv_out(p,data,columns=None):
    data=list(data)
    keys=columns if columns is not None else list(dict.fromkeys(k for r in data for k in r))
    with Path(p).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,keys,lineterminator="\n")
        w.writeheader();w.writerows(data)

def save(p,x):
    Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

def text_out(p,s):
    Path(p).write_text(s,encoding="utf-8",newline="")

def digest(p):
    h=sha256()
    with Path(p).open("rb") as f:
        while data:=f.read(1024*1024):h.update(data)
    return h.hexdigest()

def ro(p):
    c=sqlite3.connect(Path(p).resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    c.row_factory=sqlite3.Row
    return c

def audit_draw(records):
    bands=[(0,1500),(1500,3800),(3800,7200),(7200,14000)]
    counts={"otzovik":(4,3,1,0),"irecommend":(3,3,2,1),"tourister":(2,3,1,1)}
    out=[]
    for site,bins in counts.items():
        for i,((lo,hi),quota) in enumerate(zip(bands,bins),1):
            pop=[r for r in records if r["site"]==site and lo<=int(r["chars"])<hi]
            pop.sort(key=lambda r:sha256(("NIR3-T4-reference-20261111-v1/"+r["id"]).encode()).digest())
            assert len(pop)>=quota
            for r in pop[:quota]:
                out.append(dict(sample_no=len(out)+1,review_id=r["id"],site=site,length_band=i,
                                population=len(pop),chars=int(r["chars"]),split="development"))
    assert len(out)==24
    used={r["review_id"] for r in out}
    for site,bins in {"otzovik":(3,1),"irecommend":(3,1),"tourister":(1,3)}.items():
        for i,((lo,hi),n) in enumerate(zip(bands,bins),1):
            p=[r for r in records if r["id"] not in used and r["site"]==site and lo<=int(r["chars"])<hi]
            p.sort(key=lambda r:sha256(("NIR3-T4-holdout-v1/"+r["id"]).encode()).digest())
            assert len(p)>=n
            out.extend(dict(sample_no=len(out)+1,review_id=r["id"],site=site,length_band=i,population=len(p),
                            chars=int(r["chars"]),split="holdout") for r in p[:n])
    assert len(out)==36
    return out
