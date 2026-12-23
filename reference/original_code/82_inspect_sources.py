import hashlib
import json
import re
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

home = Path(r"C:\Users\Vlada")
desk = home / "Desktop" / "вкр"
maps = desk / "ментальные карты"
work = Path(__file__).parent
survey = next((home / "Downloads").glob("2026-11-10 Опрос жителей Казани*.xlsx"))
book = load_workbook(survey, read_only=True, data_only=True)
print([(s.title,s.max_row,s.max_column) for s in book])
ws = book.active
rows = list(ws.values)
(work / "survey.json").write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")
for c in ws[1]:
    options = sorted({str(r[c.column-1]) for r in rows[1:] if r[c.column-1] is not None})
    print(c.coordinate, c.value, len(options), options if 0 < len(options) < 10 else "")
for ident, p in {
    "notes": desk / "Ментальное картирование.docx",
    "irina": maps / "Ирина.docx",
    "vladimir": maps / "Владимир.docx",
    "alena": maps / "Алена инт.docx",
    "alina": maps / "Алина.mp3.docx",
    "combined": home / "Documents" / "Интервью целиком.docx",
}.items():
    d = Document(p)
    paras = [para.text for para in d.paragraphs]
    (work / f"{ident}.txt").write_text("\n".join(f"P{i:03} {v}" for i,v in enumerate(paras,1)), "utf-8")
    print(ident, len(paras), len(d.tables), len(d.inline_shapes), p)
for p in (home/"Documents"/"НИР-2 готовый.pdf", desk/"НИР-2"/"НИР-2 готовый.pdf",desk/"НИР-2"/"готово"/"Романова_В_Отчет_по_НИР_2.pdf", desk/"нир 1"/"16.01. Романова В. Отчет по НИР-1.pdf"):
    d=PdfReader(p)
    ps=[x.extract_text() or "" for x in d.pages]
    print(p, len(ps), [(i+1, len(d.pages[i].images), x.strip()[-125:].replace("\n"," ")) for i,x in enumerate(ps) if 99 <= i <= 111])
    (work / (("doc_" if p.parent.name=="Documents" else "desk_") + p.stem + ".txt")).write_text("\n".join(f"PAGE {i}\n{x}" for i,x in enumerate(ps,1)), "utf-8")
for p in sorted(maps.iterdir()):
    if p.suffix.lower() in (".png",".jpg"):
        with Image.open(p) as im:
            print(p.name, im.format, im.size, hashlib.sha256(p.read_bytes()).hexdigest()[:12])
