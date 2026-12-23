from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
import xml.etree.ElementTree as ET
import json, sqlite3, re, shutil

wd=Path('work/p1_atlas').resolve()
src=Path('D:/ИТМО/НИР-3/QGIS/Казань_НИР3_все_результаты.qgz')
out=wd/'Казань_НИР3_П1–П4.qgz'
payloads={}
names=('heritage','walk','transport','service','barriers')
def open_mem(b):
    d=sqlite3.connect(':memory:')
    if b[18:20]==b'\x02\x02':
        b=b[:18]+b'\x01\x01'+b[20:]
    d.deserialize(b)
    return d
def contents(db):
    return db.execute('select table_name from gpkg_contents order by table_name').fetchall()
def quote(s):
    return '"'+s.replace('"','""')+'"'
def match_table(z,s):
    return next(n for n in z.namelist() if n.endswith(s))
with ZipFile(src) as before, ZipFile(out) as after:
    assert after.testzip() is None
    xml=ET.fromstring(after.read(next(n for n in after.namelist() if n.endswith('.qgs'))))
    lays=xml.findall('./Layouts/Layout')
    assert len(lays)==7
    layers=xml.findall('./projectlayers/maplayer')
    assert len(layers)>50
    files=set(after.namelist())
    for l in layers:
        source=l.findtext('datasource')
        assert source.startswith('attachment:'),source
        assert source.partition('|')[0][11:] in files,source
    ids={l.findtext('id') for l in layers}
    for lay in lays:
        panels=lay.findall('./LayoutItem/LayerSet')
        assert panels,lay.get('name')
        for panel in panels:
            assert panel.findall('Layer')
            assert all(l.text in ids for l in panel.findall('Layer'))
    for suffix in [f'kazan_{k}_250m.gpkg' for k in names]+['kazan_city_boundary.gpkg']:
        old_blob=before.read(match_table(before,suffix))
        new_blob=after.read(match_table(after,suffix))
        d1,d2=open_mem(old_blob),open_mem(new_blob)
        tables=contents(d1)
        assert tables==contents(d2)
        assert d2.execute('pragma integrity_check').fetchone()==('ok',)
        for (t,) in tables:
            q=f'select * from {quote(t)} order by fid'
            assert d1.execute(q).fetchall()==d2.execute(q).fetchall(),(suffix,t)
        d1.close()
        d2.close()
        payloads[suffix]=len(tables)
print('QGIS datasources',len(layers),'layouts',len(lays),'identical tables',payloads)

verify=wd.parent/'p1_qgis_reopen'
verify.mkdir(exist_ok=True)
shutil.copyfile(out,verify/out.name)
