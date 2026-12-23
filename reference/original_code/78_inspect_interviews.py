from pathlib import Path
import zipfile,sys,csv,json
from xml.etree import ElementTree as E
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')
p=Path("C:/Users/Vlada/Desktop/вкр")
ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
for f in [*(p/"ментальные карты").glob("*.docx"),*(p/"интервью Данила").glob("*.docx"),p/"Ментальное картирование.docx"]:
    with zipfile.ZipFile(f) as z:
        b=E.fromstring(z.read("word/document.xml"))
    texts=["".join(x.itertext()) for x in b.findall(".//w:t",ns)]
    para=["".join(x.text or "" for x in a.findall(".//w:t",ns)) for a in b.findall(".//w:p",ns)]
    para=[x for x in para if x.strip()]
    print(f.name,len(para),sum(len(s.split()) for s in para),len(" ".join(para)))
    if f.parent.name=="ментальные карты" or f.name=="полное.docx":
        print("HEAD",str([x[:120] for x in para[:8]]))
        print("TAIL",str([x[-230:] for x in para[-4:]]))
p=Path("C:/Users/Vlada/Documents/Codex/2026-10-01/1-2-gis-qgis-kml-geojson/work/portal_route_recovery_20261027/portal_routes_snapshot.json")
v=json.loads(p.read_text(encoding="utf-8-sig"))
print("PORTAL",v["retrieved_utc"],[(k,type(v[k]).__name__,len(v[k])) for k in ("routes","listings","failures")])
rr=v["routes"][0] if isinstance(v["routes"],list) else next(iter(v["routes"].values()))
print(list(rr))

