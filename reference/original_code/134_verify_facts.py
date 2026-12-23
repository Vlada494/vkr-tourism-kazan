from pathlib import Path
import csv,json,sqlite3,collections,re
from openpyxl import load_workbook
b=Path('C:/Users/Vlada/Documents/Codex')
q=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы'))
def read(pattern):
 with next(q.glob(pattern)).open(encoding='utf-8-sig',newline='') as f:
  return list(csv.DictReader(f,delimiter=';'))
r=[x for x in read('04_*') if x['Панель']=='L1']
triples={(x['ID анкеты'],x['ID места'],x['Вопрос']) for x in r}
pairs=collections.Counter((a,m) for a,m,question in triples)
print('Л1',len(r),len(triples),len(pairs),collections.Counter(pairs.values()))
for x in read('01_*'):
 if x['Название'] in ['Казанский Кремль','Улица Баумана','Парк «Чёрное озеро»','Набережная Кабана','Кремлёвская набережная','ТЦ KazanMall','Парк Горького','Храм всех религий','Голубые озёра','Горкинско-Ометьевский лес','Лядской сад','Русско-Немецкая Швейцария','Старо-Татарская слобода'] or (x['Панель']=='BB' and int(x['Участники'])>=3):print(*(x[k] for k in ['Панель','Название','Участники','Отображение Л2.2']),sep=' | ')
s=load_workbook(next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_4/Л2.4_Свод*.xlsx')),read_only=True,data_only=True)
for ws in ['Места','Пересечения']:
 rows=list(s[ws].values)
 print(ws,len([r for r in rows[4:] if r[0]]), rows[3])
 for row in rows[4:]:
  if ws=='Места' and isinstance(row[1],str) and row[1] in ['Улица Баумана','Казанский Кремль','Старо-Татарская слобода','Голубые озёра']:print(row[:10])
  if ws=='Пересечения' and isinstance(row[1],str) and row[1] in ['Улица Баумана','Казанский Кремль','Кремлёвская набережная','Набережная Кабана','Парк «Чёрное озеро»'] and row[3] and row[3]>0:print(row[:7])
p=b/'2026-10-28/x20/work'
dirs=[p/'nir3_review_maps/walking',p/'nir3_tourism_potential']
tables=[]
for d in dirs:
 f=d/'kazan_walk_250m.gpkg'
 with sqlite3.connect(f.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
  tables.append(db.execute('SELECT origin_id,hex_id,walk_min,time_class FROM walk_origin_hex ORDER BY origin_id,hex_id').fetchall())
print('Same orientation values',tables[0]==tables[1])
