import json, re, sqlite3, sys, zipfile, hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import Counter
from pypdf import PdfReader
from openpyxl import load_workbook
sys.stdout.reconfigure(encoding="utf-8")
root=Path("C:/Users/Vlada/Documents/Codex")
desktop=Path("C:/Users/Vlada/Desktop/вкр")
prev=root/"2026-10-28/x20/work"
edition=prev/"nir3_review_maps/edition_250"
art=root/"2026-10-28/new-chat/outputs"
reports=[desktop/"нир 1/16.01. Романова В. Отчет по НИР-1.pdf",desktop/"НИР-2 готовый.pdf",desktop/"Основная карта – Казань генеральный план.pdf"]
for i,p in enumerate(reports):
    pdf=PdfReader(p)
    print("PDF",p.name,len(pdf.pages))
    if i<2:
        Path(f"work/report{i+1}.txt").write_text("\n\n".join(f"=== PDF {j} ===\n"+pg.extract_text() for j,pg in enumerate(pdf.pages,1)),encoding="utf-8")
files=[next(Path("C:/Users/Vlada/Downloads").glob("2026-11-10 Опрос*.xlsx")), *[desktop/x for x in ("Экскурсии.xlsx","Частота упоминаний туристами объектов.xlsx","топ 10 мест упомянутых туристами в отзывах+сезонность.xlsx","топ мест от глубокого интервью.xlsx")]]
for p in files:
    w=load_workbook(p,read_only=True,data_only=True)
    print("XLSX",p.name)
    for s in w:
        rows=s.iter_rows(values_only=True)
        hdr=next(rows)
        counts=Counter()
        n=0
        dates=[]
        for r in rows:
            if not any(v is not None and str(v).strip() for v in r):continue
            n+=1
            for j,v in enumerate(r):
                if v is not None and str(v).strip():counts[j]+=1
            if hasattr(r[0],"isoformat"):dates.append(r[0].isoformat())
        print(s.title,s.max_row,s.max_column,n,(min(dates),max(dates)) if dates else None,list(enumerate(hdr)),counts)
z=zipfile.ZipFile(art/"Итоговый_корпус_Казань_570.zip")
print("ZIP",z.namelist()[:45])
for n in [n for n in z.namelist() if n.endswith("Отчёт_об_итоговом_корпусе.html")]+[None]:
    html=z.read(n) if n else (art/"Итоговый_корпус_Казань_570.html").read_bytes()
    m=re.search(rb'<script\b[^>]*\bid=["\x27]data["\x27][^>]*>(.*?)</script\s*>',html,re.S)
    print("HTML",n,hashlib.sha256(html).hexdigest(),bool(m))
    if m:
        data=json.loads(m.group(1))
        if isinstance(data,list): data={"records":data}
        print("JSON",type(data),[(k,type(v).__name__,len(v) if hasattr(v,"__len__") else None) for k,v in data.items()])
        for k,v in data.items():
            if isinstance(v,list) and v and isinstance(v[0],dict):print(k,[(k1,type(v1).__name__) for k1,v1 in v[0].items()])
            if isinstance(v,dict):print(k,list(v.keys())[:35])
for p in [*edition.glob("*.qgz"),*(root/"2026-10-28/x20/outputs/НИР-3 Четыре карты Казани").glob("*.qgz"),*(desktop/"ментальные карты").glob("*.qgz")]:
    z=zipfile.ZipFile(p)
    r=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".qgs"))))
    lines=[f"{l.findtext('layername')} | {l.findtext('provider')} | {l.findtext('datasource')}" for l in r.findall("./projectlayers/maplayer")]
    print("PROJECT",p,len(lines))
    Path("work",p.stem+".layers.txt").write_text("\n".join(lines),encoding="utf-8")
    for line in lines:
        if re.search(r"250|границ|boundary",line,re.I): print(line[:400])


