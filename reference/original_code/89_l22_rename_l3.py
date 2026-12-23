"""Применяет текстовые изменения к существующему макету и экспорту Л3."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

root=Path('outputs/NIR3_LOCAL_STAGE2_2').resolve()
sys.path.insert(0,str(root/'04_Код'))
from build import load_ready, survey_tables
from layouts import L3_GROUP, L3_SUBTITLE, L3_TITLE, LAYOUT_NAMES, export_map
from report import create
from spatial import write_csv
from qgis.core import QgsApplication, QgsLayoutItemLabel, QgsProject

snapshot=root/'04_Код/Источники/qa_selected.json'
old=json.loads(snapshot.read_text('utf-8'))
new_path=Path('work/l22_qa_renamed.json')
data=json.loads(new_path.read_text('utf-8'))
old['panels']['BB']['indicator']=data['panels']['BB']['indicator']
old['survey']['excluded_bb'][0]['note']=data['survey']['excluded_bb'][0]['note']
assert old==data,'Изменились исходные данные или проверенные значения.'

app=QgsApplication([],False)
app.initQgis()
project=QgsProject.instance()
assert project.read(str(root/'01_QGIS/Казань_НИР3_Л1–Л3.qgz'))
old_name='Л3 · Туристская многолюдность'
layout=project.layoutManager().layoutByName(old_name)
group=project.layerTreeRoot().findGroup(old_name)
assert layout and group
labels={
    'Восприятие туристской многолюдности в Казани':L3_TITLE,
    'Число участников, отметивших место в контексте чрезмерной туристской многолюдности':L3_SUBTITLE,
}
replaced=Counter()
for item in layout.items():
    if isinstance(item,QgsLayoutItemLabel) and item.text() in labels:
        previous=item.text()
        item.setText(labels[previous])
        replaced[previous]+=1
assert replaced==Counter(labels.keys())
layout.setName(LAYOUT_NAMES['L3'])
group.setName(L3_GROUP)
export_map(root,'L3',layout)
assert project.write()

snapshot.write_bytes(new_path.read_bytes())

tables=root/'03_Таблицы'
for name in ('01_Значения.csv','02_Не_показано.csv'):
    path=tables/name
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream,delimiter=';')
        headers=reader.fieldnames
        records=list(reader)
    for record in records:
        if record['Панель']=='BB':
            record['Показатель']=data['panels']['BB']['indicator']
    write_csv(path,headers,([record[column] for column in headers] for record in records))

rows,_,stats=load_ready(data)
controls=json.loads((tables/'06_Контроль_расчётов.json').read_text('utf-8'))
assert json.loads(json.dumps(stats))==controls['stats']
survey_tables(data,stats)
create(root,data,rows,stats,controls['classes'])
print('Л3 переименована в QGIS, PDF, PNG и отчёте. Частоты и охват совпадают.')
