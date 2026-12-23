import json
from collections import defaultdict
from pathlib import Path
from openpyxl import load_workbook

b=load_workbook(next(Path('outputs/NIR3_LOCAL_STAGE1_QA').glob('*.xlsx')),read_only=True,data_only=True)
def rows(k): return list(b[k].values)[1:]
places=defaultdict(dict)
for e in rows('04_Опрос_свидетельства'):
    if e[2]=='Нынешние' and e[3]=='Q_AH' and e[8]: places[e[4]][e[8]]=e[9]
for r in rows('14_Ответы_и_статусы'):
    if r[1]=='Нынешние' and r[2]=='Q_AH':
        print(r[3],r[0],str(r[5]).replace('\n',' / '))
        print('  '+ ' | '.join(f'{name} [{pid}]' for pid,name in places[r[3]].items()))
print('GEOS')
ids={e[8] for e in rows('04_Опрос_свидетельства') if e[2]=='Нынешние' and e[3] in ('Q_AG','Q_AW') and e[8]}
for row in rows('20_Геометрии'):
    if row[0] in ids: print(row[0],row[1],row[2],row[3],row[5],row[14])
