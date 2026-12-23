from pathlib import Path
import json,re
from docx import Document
from openpyxl import load_workbook
from urllib.parse import unquote
from collections import Counter
import csv,hashlib
b=Path('C:/Users/Vlada/Documents/Codex')
q=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы'))
qa=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE1_QA/*QA.xlsx'))
wb=load_workbook(qa,read_only=True,data_only=True)
u=[r for r in wb['02_Участники'].values if r[3]=='Нынешние']
print(len(u), min(r[6] for r in u),max(r[6] for r in u),*[Counter(r[i] for r in u) for i in (9,10)],sum(r[8]=='Живу в Казани с рождения' for r in u))
for r in wb['03_Вопросы'].values:
 if r[0] in ['Q_H','Q_AE','Q_AH','Q_AI','Q_AG','Q_AW','Q_AX','Q_AY','Q_BA','Q_BB','Q_BC','Q_BO','Q_BP']:print(*r[:3],sep=' | ')
for r in wb['18_Знаменатели'].values:
 if r[0]=='Нынешние' and r[1] in ['Q_AG','Q_AW','Q_AX','Q_AY','Q_BB','Q_BC','Q_AI','Q_BP']:print(r[:9])
for c in ['01_Значения.csv','04_Трассировка_свидетельств.csv','07_Л3_Варианты_ответов.csv','14_Л4_Ценимые_качества.csv','19_Л1_Л2_Упоминания_районов.csv']:
 with (q/c).open(encoding='utf-8-sig',newline='') as s:
  reader=csv.reader(s); print(c,next(reader))
  for i in range(2):print([x[:90] for x in next(reader)])
for f in b.glob('2026-10-28/x20/work/*/kazan_walk_250m.gpkg'):
 print(f.parent.name,hashlib.sha256(f.read_bytes()).hexdigest())
pravo=next(b.glob('2026-10-28/x20/work/*/heritage/pravo_749.html')).read_text(encoding='utf-8')
print([x for x in re.findall(r'(?:href|data-url)="([^"]+)"',pravo) if 'npa' in x][:15])
