"""Проверяет переносимость проекта и соответствие карты таблице."""
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
import csv
import json
import os
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import xml.etree.ElementTree as ET

os.environ["OGR_SQLITE_JOURNAL"]="DELETE"

from qgis.core import QgsApplication,QgsLayoutItemMap,QgsProject
from qgis.PyQt.QtGui import QImage

from spatial import PANELS,REASONS,assert_grid,central_profsoyuznaya,layer

ROOT=Path(__file__).resolve().parents[1]

def read_csv(name):
    with (ROOT/"03_Таблицы"/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=";"))

def map_signatures(layout):
    return sorted((m.extent().toString(6),round(m.pos().x(),5),round(m.pos().y(),5),
                   round(m.rect().width(),5),round(m.rect().height(),5)) for m in layout.items() if isinstance(m,QgsLayoutItemMap))

def previous_check(p,geo_path,geometries):
    previous=ROOT.parent/'NIR3_LOCAL_STAGE2_1/01_QGIS'
    if not previous.is_dir():
        return
    old=QgsProject()
    assert old.read(str(previous/'Казань_НИР3_Л1–Л2.qgz'))
    for layout in old.layoutManager().layouts():
        assert map_signatures(layout)==map_signatures(p.layoutManager().layoutByName(layout.name())),layout.name()
    assert sha256((previous/'context_l21.gpkg').read_bytes()).digest()==sha256(geo_path.with_name('context_l21.gpkg').read_bytes()).digest()
    compared=0
    refined=0
    for tab in ('local_point','local_line','local_area'):
        for f in layer(previous/'local_l21.gpkg',tab).getFeatures():
            key=(f['panel'],f['place_id'])
            wkb,n=geometries[key]
            old_geometry=f.geometry()
            if f['place_id']=='profsoyuznaya':
                old_geometry=central_profsoyuznaya(old_geometry)
                refined+=1
            else:
                compared+=1
            assert wkb==bytes(old_geometry.asWkb()) and n==f['n'],key
    print(f'Л2.1: сохранены рамки, подложка и {compared} прежних геометрий с частотами. Уточнены {refined} записи Профсоюзной.')

def verify():
    app=QgsApplication([],False)
    app.initQgis()
    target=ROOT/"01_QGIS/Казань_НИР3_Л1–Л3.qgz"
    p=QgsProject.instance()
    assert p.read(str(target))
    assert all(lyr.isValid() for lyr in p.mapLayers().values())
    with ZipFile(target) as qgz:
        qgs=ET.fromstring(qgz.read(next(n for n in qgz.namelist() if n.endswith(".qgs"))))
        sources=[item.text for item in qgs.findall(".//projectlayers/maplayer/datasource")]
        assert all(s.startswith("./") and ".." not in s.split("|")[0] for s in sources),sources
    layouts=p.layoutManager().layouts()
    assert len(layouts)==3
    for layout in layouts:
        maps=[item for item in layout.items() if isinstance(item,QgsLayoutItemMap)]
        is_l2=layout.name().startswith("Л2")
        assert len(maps)==(4 if is_l2 else 2)
        extents=Counter(m.extent().toString(6) for m in maps)
        assert sorted(extents.values())==([2,2] if is_l2 else [1,1])
        assert all(m.crs().authid()=="EPSG:32639" and m.keepLayerSet() for m in maps)
    geo_path=ROOT/"01_QGIS/local_l22.gpkg"
    data=json.loads((ROOT/"04_Код/Источники/qa_selected.json").read_text("utf-8"))
    source=Path(data["gpkg"])
    if source.is_file():
        assert sha256(source.read_bytes()).hexdigest()==data["gpkg_sha256"]
    grid=assert_grid(source if source.is_file() else geo_path,geo_path)
    controls=json.loads((ROOT/'03_Таблицы/06_Контроль_расчётов.json').read_text('utf-8'))
    assert grid==controls['stats']['grid_sha256']
    for intervals in controls['classes'].values():
        assert all(lo<=hi for lo,hi in intervals) and all(a[1]+1==b[0] for a,b in zip(intervals,intervals[1:]))
    compiled=read_csv("01_Значения.csv")
    non_displayed=read_csv("02_Не_показано.csv")
    refs=read_csv("04_Трассировка_свидетельств.csv")
    expected={(r["Панель"],r["ID места"]):r for r in compiled if r["Отображение Л2.2"]=="Показано"}
    assert {(r["Панель"],r["ID места"]) for r in non_displayed}=={
        (r["Панель"],r["ID места"]) for r in compiled if r["Отображение Л2.2"]!="Показано"}
    expected_eids={eid for panel in data["panels"].values() for r in panel["rows"] for eid in r["evidence"]}
    assert len(expected_eids)==len(refs)==len({r["ID свидетельства"] for r in refs})
    assert {r["ID свидетельства"] for r in refs}==expected_eids
    geometries={}
    for tab in ("local_point","local_line","local_area"):
        lyr=layer(geo_path,tab)
        for f in lyr.getFeatures():
            k=f["panel"],f["place_id"]
            r=expected.pop(k)
            assert not f.geometry().isEmpty()
            assert f["n"]==int(r["Участники"])==len(set(f["participants"].split()))
            assert f["geo_id"]==r["ID геометрии"] and f["geo_source"]==r["Источники геометрии"]
            assert set(f["evidence_ids"].split())==set(r["ID свидетельств"].split())
            assert set(f["source_cells"].split())==set(r["Ячейки S01"].split())
            geometries[k]=bytes(f.geometry().asWkb()),f['n']
    assert not expected
    previous_check(p,geo_path,geometries)
    for panel in PANELS:
        current=[r for r in compiled if r['Панель']==panel]
        mapped={rid for r in current if r['Отображение Л2.2']=='Показано' for rid in r['ID анкет'].split()}
        summary=controls['stats'][panel]
        assert len(mapped)==summary['shown_people']
        assert len(set(data['current'])-mapped)==summary['unshown_people']
        assert sum(summary['not_mapped'][r]['places'] for r in REASONS)==summary['unshown_places']
        assert sum(summary['not_mapped'][r]['evidence'] for r in REASONS)==summary['unshown_evidence']
    assert geometries['BB','baumana'][1]==37
    survey=data['survey']
    assert sum(r['n'] for r in survey['ba'][:2])==46 and sum(r['n'] for r in survey['bo'][:2])==10
    assert len(survey['bp'])==5 and len({rid for r in survey['bc'] for rid in r['ids']})==61
    assert {r['Вопрос'] for r in read_csv('07_Л3_Варианты_ответов.csv')}=={'BA','BC','BO'}
    imgs=sorted((ROOT/"02_Карты").glob("*.png"))
    pdfs=sorted((ROOT/"02_Карты").glob("*.pdf"))
    assert len(imgs)==len(pdfs)==3
    for filename in imgs:
        im=QImage(str(filename))
        assert 4955<=im.width()<=4965 and 3500<=im.height()<=3512,(filename,im.size())
    for filename in pdfs:
        assert filename.read_bytes()[:5]==b"%PDF-"
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for key,val in attrs:
                if key in {"href","src"} and not val.startswith(("#","https:")):
                    assert (ROOT/unquote(val)).is_file(),val
    Links().feed((ROOT/"Л2.2_Отчёт.html").read_text("utf-8"))
    print(f"3 макета, относительные пути, {len(compiled)} строк значений, {len(refs)} свидетельств, сетка {grid}.")

if __name__=="__main__":
    verify()
