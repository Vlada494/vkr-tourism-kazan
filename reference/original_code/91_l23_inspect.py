from collections import Counter
from pathlib import Path
from openpyxl import load_workbook

base=Path('outputs/NIR3_LOCAL_STAGE1_QA')
b=load_workbook(next(base.glob('*.xlsx')),read_only=True,data_only=True)
def tab(sheet):
    rows=list(b[sheet].values)
    print(sheet,rows[0],len(rows)-1)
    return rows[1:]
qs={'Q_AG','Q_AH','Q_AI','Q_AU','Q_AW','Q_BC'}
for sheet in ('01_Источники','03_Вопросы','18_Знаменатели','05_Опрос_места','06_Опрос_темы','14_Ответы_и_статусы','07_Интервью','28_Роли_реплик'):
    rows=tab(sheet)
    if sheet.startswith('01'):
        for r in rows:
            print(r[:5],Path(str(r[3])).exists())
    elif sheet.startswith('03'):
        for r in rows:
            if r[0] in qs: print(r)
    elif sheet.startswith('18'):
        for r in rows:
            if r[0]=='Нынешние' and r[1] in qs: print(r)
    elif sheet.startswith(('05','06')):
        for r in rows:
            if r[0]=='Нынешние' and r[2] in qs and r[2]!='Q_AH': print(r[:8])
    elif sheet.startswith('14'):
        for r in rows:
            if r[1]=='Нынешние' and (r[2] in ('Q_AG','Q_AW','Q_AU') and r[5] or r[0] in ('R019','R070') and r[2]=='Q_BC'):
                print(r[:6])
    elif sheet.startswith('07'):
        print(Counter((r[8],r[9]) for r in rows))
        for r in rows:
            if r[8] not in ('Интервьюер','Автор не установлен') and any(k in str(r[14]).casefold() for k in ('переход','черн','неудоб','пешком','бауман','избег','нет тротуар')):
                print(r[:5],r[8:])
    else:
        print(Counter((r[4],r[5]) for r in rows).most_common(20))
