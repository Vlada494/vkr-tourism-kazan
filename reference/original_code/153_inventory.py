from pathlib import Path
import sqlite3, zipfile, xml.etree.ElementTree as ET
base = Path.cwd().parent
tur = base.parent/'2026-11-11'
local = tur/'files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3'
t1 = tur/'qgis-1-qgis-250-2-3/outputs/NIR-3-revised/01_QGIS'
t2 = tur/'qgis-1-qgis-250-2-3/outputs/NIR-3-T2/01_QGIS'
t4 = tur/'python-570-3-html-json-570/outputs/NIR-3-T1-T4/gis'
sp = base/'3-3-qgis-4-3-1/work/p1_atlas'
def inspect(f):
    print(f)
    with sqlite3.connect(f.as_uri()+'?mode=ro', uri=True) as db:
        for t, kind, srid in db.execute('select table_name,data_type,srs_id from gpkg_contents'):
            q = '"' + t + '"'
            cols = [r[1] for r in db.execute('pragma table_info('+q+')')]
            print(t, db.execute('select count(*) from '+q).fetchone()[0], srid, ' '.join(cols))
for folder in [t1,t2,t4,local/'01_QGIS']:
    for f in folder.glob('*.gpkg'):
        inspect(f)
f = next(sp.glob('Казань*.qgz'))
print(f)
with zipfile.ZipFile(f) as z:
    print(z.namelist())
    root = ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.qgs'))))
    for v in root.findall('.//projectlayers/maplayer'):
        print(v.findtext('layername'), v.findtext('datasource'))
