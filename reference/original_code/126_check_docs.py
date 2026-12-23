from pathlib import Path
from openpyxl import load_workbook
from docx import Document
from urllib.parse import unquote
from collections import Counter
from zipfile import ZipFile
import re, hashlib
b=Path('C:/Users/Vlada/Documents/Codex')
src=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_4/*Свод*.xlsx'))
w=load_workbook(src,read_only=True,data_only=True)
for r in w['Пересечения'].values:
 if r[0] in ['Улица Баумана','Казанский Кремль','Кремлёвская набережная','Набережная Кабана','Парк «Чёрное озеро»'] and r[2]:print(r[:3])
s=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE1_QA/*QA.xlsx'))
for r in load_workbook(s,read_only=True,data_only=True)['01_Источники'].values:
 if r[0] in ['S01','S02','S03','S04','S05','S06']: print(r[:2])
for f in Path('outputs/NIR3_TEXT_REVIEW').glob('*.docx'):
 print(f.name)
 with ZipFile(f) as z: assert z.testzip() is None
 d=Document(f)
 print('shapes',len(d.inline_shapes),'tables',len(d.tables),'sections',[(s.page_width.mm,s.page_height.mm) for s in d.sections])
 for rel in d.part.rels.values():
  if rel.is_external and rel.target_ref.startswith('file:///'):assert Path(unquote(rel.target_ref[8:])).is_file(),rel.target_ref
