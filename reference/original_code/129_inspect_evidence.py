from pathlib import Path
from openpyxl import load_workbook
from PIL import Image
from docx import Document
from io import BytesIO
import json
b=Path('C:/Users/Vlada/Documents/Codex')
for k in ('Л1_Локальные_данные_QA.xlsx','Л2.4_Свод_и_пересечения.xlsx','Пространственные_показатели_4.3.xlsx'):
 f=next(b.glob('2026-11-*/*/outputs/*/'+k))
 w=load_workbook(f,read_only=True,data_only=True)
 print(f.name)
 for s in w:
  rows=s.values
  print(s.title, s.max_row, next(rows))
  if s.title in ['Контроль','18_Знаменатели','Легенда','Охват','Ресурсы','Источники','Сетка','Пешеходы','Сервисы','Правовые контуры','Транспорт']:
   for row in list(rows)[:80]: print(row)
p=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_4/*уточнённый.docx'))
d=Document(p)
for im in d.inline_shapes:
 print('Embedded size', im.width.mm, im.height.mm,Image.open(BytesIO(d.part.related_parts[im._inline.graphic.graphicData.pic.blipFill.blip.embed].blob)).size)
print('Sections',[(s.orientation,s.page_width.mm,s.page_height.mm) for s in d.sections])
for f in next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы')).glob('*Контроль*json'):
 j=json.loads(f.read_text(encoding='utf-8-sig'))
 print(f.name,[*j])
 for k in j:
  if k not in ('coverage_l4','coverage_l3','checks','counts'): continue
  print(k,str(j[k])[:1800])
