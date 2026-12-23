from collections import Counter
from pathlib import Path
from openpyxl import load_workbook

b=load_workbook(next(Path('outputs/NIR3_LOCAL_STAGE1_QA').glob('*.xlsx')),read_only=True,data_only=True)
for name in ('03_Вопросы','05_Опрос_места','06_Опрос_темы','14_Ответы_и_статусы','18_Знаменатели','04_Опрос_свидетельства'):
    print('\n',name)
    rows=list(b[name].values)
    print(rows[0])
    questions={'Q_B'+c for c in 'ABCDEFGHIJKLMNOP'}
    for r in rows[1:]:
        if not questions.intersection(r):
            continue
        if name.startswith('03'):
            print(r)
        elif 'Нынешние' not in r:
            continue
        elif name.startswith('14') and ('Q_BP' not in r or 'Содержательный' not in r and not any(str(x).startswith('BP') for x in r)):
            continue
        elif name.startswith('04') and ('Q_BP' not in r):
            continue
        else:
            print(r[:11] if name.startswith(('05','06')) else r)
