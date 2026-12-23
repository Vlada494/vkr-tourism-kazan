import sys,json,re,zipfile,sqlite3,csv,hashlib,tempfile
from pathlib import Path
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')
d=Path("D:/ИТМО/НИР-3")
base=Path("C:/Users/Vlada/Documents/Codex/2026-10-01/1-2-gis-qgis-kml-geojson/outputs")
official=base/"Казань_официальные_объекты_ИТОГ_20261027"
for p in [official/"01_Уникальные_объекты_официального_предложения.csv",official/"02_Все_включения_объектов_в_маршруты.csv",official/"03_Объекты_вне_Казани.csv",official/"04_Координаты_требующие_уточнения.csv",base/"Сверка_исходных_маршрутов_НИР2_20261027/08_Геофайлы_и_версии.csv"]:
    with p.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f,delimiter=","))
    print("OFFICIAL",p.name,len(rows),list(rows[0]) if rows else [],{k:Counter(a[k] for a in rows).most_common(6) for k in (rows[0] if rows else {}) if re.search('status|precision|source|scope|coord|kind',k,re.I) and not re.search('coord.*[xy]|url|path|source_record|note|coordinate',k,re.I)})
    if p.name.startswith("02_"): print("EX",str(rows[0])[:2000])
    if p.name.startswith("08_"): print("EX FILES",[(r.get('path'),str(r)[:270]) for r in rows[:12]])
h=next(d.rglob("Отчёт_об_итоговом_корпусе.html"))
data=json.loads(re.search(rb'<script\b[^>]*\bid="data"[^>]*>(.*?)</script\s*>',h.read_bytes(),re.S).group(1))
by={a["id"]:a for a in data}
ok={a["id"]:a for a in data if a["status"]=="included"}
print("INC DATES",min(a["publication_date"] for a in ok.values()),max(a["publication_date"] for a in ok.values()),sum(bool(a["text"].strip()) for a in data))
with zipfile.ZipFile(next(d.glob("QGIS/*.qgz"))) as z:
    for n in z.namelist():
        if not n.endswith(".gpkg"):continue
        db=Path("work")/n; db.write_bytes(z.read(n))
        conn=sqlite3.connect(db.resolve().as_uri()+"?immutable=1", uri=True)
        def q(s):return conn.execute(s).fetchall()
        tables=[x[0] for x in q("select table_name from gpkg_contents")]
        print("GPKG",n,[(t,q(f'select count(*) from "{t}"')[0][0]) for t in tables if not re.search(r'__|positive|framework_',t)])
        if "review_spatial_link" in tables:
            links=q('select review_id,place_key,hex_id,geo_kind,url from review_spatial_link')
            ids={v[0] for v in links}
            print("LINK",len(ids),len(ids-ok.keys()),len(ok.keys()-ids),sum((a[0] in ok and a[4]!=ok[a[0]]["url"]) for a in links),len(set((x[0],x[1]) for x in links)))
            print("LINK KINDS",Counter((a[3],bool(a[2])) for a in links))
            print("REG",q('select geo_kind,count(*) from review_spatial_registry group by geo_kind'))
        if "local_coded_evidence" in tables:
            print("LOCAL",q("select source_type, count(*), count(distinct case_id) from local_coded_evidence group by source_type"))
            for t in ("local_survey_hex","local_interview_hex","local_mental_map_hex"):
                print(t,q(f"select count(*),min(hex_id),max(hex_id) from {t}"))
            print("MENTAL",q("select source_type, geo_status,count(*) from local_coded_evidence group by source_type,geo_status"))
        for t in tables:
            if t in ("barrier_method","walk_method","transport_method","service_method","heritage_method"):
                print("METHOD",t,str(q(f'select * from {t}'))[:3300])




