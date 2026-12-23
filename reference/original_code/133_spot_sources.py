from pathlib import Path
from openpyxl import load_workbook
import csv,json
b=Path('C:/Users/Vlada/Documents/Codex')
q=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы'))
with (q/'12_Л4_Свидетельства_AG_AW.csv').open(encoding='utf-8-sig',newline='') as f:
 r=csv.DictReader(f,delimiter=';')
 print(r.fieldnames)
 for row in r:
  c=next((x for x in row.values() if x in ['AG33','AW33','AG41','AW68','AW58','AG20','AG61','AG67','AW67','AW72']),None)
  if c:
   print(c,[x for x in row.values() if x and any(t in x.casefold() for t in ['хлебозав','побед','трафик','экскурс','слишком часто','баумана','переезд','обход']) and len(x)<150][:5])
f=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_4/*Свод*.xlsx'))
d=load_workbook(f,read_only=True,data_only=True)
needles=['посидеть, попить кофе','не пользуюсь вообще','Кремлёвская набережная','Ривьера','аллея около Кремля','парк между дамбами']
for n in needles:
 print(n,any(n.casefold() in str(row).casefold() for row in d['Интервью'].values))
for s in ['services/service_stats.json','transport/transport_stats.json']:
 p=b/'2026-10-28/x20/work/nir3_review_maps'/s
 j=json.loads(p.read_text(encoding='utf-8'))
 print(s,str(j)[:1450])
