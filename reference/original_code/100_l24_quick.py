import csv
from collections import defaultdict,Counter
from itertools import combinations
from pathlib import Path
from openpyxl import load_workbook

p=Path('outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы')
def rows(name):
    with (p/name).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f,delimiter=';'))
places=defaultdict(lambda:defaultdict(set))
for r in rows('01_Значения.csv'):
    places[r['ID места']][r['Панель']].update(r['ID анкет'].split())
for r in rows('11_Л4_Значения_и_геометрии.csv'):
    places[r['ID места']]['A' if r['Роль на карте']=='Прямое избегание' else 'E'].update(r['ID анкет'].split())
for pid in ('baumana','blacklake','kremlin','kremlin_bank','L1_dd47752dfe56','gorky','kazan_mall','profsoyuznaya','lyadsky','german_switzerland','st_slaboda','blue_lakes','allreligions','gorkomet'):
    d=places[pid]
    print(pid,{k:len(v) for k,v in d.items()})
    print([(a,b,len(d[a]&d[b]),' '.join(sorted(d[a]&d[b]))) for a,b in combinations(d,2) if d[a]&d[b]])
b=load_workbook(next(Path('outputs/NIR3_LOCAL_STAGE1_QA').glob('*.xlsx')),read_only=True,data_only=True)
a=list(b['02_Участники'].values)[1:]; x=[r for r in a if r[3]=='Нынешние']; print('dates',min(r[6] for r in x),max(r[6] for r in x),'age',Counter(r[9] for r in x),'gender',Counter(r[10] for r in x),'stay',Counter(r[8] for r in x)); print('all dates',min(r[6] for r in a),max(r[6] for r in a))
