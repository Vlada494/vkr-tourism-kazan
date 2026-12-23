from pathlib import Path
from collections import defaultdict,Counter
from openpyxl import load_workbook
from hashlib import sha256

b=load_workbook(next(Path('outputs/NIR3_LOCAL_STAGE1_QA').glob('*.xlsx')),read_only=True,data_only=True)
def rows(k): return list(b[k].values)[1:]
s=next(r for r in rows('01_Источники') if r[0]=='S01')
raw=load_workbook(s[3],read_only=True,data_only=True).worksheets[0]
print(raw.title,sha256(Path(s[3]).read_bytes()).hexdigest()==s[5])
ev=defaultdict(dict)
for e in rows('04_Опрос_свидетельства'):
    if e[2]=='Нынешние' and e[3] in ('Q_AG','Q_AW') and e[8]:
        ev[e[4]][e[8]]=e[9]
for r in rows('14_Ответы_и_статусы'):
    if r[1]!='Нынешние' or r[2] not in ('Q_AG','Q_AW') or r[4]!='Содержательно': continue
    text=' '.join(str(r[5]).split())
    print(f'{r[3]} {r[0]} {text}')
    print('  '+ ' | '.join(f'{name} [{pid}]' for pid,name in ev[r[3]].items()))
print('QUALITIES')
for r in rows('14_Ответы_и_статусы'):
    if r[1]=='Нынешние' and r[2]=='Q_AV' and r[4]=='Содержательно': print(r)
print('ROLES')
for r in rows('28_Роли_реплик'): print(r)
