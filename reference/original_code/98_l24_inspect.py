from pathlib import Path
from openpyxl import load_workbook

b=load_workbook(next(Path('outputs/NIR3_LOCAL_STAGE1_QA').glob('*.xlsx')),read_only=True,data_only=True)
def rows(s): return list(b[s].values)
sources={r[0]:r for r in rows('01_Источники')[1:]}
for q in ('02_Участники','19_Группы_опроса','26_Анкеты_показателей'):
    print(q)
    for r in rows(q)[:6]: print(r)
raw=load_workbook(sources['S01'][3],read_only=True,data_only=True)['Sheet']
print('raw first headers',next(raw.values)[:8])
for r in rows('07_Интервью')[1:]:
    if r[8] not in ('Конспект интервьюера','Участник по контексту','Участник, прямая метка','Участник по контексту, подфрагмент'): continue
    print(' | '.join(str(r[i] or '') for i in (1,0,2,4,6,8,9,10,11,12,16))+'\n    '+(' '.join(str(r[14]).split())[:475]))
