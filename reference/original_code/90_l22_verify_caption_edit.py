"""Сверка запрошенных правок надписей с сохранённым комплектом Л2.2."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from qgis.core import QgsApplication,QgsLayoutItemLabel,QgsLayoutItemMap,QgsProject

BASE=Path('work/l22_portable/NIR3_LOCAL_STAGE2_2').resolve()
EDIT=Path('outputs/NIR3_LOCAL_STAGE2_2').resolve()
PROJECT='01_QGIS/Казань_НИР3_Л1–Л3.qgz'
REMOVED={
    'Л1':Counter({
        'Центр Казани · увеличение':1,
        'Частота относится к объекту целиком. Районы — пунктиром.':1,
        'Показано 65 мест · в таблице ещё 91':1,
        'Неопределённые места учтены в анализе\nи сохранены в таблице.':1,
    }),
    'Л2':Counter({
        'Места Казани, которые жители рекомендуют гостям':1,
        'Число участников, назвавших место в каждом вопросе   ·   Одинаковые масштаб и шкала в обеих панелях':1,
        'Центр · рамка на обзоре':2,
        'Показано мест — 36':1,
        'В таблице ещё 31':1,
        'Показано мест — 27':1,
        'В таблице ещё 57':1,
        'Число участников, назвавших место':1,
    }),
    'Л3':Counter({
        'Число участников · Свободных вариантов не было':1,
        'Центр Казани · рамка на обзоре':1,
        'Места и пояснения приведены в отчёте.':1,
    }),
}
ADDED={'Л2':Counter({'Места Казани, которые жители рекомендуют посетить гостям города':1})}

def labels(layout):
    return Counter(item.text() for item in layout.items() if isinstance(item,QgsLayoutItemLabel))

def maps(layout):
    return sorted((item.extent().toString(6),item.scale(),item.pos().x(),item.pos().y(),
                   item.rect().width(),item.rect().height()) for item in layout.items() if isinstance(item,QgsLayoutItemMap))

app=QgsApplication([],False)
app.initQgis()
old=QgsProject()
new=QgsProject()
assert old.read(str(BASE/PROJECT)) and new.read(str(EDIT/PROJECT))
for before in old.layoutManager().layouts():
    after=new.layoutManager().layoutByName(before.name())
    key=before.name()[:2]
    assert maps(before)==maps(after),key
    assert labels(before)-labels(after)==REMOVED[key],(key,labels(before)-labels(after))
    assert labels(after)-labels(before)==ADDED.get(key,Counter()),key
for old_file in [*(BASE/'03_Таблицы').iterdir(),*(BASE/'01_QGIS').glob('*.gpkg'),BASE/'Л2.2_Отчёт.html']:
    new_file=EDIT/old_file.relative_to(BASE)
    assert sha256(old_file.read_bytes()).digest()==sha256(new_file.read_bytes()).digest(),new_file
print('Все правки надписей подтверждены в трёх макетах. Геоданные, таблицы, отчёт, рамки и масштабы совпадают.')
