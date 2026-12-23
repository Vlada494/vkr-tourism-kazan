import json
import xml.etree.ElementTree as ET
from pathlib import Path

root=Path('work/l23_osm')
metro=ET.parse(root/'metro.osm').find('node[@id="9022338986"]')
assert metro.find('tag[@k="station"]').get('v')=='subway'
assert metro.find('tag[@k="name"]').get('v')=='Проспект Победы'
beach=ET.parse(root/'beach_marker.osm')
rel=beach.find('relation[@id="3868277"]')
assert rel.find('tag[@k="name"]').get('v')=='Локомотив'
assert rel.find('tag[@k="leisure"]').get('v')=='beach_resort'
nodes={n.get('id'):[float(n.get('lon')),float(n.get('lat'))] for n in beach.findall('node')}
members=rel.findall('member')
assert all(m.get('role')=='outer' and m.get('type')=='way' for m in members)
pending=[[n.get('ref') for n in beach.find(f'way[@id="{m.get("ref")}"]').findall('nd')] for m in members]
polys=[]
while pending:
    ring=pending.pop(0)
    while ring[0]!=ring[-1]:
        candidates=[i for i,r in enumerate(pending) if ring[-1] in (r[0],r[-1])]
        assert len(candidates)==1
        line=pending.pop(candidates[0])
        ring+=(line if line[0]==ring[-1] else line[::-1])[1:]
    polys.append([[nodes[k] for k in ring]])
output={'type':'FeatureCollection','features':[
    {'type':'Feature','properties':{'place_id':'metro_prospect','osm':'node/9022338986','version':metro.get('version'),
      'official':'https://kazanmetro.ru/metro/'},'geometry':{'type':'Point','coordinates':[float(metro.get('lon')),float(metro.get('lat'))]}},
    {'type':'Feature','properties':{'place_id':'lokomotiv','osm':'relation/3868277','version':rel.get('version'),
      'official':'https://visit-tatarstan.com/places/camping/plyazh-lokomotiv/'},'geometry':{'type':'MultiPolygon','coordinates':polys}},
]}
dst=Path('outputs/NIR3_LOCAL_STAGE2_3/04_Код/Источники/geometry_l23.geojson')
dst.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
