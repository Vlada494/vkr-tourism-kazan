"""Сверка готовых артефактов Л1.1 с исходниками и прежними ID."""
import argparse
import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from audit import BASE, PACKAGE
from geometry import load_geometry
from audit import norm

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets=set()
        self.ids=set()

    def handle_starttag(self, tag, attrs):
        for key,value in attrs:
            if key=="href":
                self.targets.add(value)
            elif key=="id":
                self.ids.add(value)

def verify(base,out):
    expected=json.loads((out/"Данные/tables.json").read_text("utf-8"))["sheets"]
    previous=json.loads((base/"Данные/tables.json").read_text("utf-8"))["sheets"]
    target=out/"Л1_Локальные_данные_QA.xlsx"
    with ZipFile(target) as archive:
        assert archive.testzip() is None
    book=load_workbook(target,data_only=False)
    assert book.sheetnames==list(expected)
    for name,rows in expected.items():
        sheet=book[name]
        assert sheet.freeze_panes=="A2" and len(sheet.tables)>=1,name
        for actual,wanted in zip(sheet.values,rows,strict=True):
            for a,b in zip(actual[:len(wanted)],wanted,strict=True):
                equal=a in ("",None) if b in ("",None) else abs(a-b)<1e-12 if isinstance(b,float) else a==b
                assert equal,(name,a,b)
    for name in ("04_Опрос_свидетельства","07_Интервью","08_Ментальные_карты","09_Элементы_карт","10_Маршруты","11_Справочник_мест"):
        assert {r[0] for r in previous[name][1:]}<={r[0] for r in expected[name][1:]},name
    assert expected["02_Участники"][1:75]==previous["02_Участники"][1:75]
    assert len({r[0] for r in expected["02_Участники"][-6:]})==6
    assert expected["06_Опрос_темы"]==previous["06_Опрос_темы"]
    assert len(expected["22_Остатки_261"])==262
    assert len(expected["31_Неоднозначные_Л1"])==195
    assert len(expected["28_Роли_реплик"])==25
    for filename,name in [("Л1_Готовность_картографирования.csv","21_Для_карт"),
                          ("Л1_Журнал_исправлений.csv","23_Журнал")]:
        with (out/filename).open(encoding="utf-8-sig",newline="") as f:
            csv_rows=list(csv.reader(f,delimiter=";"))
        assert csv_rows==[["" if c is None else str(c) for c in row] for row in expected[name]]
    source={r[0]:r for r in expected["01_Источники"][1:]}
    raw=load_workbook(Path(source["S01"][3]),data_only=True).active
    people={r[0]:r for r in expected["02_Участники"][1:75]}
    ev={r[0]:r for r in expected["04_Опрос_свидетельства"][1:]}
    skipped=0
    for e in ev.values():
        assert int(re.search(r"\d+",e[4])[0])==people[e[1]][2],e[4]
        original=str(raw[e[4]].value)
        if re.search(r"\[(?:номер|адрес|контакт) изъят\]",e[6]):
            skipped+=1
        else:
            assert e[6] in original,(e[4],e[6],original)
    assert not any(e[8]=="L1_8163ea1f090b" for e in ev.values())
    wanted=["Использование","H+AE+AH"]
    exact=defaultdict(set)
    for e in ev.values():
        if e[5]=="Использование" and e[3] in {"Q_H","Q_AE","Q_AH"} and e[8]:
            exact[e[2],e[8]].add(e[1])
    for row in expected["05_Опрос_места"][1:]:
        if row[1:3]==wanted:
            assert set(row[-2].split())==exact.pop((row[0],row[3])),row[:4]
    assert not exact
    metric_refs=defaultdict(set)
    for row in expected["26_Анкеты_показателей"][1:]:
        assert row[3]==people[row[2]][1]
        assert str(raw[row[4]].value)==row[6]
        if row[5]=="Да":
            metric_refs[row[0]].add(row[2])
    assert [len(metric_refs[row[0]]) for row in expected["25_Частоты_до_после"][1:]]==[46,37,10,35,45,41]
    assert all(r[2]==r[4] for r in expected["25_Частоты_до_после"][1:])
    gpkg=Path(source["S17"][3])
    assert sha256(gpkg.read_bytes()).hexdigest()==source["S17"][5]
    by_id,_=load_geometry(gpkg,norm)
    by_feature={(c[0],c[1]):c for v in by_id.values() for c in v}
    with sqlite3.connect(gpkg.as_uri()+"?mode=ro",uri=True) as db:
        assert db.execute("select count(*), count(distinct hex_id), min(size_m), max(size_m) from hex_reference").fetchone()==(11572,11572,250.0,250.0)
    geo_count=Counter()
    used_geo_ids=set()
    for row in expected["20_Геометрии"][1:]:
        geo_count[row[3]]+=1
        if row[3]=="А":
            assert row[5] not in used_geo_ids
            used_geo_ids.add(row[5])
            match=by_feature[row[6],row[7]]
            assert (row[2],row[8],row[9],row[10])==(match[8],match[2],match[3],match[9])
        else:
            assert not row[5] and not row[6] and not row[7]
    links=Links()
    links.feed((out/"Л1_Проверка_результатов.html").read_text("utf-8"))
    for link in links.targets:
        if link.startswith("#"):
            assert link[1:] in links.ids
        elif not link.startswith("https://"):
            assert (out/link).is_file(),link
    print(f"{len(book.sheetnames)} листов, {len(ev)} свидетельств, 261 остаток, 194 неоднозначных записи. "
          f"{skipped} фрагментов с изъятиями сверены по локаторам. Геометрии {dict(geo_count)}. CSV и локальные ссылки совпадают.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",type=Path,default=BASE)
    parser.add_argument("--out",type=Path,default=PACKAGE)
    args=parser.parse_args()
    verify(args.base,args.out)
