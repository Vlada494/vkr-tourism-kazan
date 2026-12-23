from pathlib import Path
import sqlite3 as sql, zipfile as z, xml.etree.ElementTree as ET, io, struct, hashlib, re, json, os

home=Path.home()
x=home/'Documents/Codex/2026-10-28/x20'
d=Path('D:/ИТМО/НИР-3/QGIS')
working=home/'Documents/Codex/2026-11-11/3-barrena-herr-n-modrego-monforte'
newer=home/'Documents/Codex/2026-11-11/qgis-1-qgis-250-2-3'
r=x/'work/nir3_review_maps'
p=x/'work/nir3_tourism_potential'
a=x/'outputs/01a183d9-7ea2-7f72-91ae-b0087f080ab6'
focus=re.compile(r'barrier|heritage|service|transport|walk|potential|grid|hex_570|hex_tourism_counts|city_boundary',re.I)
projects=[d/'Казань_НИР3_все_результаты.qgz',*a.glob('*.qgz'),*x.glob('outputs/НИР-3 Четыре карты Казани/*.qgz'),*p.glob('*.qgz'),*(x/'work/nir3_city_basemap').glob('*.qgz'),*r.glob('*/*preview.qgz'),*working.glob('outputs/*/02_QGIS/*.qgz'),*newer.glob('outputs/NIR-3/01_QGIS/*.qgz')]
grids={}
methods=set()
def quote(s):
    return '"'+s.replace('"','""')+'"'
def raw_wkb(b):
    return b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:]
def dataset(db,label,verbose):
    tables=db.execute('select table_name,data_type,srs_id from gpkg_contents order by table_name').fetchall()
    for table,typ,srs in tables:
        if not focus.search(table) or 'local_' in table:
            continue
        tn=quote(table)
        cols=[v[1] for v in db.execute(f'pragma table_info({tn})')]
        if typ=='features':
            geom=db.execute('select column_name from gpkg_geometry_columns where table_name=?',(table,)).fetchone()[0]
        else:
            geom=None
        count=db.execute(f'select count(*) from {tn}').fetchone()[0]
        if verbose: print('TABLE',table,count,srs,','.join(cols))
        if count==11572 and geom and 'hex_id' in cols:
            rows=db.execute(f'select hex_id,{quote(geom)} from {tn} order by hex_id').fetchall()
            hashid=hashlib.sha256('\n'.join(h or '' for h,g in rows).encode()).hexdigest()
            hashed=hashlib.sha256()
            for h,g in rows:
                hashed.update(h.encode())
                hashed.update(raw_wkb(g))
            grids[f'{label}|{table}']=[count,len({h for h,g in rows}),srs,hashid,hashed.hexdigest(),rows[0][0],rows[-1][0]]
        if table.endswith('_method') and verbose and table not in methods:
            methods.add(table)
            for rr in db.execute(f'select rule,description from {tn}'):
                print('METHOD',*rr)

def localdb(path):
    return sql.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)

for path in projects:
    print('\nPROJECT',path)
    with z.ZipFile(path) as archive:
        xmlname=next(n for n in archive.namelist() if n.endswith('.qgs'))
        root=ET.fromstring(archive.read(xmlname))
        print('LAYOUTS', [l.get('name') for l in root.findall('.//Layouts/Layout')])
        print('ATTACHMENTS',[(v.filename,v.file_size) for v in archive.infolist() if v.filename.endswith('.gpkg') and 'local_field' not in v.filename])
        sources={}
        for layer in root.findall('./projectlayers/maplayer'):
            src=layer.findtext('datasource') or ''
            layername=layer.findtext('layername') or ''
            if not focus.search(src) or 'local_field' in src:
                continue
            parts=src.split('|')
            source=parts[0]
            status='remote'
            if source.startswith('attachment:'):
                fn=source.split(':',1)[1]
                status='attached' if fn in archive.namelist() else 'MISSING'
                if status=='attached':
                    sources[source]=fn
            elif source.startswith('memory?'):
                status='memory'
            elif not re.match(r'[a-z]+://',source):
                candidate=(path.parent/source).resolve()
                status='local' if candidate.is_file() else 'MISSING'
                if status=='local':
                    sources[source]=candidate
            print('LAYER',status,layername,'|',src)
        for source,obj in sources.items():
            if not str(obj).endswith('.gpkg'): continue
            if isinstance(obj,str):
                if 'verify' in path.stem: continue
                db=sql.connect(':memory:')
                blob=archive.read(obj)
                if blob[18:20]==b'\x02\x02':
                    assert obj+'-wal' not in archive.namelist()
                    blob=blob[:18]+b'\x01\x01'+blob[20:]
                db.deserialize(blob)
            else:
                db=localdb(obj)
            with db:
                dataset(db,str(path)+'/'+str(obj),False)
            db.close()

for path in [*r.glob('*/*250m.gpkg'),*(p.glob('*250m.gpkg')), *working.glob('outputs/*/02_QGIS/*.gpkg'),*newer.glob('outputs/NIR-3/01_QGIS/*.gpkg')]:
    print('\nGPKG',path)
    with localdb(path) as db:
        dataset(db,str(path.relative_to(home)),True)
        if path.name=='kazan_heritage_250m.gpkg':
            for table in ['heritage_okn_audit','heritage_okn_points','heritage_forming_audit','heritage_nspd_lookup']:
                cols=[v[1] for v in db.execute(f'pragma table_info({table})')]
                for c in ('category','source_status','location','lookup_status'):
                    if c in cols:
                        print('GROUP',table,c,db.execute(f'select {c},count(*) from {table} group by {c}').fetchall())
            print('KLARY',[(t,db.execute(f'select * from {t} limit 2').description) for t, in db.execute("select table_name from gpkg_contents where table_name like '%klary%'")])
print('\nGRID')
for k,v in grids.items():
    print(k,*v)
