from pathlib import Path
import sqlite3 as sql, zipfile as z, xml.etree.ElementTree as ET, hashlib, re
from PIL import Image, ImageOps, ImageDraw

home=Path.home()
x=home/'Documents/Codex/2026-10-28/x20'
d=Path('D:/ИТМО/НИР-3/QGIS')
r=x/'work/nir3_review_maps'
a=x/'outputs/01a183d9-7ea2-7f72-91ae-b0087f080ab6'
h=r/'heritage'
def connect(p):
    return sql.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)
def attached(content):
    db=sql.connect(':memory:')
    db.deserialize(content[:18]+b'\1\1'+content[20:])
    return db
newer=home/'Documents/Codex/2026-11-11/qgis-1-qgis-250-2-3'
w=home/'Documents/Codex/2026-11-11/3-barrena-herr-n-modrego-monforte/outputs/НИР-3_рабочие_файлы/02_QGIS'
p=d/'Казань_НИР3_все_результаты.qgz'
queries = {
    'heritage': [
        'select category, source_status,count(*) from heritage_okn_register group by category, source_status',
        'select category,count(*) from heritage_okn group by category',
        'select location,count(*) from heritage_okn_register group by location',
        'select location,count(*) from heritage_forming_register group by location',
        'select record,name,location,hex_id from heritage_forming where address like "%Клары Цеткин%" and (address like "%18%")',
        'select sum(n_okn),sum(n_federal),sum(n_regional),sum(n_local),sum(n_forming),sum(n_culture),sum(n_okn>0),sum(n_culture>0) from heritage_hex_250',
        'select act, vertices, area_km2 from heritage_historic_settlement',
        'select border_type,count(*),sum(length(restrictions)>0) from heritage_okn_territories group by border_type',
        'select border_type,count(*),sum(length(restrictions)>0) from heritage_protection_zones group by border_type',
    ],
    'transport': [
        'select mode,inside_city,linked,count(*) from transport_stops group by mode,inside_city,linked',
        'select stop_state,metro_state,count(*) from transport_hex_250 group by stop_state,metro_state',
        'select count(walk_stop_min),count(walk_metro_min),sum(routes_10_n>0),max(walk_stop_min),max(walk_metro_min) from transport_hex_250',
    ],
    'walk': [
        'select count(reach_10),max(reach_5),max(reach_10),max(reach_15),sum(has_anchor=0),sum(reach_5>reach_10 or reach_10>reach_15) from walk_hex_250',
        'select origin_name,count(*) from walk_origin_hex group by origin_name',
    ],
    'service': [
        'select sum(n_food),sum(n_toilet),sum(n_wc_open),sum(n_wc_unknown),sum(n_wc_limited),sum(n_rest_pts),sum(n_categories>0) from service_hex_250',
        'select category,kind,count(*) from service_points group by category,kind',
    ],
    'barriers': [
        'select category,count(*) from barrier_lines group by category',
        'select category,count(*) from barrier_points group by category',
        'select sum(cross_n),sum(rail_cross_n),sum(gate_n),max(water_pct) from barrier_hex_250',
    ],
    'framework': [
        'select reason,count(*) from framework_walk_gaps group by reason',
        'select path_type,count(*),round(min(walk_min),2),round(max(walk_min),2) from framework_walk_paths group by path_type',
        'select rule,description from framework_method where rule like "%еш%" or rule like "%ачеств%"',
    ],
}
dirs={'walk':'walking','service':'services'}
def main_table(k):
    return {'walk':'walk_hex_250','service':'service_hex_250','barriers':'barrier_hex_250','framework':'framework_hex'}.get(k,k+'_hex_250')
def records(db, table):
    return db.execute(f'select * from {table} order by fid').fetchall()
with z.ZipFile(p) as archive, z.ZipFile(next(w.glob('*.qgz'))) as copy:
    print('PROJECT ZIP CRC',archive.testzip())
    for k,qs in queries.items():
        fn=next(n for n in archive.namelist() if n.endswith(f'kazan_{k}_250m.gpkg'))
        payload=archive.read(fn)
        p2=r/dirs.get(k,k)/f'kazan_{k}_250m.gpkg'
        if not p2.exists(): print('missing independent',p2)
        with attached(payload) as db:
            print('\nEMBEDDED',fn,'same as 11.11',payload==copy.read(fn),'integrity',db.execute('pragma integrity_check').fetchone())
            if p2.exists():
                with connect(p2) as db2:
                    print('INDEPENDENT equal grid table',records(db,main_table(k))==records(db2,main_table(k)))
                    if k=='heritage':
                        print('INDEPENDENT lookup same',records(db,'heritage_nspd_lookup')==records(db2,'heritage_nspd_lookup'))
            for q in qs:
                print(db.execute(q).fetchall())
for f in [newer/'outputs/NIR-3/01_QGIS/tourism_series.gpkg',w/'Основа.gpkg']:
    with connect(f) as db:
        for n, in db.execute('select table_name from gpkg_contents'):
            if 'local' in n.lower(): continue
            cols=[v[1] for v in db.execute(f'pragma table_info("{n}")')]
            if 'hex_id' in cols and 'geom' in cols:
                print('MOREGRID',f.name,n,db.execute(f'select count(*),count(distinct hex_id) from "{n}"').fetchone())
for doc in [home/'Desktop/вкр/НИР3.docx',Path('D:/ИТМО/НИР-3/Казань.docx')]:
    with z.ZipFile(doc) as ar:
        root=ET.fromstring(ar.read('word/document.xml'))
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    paras=[''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in root.findall('.//w:p',ns)]
    print('\nDOC',doc)
    for j,t in enumerate(paras):
        if re.search(r'4\.3|[Пп]ространственные ресурсы|градоформ|сервисн|доступност|барьер',t):
            print(j,t[:390])

files=sorted(f for f in a.glob('*.png') if re.search(r'ОКН|доступность|барьеры|Сервисная|Фактический',f.name))
canvas=Image.new('RGB',(1600,((len(files)+1)//2)*455),'white')
draw=ImageDraw.Draw(canvas)
for i,f in enumerate(files):
    with Image.open(f) as img:
        print('MAP',f.name,img.size)
        thumb=ImageOps.contain(img,(790,425))
        x0=(i%2)*800
        y0=(i//2)*455
        canvas.paste(thumb,(x0+(800-thumb.width)//2,y0+20))
        draw.text((x0+10,y0+5),str(i+1),fill='black')
canvas.save('work/map-preview.jpg',quality=88)
