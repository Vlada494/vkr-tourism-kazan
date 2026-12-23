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

from spatial import assert_grid, layer

ROOT=Path(__file__).resolve().parents[1]

def read_csv(name):
    with (ROOT/"03_Таблицы"/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=";"))

def verify():
    app=QgsApplication([],False)
    app.initQgis()
    target=ROOT/"01_QGIS/Казань_НИР3_Л1–Л2.qgz"
    p=QgsProject.instance()
    assert p.read(str(target))
    assert all(lyr.isValid() for lyr in p.mapLayers().values())
    with ZipFile(target) as qgz:
        qgs=ET.fromstring(qgz.read(next(n for n in qgz.namelist() if n.endswith(".qgs"))))
        sources=[item.text for item in qgs.findall(".//projectlayers/maplayer/datasource")]
        assert all(s.startswith("./") and ".." not in s.split("|")[0] for s in sources),sources
    layouts=p.layoutManager().layouts()
    assert len(layouts)==2
    extent_shapes={}
    for layout in layouts:
        maps=[item for item in layout.items() if isinstance(item,QgsLayoutItemMap)]
        assert len(maps)==(2 if layout.name().startswith("Л1") else 4)
        extents=Counter(m.extent().toString(6) for m in maps)
        assert sorted(extents.values())==([1,1] if layout.name().startswith("Л1") else [2,2])
        assert all(m.crs().authid()=="EPSG:32639" and m.keepLayerSet() for m in maps)
        extent_shapes[layout.name()]=list(extents)
    geo_path=ROOT/"01_QGIS/local_l21.gpkg"
    data=json.loads((ROOT/"04_Код/Источники/qa_selected.json").read_text("utf-8"))
    source=Path(data["gpkg"])
    assert sha256(source.read_bytes()).hexdigest()==data["gpkg_sha256"]
    grid=assert_grid(source,geo_path)
    compiled=read_csv("01_Значения.csv")
    non_displayed=read_csv("02_Не_показано.csv")
    refs=read_csv("04_Трассировка_свидетельств.csv")
    expected={(r["Панель"],r["ID места"]):r for r in compiled if r["Отображение Л2.1"]=="Показано"}
    assert {(r["Панель"],r["ID места"]) for r in non_displayed}=={
        (r["Панель"],r["ID места"]) for r in compiled if r["Отображение Л2.1"]!="Показано"}
    expected_eids={eid for panel in data["panels"].values() for r in panel["rows"] for eid in r["evidence"]}
    assert len(expected_eids)==len(refs)==len({r["ID свидетельства"] for r in refs})
    assert {r["ID свидетельства"] for r in refs}==expected_eids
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
    assert not expected
    imgs=sorted((ROOT/"02_Карты").glob("*.png"))
    pdfs=sorted((ROOT/"02_Карты").glob("*.pdf"))
    assert len(imgs)==len(pdfs)==2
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
    Links().feed((ROOT/"Л2.1_Отчёт.html").read_text("utf-8"))
    print(f"2 макета, относительные пути, {len(compiled)} строк значений, {len(refs)} свидетельств, сетка {grid}.")

if __name__=="__main__":
    verify()
