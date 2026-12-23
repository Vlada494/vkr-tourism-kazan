"""Проверяет воспроизводимость данных, макетов и переносимость проекта Л2.3."""
import csv
import json
import os
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import xml.etree.ElementTree as ET

os.environ['OGR_SQLITE_JOURNAL']='DELETE'

from qgis.core import QgsApplication,QgsLayoutItemLabel,QgsLayoutItemMap,QgsProject
from qgis.PyQt.QtGui import QImage
from layouts import L3_TITLE,LAYOUT_NAMES
from spatial import layer
from spatial_l23 import AMBIG,NO_GEOM,PLOT

ROOT=Path(__file__).resolve().parents[1]

def read_csv(name):
    with (ROOT/'03_Таблицы'/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))

def labels(layout):
    return Counter(item.text() for item in layout.items() if isinstance(item,QgsLayoutItemLabel))

def signatures(layout):
    return sorted((m.extent().toString(6),m.scale(),m.pos().x(),m.pos().y(),m.rect().width(),m.rect().height())
                  for m in layout.items() if isinstance(m,QgsLayoutItemMap))

def check_layouts(project,bb):
    layouts=project.layoutManager().layouts()
    assert len(layouts)==4
    assert sorted(len(signatures(x)) for x in layouts)==[2,2,2,4]
    output={x.name()[:2]:labels(x) for x in layouts}
    assert L3_TITLE in output['Л3']
    assert 'Места Казани, которые жители рекомендуют посетить гостям города' in output['Л2']
    assert 'Локальные неудобства и избегание городских мест в Казани' in output['Л4']
    for key in ('Л1','Л2','Л3'):
        for val in output[key]:
            v=val.casefold()
            assert not any(t in v for t in ('туристской многолюдности','туристская многолюдность',
                'рамка на обзоре','центр казани · увеличение','места и пояснения приведены','свободных вариантов не было',
                'одинаковые масштаб и шкала','частота относится к объекту целиком. районы','показано 65 мест')),val
    assert 'Число участников, назвавших место' not in output['Л2']
    assert all(not v.startswith(('Показано мест','В таблице ещё')) for v in output['Л2'])
    assert 'Контур названного района' in output['Л1'] and 'Контур названного района' in output['Л2']
    assert all(str(n) in output['Л3'] for n in bb['values'])
    assert f'Уточняющий вопрос · {bb["answered"]} ответивших' in output['Л3']
    assert f'На карте представлены {bb["shown_people"]} участников' in output['Л3']
    old_path=ROOT.parent/'NIR3_LOCAL_STAGE2_2/01_QGIS/Казань_НИР3_Л1–Л3.qgz'
    if not old_path.is_file():
        return
    old=QgsProject()
    assert old.read(str(old_path))
    for key in ('L1','L2','L3'):
        a=old.layoutManager().layoutByName(LAYOUT_NAMES[key]); b=project.layoutManager().layoutByName(LAYOUT_NAMES[key])
        assert signatures(a)==signatures(b),key
        before,after=labels(a),labels(b)
        if key=='L1':
            assert not before-after and after-before==Counter({'Контур названного района':1})
        if key=='L2':
            removed=next(s for s in before if s.startswith('Методика: AX'))
            assert before-after==Counter({removed:1})
            assert after-before==Counter({'Контур названного района':1,removed.removesuffix(' Районы показаны пунктиром.'):1})
        if key=='L3':
            assert before-after==Counter({'Ответили на уточняющий вопрос — 45':1,'Нанесено мест — 9 · В таблице ещё 5':1,
                                           '1–2':1,'3–4':1,'5–21':1,'22–37':1})
            assert after-before==Counter({'Уточняющий вопрос · 45 ответивших':1,'На карте 9 мест · 5 в таблице':1,
                                          'На карте представлены 40 участников':1,'1':1,'3':1,'5':1,'37':1})
    for name in ('context_l21.gpkg','local_l22.gpkg'):
        a=(old_path.parent/name).read_bytes()
        assert sha256(a).digest()==sha256((ROOT/'01_QGIS'/name).read_bytes()).digest(),name
    print('Л1–Л3: подписи сверены с последней редакцией, масштабы и рамки совпадают.')

def verify():
    app=QgsApplication([],False)
    app.initQgis()
    project=QgsProject.instance()
    path=ROOT/'01_QGIS/Казань_НИР3_Л1–Л4.qgz'
    assert project.read(str(path)) and all(l.isValid() for l in project.mapLayers().values())
    with ZipFile(path) as qgz:
        qgs=ET.fromstring(qgz.read(next(n for n in qgz.namelist() if n.endswith('.qgs'))))
    assert all(d.text.startswith('./') and '..' not in d.text.split('|')[0] for d in qgs.findall('.//projectlayers/maplayer/datasource'))
    control=json.loads((ROOT/'03_Таблицы/20_Контроль_Л2.3.json').read_text('utf-8'))
    check_layouts(project,control['bb'])
    reviewed=read_csv('12_Л4_Свидетельства_AG_AW.csv')
    snapshot=json.loads((ROOT/'04_Код/Источники/qa_l23.json').read_text('utf-8'))
    assert {r['id'] for r in snapshot['overlaps']}=={'R019','R070'}
    assert len(read_csv('13_Л4_Ответы_AG_AW.csv'))==126
    review_map={r['ID Л4']:r for r in reviewed if r['Привязка']==PLOT}
    assert len(review_map)==control['coverage_l4']['mapped_rows']
    assert sum(r['Привязка'] in {AMBIG,NO_GEOM} for r in reviewed)==control['coverage_l4']['unlocated']
    results=read_csv('11_Л4_Значения_и_геометрии.csv')
    expected={(r['ID места'],'A' if r['Роль на карте']=='Прямое избегание' else 'E'):r for r in results}
    ids=set()
    places=set()
    for tab in ('local_point','local_line','local_area'):
        for f in layer(ROOT/'01_QGIS/local_l23.gpkg',tab).getFeatures():
            k=f['place_id'],f['role']
            r=expected.pop(k)
            participants=set(f['participants'].split())
            cases=[review_map.pop(e) for e in f['review_ids'].split()]
            assert f['n']==int(r['Участников'])==len(participants)
            assert participants==set(r['ID анкет'].split())=={e['ID анкеты'] for e in cases}
            assert f['geo_id']==r['ID геометрии'] and f['source']==r['Источники геометрии']
            assert not f.geometry().isEmpty() and f.geometry().isGeosValid()
            places.add(f['place_id']); ids|=participants
    assert not expected and not review_map
    assert len(ids)==control['coverage_l4']['participants'] and len(places)==control['coverage_l4']['places']
    assert len(read_csv('18_Л4_Фрагменты_интервью.csv'))==len(snapshot['interviews'])==8
    maps=ROOT/'02_Карты'
    assert len(list(maps.glob('*.png')))==len(list(maps.glob('*.pdf')))==4
    for p in maps.glob('*.png'):
        im=QImage(str(p))
        assert (im.width(),im.height())==(4960,3507),p
        with p.with_suffix('.pdf').open('rb') as f:
            assert f.read(5)==b'%PDF-'
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for attr,value in attrs:
                if attr in ('href','src') and not value.startswith(('#','https:','file:')):
                    assert (ROOT/unquote(value)).is_file(),value
    Links().feed((ROOT/'Л2.3_Отчёт.html').read_text('utf-8'))
    print(f'Четыре макета. Л4: {len(places)} мест, {len(ids)} участников. Таблицы, источники и относительные пути проверены.')

if __name__=='__main__':
    verify()
