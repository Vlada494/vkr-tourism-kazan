import sys, json, re, zipfile, sqlite3, io, hashlib
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
from xml.etree import ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
d=Path("D:/ИТМО/НИР-3")
desk=Path("C:/Users/Vlada/Desktop/вкр")
p=next(d.glob("QGIS/*.qgz"))
with zipfile.ZipFile(p) as z:
    print("PROJECT",p,p.stat().st_size)
    for i in z.infolist():
        if not i.filename.endswith(".qgs"):print("ZIP",i.filename,i.file_size)
    r=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".qgs"))))
    ls=r.findall("./projectlayers/maplayer")
    print("LAYERS",len(ls),len(r.findall("./Layouts/Layout")))
    for l in ls:
        src=l.findtext("datasource")
        if not src.startswith("attachment:") and l.findtext("provider")!="wms":print("external",l.findtext("layername"),src)
    srcs=sorted(set(l.findtext("datasource").split("|")[0].removeprefix("attachment:") for l in ls if l.findtext("datasource").startswith("attachment:")))
    for n in srcs:
        if n not in z.namelist():print("MISSING",n);continue
        if not n.endswith(".gpkg"):continue
        c=sqlite3.connect(":memory:")
        c.deserialize(z.read(n))
        print("GPKG",n)
        for table,dt,crs in c.execute("select table_name,data_type,srs_id from gpkg_contents"):
            if re.search(r'hex|layout|boundary|context|registry|catalog|coded|mention|lines|stops|raw|heritage|walking|barrier|method|review|survey|interview|mental|commercial|official|service', table):
                cols=[x[1] for x in c.execute('pragma table_info("'+table+'")')]
                count=c.execute('select count(*) from "'+table+'"').fetchone()[0]
                print(table,dt,crs,count,','.join(cols[:19]))
p=next(d.rglob("Отчёт_об_итоговом_корпусе.html"))
raw=p.read_bytes()
ls=json.loads(re.search(rb'<script\b[^>]*\bid="data"[^>]*>(.*?)</script\s*>',raw,re.S).group(1))
print("CORPUS",hashlib.sha256(raw).hexdigest(),Counter(a["status"] for a in ls),Counter(a["code"] for a in ls),Counter(a["site"] for a in ls))
print("CORPUS DATES",Counter((a['status'],a['site']) for a in ls),sorted(set(a['publication_date'] for a in ls))[:12], sorted(set(a['publication_date'] for a in ls))[-7:])
for p in (next(Path("C:/Users/Vlada/Downloads").glob("2026-11-10 Опрос*.xlsx")),next(d.glob("2026-10-27 Опрос*.xlsx"))):
    with open(p,'rb') as fp:
        rows=list(load_workbook(fp,read_only=True,data_only=True).worksheets[0].values)
    print("SURVEY",p.name,len(rows)-1,len(set(r[0] for r in rows[1:])), sorted(str(r[2]) for r in rows[1:])[:3],sorted(str(r[2]) for r in rows[1:])[-3:],Counter(r[4] for r in rows[1:]))
    print("SURVEY EX", str(rows[1][1]),str(rows[1][2]),str(rows[1][3]),type(rows[1][2]),[(k,Counter(str(r[k]) for r in rows[1:])) for k in (8,9,19)])
    if "11-10" in p.name:new={r[0]:r for r in rows[1:]}
    else:
        old={r[0]:r for r in rows[1:]}; common=old.keys()&new.keys()
        print("SURVEY OVERLAP",len(common),len(old.keys()-new.keys()),len(new.keys()-old.keys()),sum(old[k]==new[k] for k in common), Counter(i for k in common for i,(a,b) in enumerate(zip(old[k],new[k])) if a!=b))
for p in sorted((desk/"ментальные карты").glob("*.qgz")):
    with zipfile.ZipFile(p) as z:
        print("MENTAL ZIP",p,z.namelist())

