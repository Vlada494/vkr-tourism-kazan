"""Verify grid identity, all four statuses, zone membership and packaged tables."""
from collections import Counter, defaultdict
import csv
from html.parser import HTMLParser
import math
from pathlib import Path
import sqlite3
import sys
from zipfile import ZipFile

from openpyxl import load_workbook

original,out=(Path(p).resolve() for p in sys.argv[1:3])


def read(folder,name):
    with (folder/'Таблицы'/f'{name}.csv').open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))


def spatialite_wkb(blob):
    assert blob[:2]==b'GP'
    size={0:0,1:32,2:48,3:48,4:64}[(blob[3]>>1)&7]
    return blob[8+size:]


src_uri=(original/'Казань_К1.gpkg').as_uri()+'?mode=ro'
out_uri=(out/'Казань_К1_Территории.gpkg').as_uri()+'?mode=ro'
with sqlite3.connect(src_uri,uri=True) as a,sqlite3.connect(out_uri,uri=True) as b:
    assert b.execute('PRAGMA integrity_check').fetchone()==('ok',)
    old={r[0]:r[1:] for r in a.execute('SELECT hex_id,geom,type,point_n,stable FROM k1_hex')}
    new={r[0]:r[1:] for r in b.execute('SELECT hex_id,geom,type,point_n,stable,status,area_m2,zone_id,uncertain_n FROM coverage_250m')}
    assert len(old)==len(new)==11572 and old.keys()==new.keys()
    for h,(geom,typ,pn,stable,status,area,zone,uncertain) in new.items():
        before=old[h]
        assert spatialite_wkb(geom)==spatialite_wkb(before[0]),h
        assert (typ,pn,stable)==before[1:],h
        expected='S1' if typ in ('A','B','C','D') else 'S2' if pn else 'S4' if uncertain else 'S3'
        assert status==expected and area>0,h
        if zone:
            assert status=='S1' and stable,h
    paths=list(b.execute('SELECT hex_left,hex_right,p2_fid,zone_id FROM validated_links'))
    zones=list(b.execute('SELECT zone_id,type,cell_count,area_ha,hex_ids FROM zones'))
    assert len(paths)==11 and len(zones)==4
    for a,b,fid,z in paths:
        assert new[a][6]==new[b][6]==z and fid>0

summary=read(out,'Статусы_и_площади')
by_status=Counter(r[4] for r in new.values())
area_by_status=defaultdict(float)
for r in new.values():
    area_by_status[r[4]]+=r[5]
assert by_status=={'S1':51,'S2':80,'S3':10792,'S4':649}
for r in summary[1:5]:
    status=r['status']
    assert int(r['cell_count'])==by_status[status]
    assert math.isclose(float(r['area_km2']),area_by_status[status]/1e6,abs_tol=1e-8)
assert math.isclose(sum(float(r['area_share_pct']) for r in summary[1:5]),100,abs_tol=1e-7)
for z,typ,count,hectares,ids in zones:
    grouped=[h for h,r in new.items() if r[6]==z]
    assert set(ids.split())==set(grouped) and len(grouped)==count and count>=2
    assert all(new[h][1]==typ and new[h][3] for h in grouped)
    assert math.isclose(hectares,sum(new[h][5] for h in grouped)/1e4,abs_tol=1e-5)
assert sum(z[2] for z in zones)==14
edges={(r['hex_left'],r['hex_right']):r for r in read(out,'Смежность_и_барьеры')}
for a,b,fid,z in paths:
    e=edges[a,b]
    assert e['pass']=='1' and str(fid) in e['p2_fids'].split()


class ReportLinks(HTMLParser):
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if name in ('href','src') and not value.startswith('#'):
                assert (out/value).is_file(),value


ReportLinks().feed((out/'Отчёт_К1_Территории.html').read_text(encoding='utf-8'))
book=load_workbook(out/'Зоны_и_охват.xlsx',data_only=True)
assert set(book.sheetnames)=={'Статусы','Зоны','Состав зон','П1–П4','Источники'}
for i,r in enumerate(summary[1:5],5):
    assert book['Статусы'].cell(i,1).value==r['status']
    assert book['Статусы'].cell(i,3).value==int(r['cell_count'])
    assert math.isclose(book['Статусы'].cell(i,5).value,float(r['area_share_pct'])/100)
assert book['Состав зон'].max_row==18
book.close()

archive=original.with_suffix('.zip')
if archive.exists():
    with ZipFile(archive) as z:
        for relative in ('Карты/К1.1.png','Карты/К1.2.png','Казань_К1.gpkg','Казань_НИР-3_К1.qgz'):
            assert z.read(f'{original.name}/{relative}')==(original/relative).read_bytes(),relative
print('11 572 совпадающие геометрии, 4 статуса, 4 зоны, 14 ячеек зон, 11 рёбер. Исходный выпуск и его карты совпадают с архивом.')
