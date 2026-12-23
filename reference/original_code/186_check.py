"""Independently check source geometry, assignments, graphics, sums and portability."""
from collections import Counter, defaultdict
import csv
from html.parser import HTMLParser
import math
import os
from pathlib import Path
import sqlite3
import sys
from zipfile import ZipFile

from osgeo import gdal
from openpyxl import load_workbook
from qgis.core import QgsApplication, QgsProject
from shapely import from_wkb
from shapely.ops import unary_union

original,territorial,out=(Path(p).resolve() for p in sys.argv[1:4])


def read(name):
    with (out/'Таблицы'/f'{name}.csv').open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))


def connect(path):
    return sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)


def wkb(blob):
    assert blob[:2]==b'GP'
    envelope={0:0,1:32,2:48,3:48,4:64}[(blob[3]>>1)&7]
    return blob[8+envelope:]


with connect(territorial/'Казань_К1_Территории.gpkg') as d:
    old={h:wkb(g) for h,g in d.execute('SELECT hex_id,geom FROM coverage_250m')}
with connect(out/'Казань_К1_Пункт6.gpkg') as d:
    assert d.execute('PRAGMA integrity_check').fetchone()==('ok',)
    new={r[0]:r[1:] for r in d.execute('SELECT hex_id,geom,area_m2,z1,z2,z3,z4,z5,combination FROM hex_250_types')}
    assert len(old)==len(new)==11572 and old.keys()==new.keys()
    evidence={(h,code) for h,code in d.execute('SELECT DISTINCT hex_id,type FROM classification_evidence')}
    parts=defaultdict(dict)
    for h,k,g in d.execute('SELECT hex_id,code,geom FROM type_graphics'):
        assert k not in parts[h],(h,k)
        parts[h][k]=from_wkb(wkb(g))
    assert len(parts)==sum(bool(r[-1]) for r in new.values())
    assert d.execute('SELECT count(*) FROM t3_current_nodes').fetchone()==(19,)
    assert d.execute('SELECT count(*) FROM legal_regimes').fetchone()==(165,)
    assert d.execute('SELECT count(*) FROM buildings').fetchone()[0]>250000
totals=Counter()
areas=defaultdict(float)
zeros=Counter()
unknown=Counter()
counts=Counter()
combination_areas=defaultdict(float)
pair_counts=Counter()
pair_areas=defaultdict(float)
all_proofs=set()
for h,(g,area,*values) in new.items():
    assert wkb(g)==old[h] and area>0
    flags,combo=values[:5],values[-1] or ''
    assert all(v in (0,1,None) for v in flags)
    codes=[f'6.{i}' for i,flag in enumerate(flags,1) if flag==1]
    assert ' + '.join(codes)==combo
    for i,flag in enumerate(flags,1):
        k=f'6.{i}'
        if flag==0:
            zeros[k]+=1
        if flag is None:
            unknown[k]+=1
    for i,k in enumerate(codes):
        assert (h,k) in evidence
        all_proofs.add((h,k))
        totals[k]+=1
        areas[k]+=area
        for t in codes[i+1:]:
            pair_counts[k,t]+=1
            pair_areas[k,t]+=area
    counts[combo or 'без типа']+=1
    combination_areas[combo or 'без типа']+=area
    if not combo:
        assert h not in parts
        continue
    assert set(parts[h])==set(codes)
    whole=from_wkb(wkb(g))
    pieces=list(parts[h].values())
    assert all(p.is_valid and p.area>0 for p in pieces)
    union=unary_union(pieces)
    assert abs(sum(p.area for p in pieces)-union.area)<.002
    assert union.symmetric_difference(whole).area<.002,h
    if len(pieces)>1:
        assert all(math.isclose(p.area,whole.area/len(pieces),abs_tol=.002) for p in pieces)
assert all_proofs==evidence
stats=read('Сводка_типов')
for r in stats[:5]:
    k=r['code']
    assert int(r['count'])==totals[k] and int(r['checked_zero'])==zeros[k] and int(r['undefined'])==unknown[k]
    assert math.isclose(float(r['area_km2']),areas[k]/1e6,abs_tol=1e-8)
for r in read('Сочетания'):
    k=r['combination']
    assert int(r['count'])==counts[k]
    assert math.isclose(float(r['area_km2']),combination_areas[k]/1e6,abs_tol=1e-8)
for r in read('Попарные_пересечения'):
    k=r['type1'],r['type2']
    assert int(r['count'])==pair_counts[k]
    assert math.isclose(float(r['area_km2']),pair_areas[k]/1e6,abs_tol=1e-8)
assert len(read('Все_11572_ячейки'))==len(new)


class ReportLinks(HTMLParser):
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if name in ('href','src') and not value.startswith('#'):
                assert (out/value).is_file(),value


ReportLinks().feed((out/'Отчёт_К1_Пункт6.html').read_text(encoding='utf-8'))
book=load_workbook(out/'Сводка_и_правила.xlsx',data_only=True)
assert set(book.sheetnames)=={'Сводка','Сочетания','Правила','Показатели','Пороги Т3'}
for i,r in enumerate(stats,5):
    assert book['Сводка'].cell(i,3).value==int(r['count'])
    assert math.isclose(book['Сводка'].cell(i,5).value,float(r['percent'])/100)
book.close()

for root in (original,territorial):
    archive=root.with_suffix('.zip')
    if archive.exists():
        with ZipFile(archive) as z:
            for key in z.namelist():
                p=root.parent/key
                assert p.is_file() and p.read_bytes()==z.read(key),key

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
app=QgsApplication([],False)
app.initQgis()
project=QgsProject.instance()
assert project.read(str(out/'Казань_НИР-3_К1_Пункт6.qgz'))
assert {l.name() for l in project.layoutManager().layouts()}=={'К1.5 · Пять типов зон по пункту 6'}
for l in project.mapLayers().values():
    assert l.isValid() and l.featureCount()>0,l.name()
    assert Path(l.source().split('|')[0]).resolve().parent==out,l.source()
print(f'11572 unchanged hexagons, {len(parts)} typed hexagons, {len(evidence)} proof pairs, '
      f'{len(project.mapLayers())} portable QGIS layers. Both earlier releases match their archives.',flush=True)
project.clear()
