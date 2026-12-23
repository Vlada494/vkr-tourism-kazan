from pathlib import Path
import sqlite3 as sql, json, zipfile, xml.etree.ElementTree as E
from PIL import Image, ImageOps

h=Path.home()
x=h/'Documents/Codex/2026-10-28/x20'
w=x/'work'
a=w/'nir3_review_maps'
b=w/'nir3_city_basemap/rendered/01 Карты на сетке 250 м/Пространственная оценка'
f=Path('D:/ИТМО/НИР-3/QGIS/Казань_НИР3_все_результаты.qgz')
items=dict(
    heritage=('heritage','kazan_heritage_250m.gpkg'),
    walk=('walking','kazan_walk_250m.gpkg'),
    transport=('transport','kazan_transport_250m.gpkg'),
    service=('services','kazan_service_250m.gpkg'),
    barrier=('barriers','kazan_barriers_250m.gpkg'),
)
queries={
    'heritage':[
        'select historic_pct>0,count(*),sum(n_okn),sum(n_federal),sum(n_regional),sum(n_local),sum(n_forming),sum(n_culture),sum(n_okn>0),sum(n_culture>0) from heritage_hex_250 group by historic_pct>0',
        'select hex_id,n_okn,n_federal,n_regional,n_local,n_forming,n_culture,round(historic_pct,1) from heritage_hex_250 order by n_okn desc,hex_id limit 14',
        'select hex_id,n_culture,n_museum,n_theatre,n_gallery,n_arts,round(historic_pct,1) from heritage_hex_250 order by n_culture desc,hex_id limit 10',
        'select name,category,address,hex_id from heritage_okn where hex_id in (select hex_id from heritage_hex_250 order by n_okn desc,hex_id limit 3) order by hex_id,name',
        'select name,kind_name,hex_id from heritage_cultural_sites where hex_id in (select hex_id from heritage_hex_250 order by n_culture desc,hex_id limit 5) order by hex_id,name',
        'select sum(territories_pct>0),sum(zones_pct>0),sum(historic_pct>0) from heritage_hex_250',
        'select border_type,count(*) from heritage_protection_zones group by border_type',
        '''select record,name,address,hex_id from heritage_okn where lower(replace(name||' '||ifnull(address,''),'У','у')) like '%утрачен%' or name like '%УТРАЧЕН%' limit 18''',
    ],
    'walk':[
        'select origin_name,sum(time_class<=5),sum(time_class<=10),sum(time_class<=15),round(max(walk_min),1) from walk_origin_hex group by origin_name',
        'select has_anchor,count(*),sum(reach_10=0),sum(reach_10 between 1 and 5),sum(reach_10 between 6 and 10),sum(reach_10 between 11 and 15),sum(reach_10 between 16 and 22) from walk_hex_250 group by has_anchor',
    ],
    'transport':[
        'select stop_band,count(*) from transport_hex_250 group by stop_band',
        'select metro_band,count(*) from transport_hex_250 group by metro_band',
        'select count(*) from transport_hex_250 where stop_band in (1,2) and metro_band=4',
        'select metro_name,count(*) from transport_hex_250 where metro_band in (1,2) group by metro_name order by count(*) desc',
        'select hex_id,walk_stop_min,walk_metro_min,stop_name,metro_name,routes_10_n from transport_hex_250 where hex_id in (select hex_id from walk.walk_origin_hex where walk_min<0.8) order by hex_id',
    ],
    'service':[
        'select s.hex_id,n_food,n_toilet,n_wc_open,n_wc_unknown,n_rest_pts,round(rest_area_pct,1),round(h.historic_pct,1) from service_hex_250 s join heritage.heritage_hex_250 h using(hex_id) order by n_food desc,hex_id limit 12',
        'select h.historic_pct>0,count(*),sum(n_food),sum(n_toilet),sum(n_wc_open),sum(n_categories=3),sum(n_categories>0),sum(rest_area_m2>0) from service_hex_250 s join heritage.heritage_hex_250 h using(hex_id) group by h.historic_pct>0',
        'select s.hex_id,s.name,s.kind from service_points s where s.category="food" and s.hex_id in (select hex_id from service_hex_250 order by n_food desc,hex_id limit 2) order by s.hex_id,s.name limit 40',
        'select name,round(area_m2),hex_id from service_rest_areas where name is not null order by area_m2 desc limit 16',
    ],
    'barrier':[
        'select category,name,count(*) from barrier_lines where name like "%Миллениум%" or name like "%Кремлёвск%" or name like "%Кремлевск%" or name like "%Адмиралтейск%" group by category,name',
        'select name,round(area_m2) from barrier_water where name like "%Казанка%" or name like "%Кабан%" or name like "%Булак%"',
        'select sum(major_m>0),sum(rail_m>0),sum(water_pct>0),sum(cross_n>0),sum(rail_cross_n>0),sum(steps_n>0) from barrier_hex_250',
        'select category,count(*),sum(access is not null and access!=""),sum(foot is not null and foot!=""),sum(wheelchair is not null and wheelchair!="") from barrier_points group by category',
    ]
}
for k,(folder,name) in items.items():
    f2=a/folder/name
    with sql.connect(f2.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        for alias in ('heritage','walk'):
            fo,fn=items[alias]
            db.execute(f'attach database ? as {alias}',((a/fo/fn).as_uri()+'?mode=ro&immutable=1',))
        print('\n',k,f2.is_file(),db.execute('pragma integrity_check').fetchone())
        for q in queries[k]:
            print(q,'\n',db.execute(q).fetchall())

with zipfile.ZipFile(f) as ar:
    root=E.fromstring(ar.read(next(n for n in ar.namelist() if n.endswith('.qgs'))))
    for lay in root.findall('./Layouts/Layout'):
        if not lay.get('name','').startswith('Пространственная оценка'):continue
        print('LAYOUT',lay.get('name'))
        for item in lay.findall('LayoutItem'):
            if item.get('type')=='65639':
                print(' LABEL',item.get('labelText',''))
            if item.find('Extent') is not None:
                print(' EXTENT',item.find('Extent').attrib,[e.text for e in item.findall('LayerSet/Layer')])
for p in b.glob('*.png'):
    with Image.open(p) as im:
        ImageOps.contain(im.convert('RGB'),(1400,1350)).save(Path('work')/('p1-ref-'+p.stem.removeprefix('НИР-3_')+'.jpg'),quality=90)
