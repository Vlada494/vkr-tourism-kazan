from pathlib import Path
import requests,json,hashlib,xml.etree.ElementTree as ET
from shapely.geometry import Polygon,LineString,mapping
ROOT=Path(__file__).resolve().parent
url='https://api.openstreetmap.org/api/0.6/map?bbox=28.565,59.300,28.674,59.405'
f=ROOT/'osm_full_city.osm'
if not f.exists():
 r=requests.get(url,timeout=90,headers={'User-Agent':'Kingisepp-academic-cartography/1.0'})
 r.raise_for_status();f.write_bytes(r.content)
root=ET.parse(f).getroot()
nodes={int(n.attrib['id']):(float(n.attrib['lon']),float(n.attrib['lat'])) for n in root.findall('node')}
roads=[];buildings=[];parks=[];water=[];rivers=[]
def feat(g,**p):return dict(type='Feature',geometry=mapping(g),properties=p)
for w in root.findall('way'):
 t={v.attrib['k']:v.attrib['v'] for v in w.findall('tag')};ids=[int(n.attrib['ref']) for n in w.findall('nd')]
 if any(i not in nodes for i in ids) or len(ids)<2:continue
 cs=[nodes[i] for i in ids];props=dict(osm_way=w.attrib['id'])
 if t.get('highway') and t['highway'] not in ['proposed','construction']:
  roads.append(feat(LineString(cs),**props,highway=t['highway']))
 if t.get('waterway') in ['river','stream','canal']:rivers.append(feat(LineString(cs),**props))
 if len(cs)<4 or cs[0]!=cs[-1]:continue
 g=Polygon(cs)
 if not g.is_valid: g=g.buffer(0)
 if g.is_empty:continue
 if t.get('building'):buildings.append(feat(g,**props))
 if t.get('leisure') in ['park','garden'] or t.get('landuse') in ['forest','recreation_ground'] or t.get('natural')=='wood':parks.append(feat(g,**props))
 if t.get('natural')=='water' or t.get('waterway')=='riverbank':water.append(feat(g,**props))
for n,fs in [('roads',roads),('buildings',buildings),('parks',parks),('water',water),('waterways',rivers)]:
 (ROOT/(n+'.geojson')).write_text(json.dumps(dict(type='FeatureCollection',features=fs),ensure_ascii=False),encoding='utf8')
record=dict(url=url,captured='2026-12-10',bbox=[28.565,59.300,28.674,59.405],bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),attribution='© OpenStreetMap contributors',license='ODbL 1.0',license_url='https://www.openstreetmap.org/copyright',counts=dict(roads=len(roads),buildings=len(buildings),parks=len(parks),water=len(water),waterways=len(rivers)),use='Background only. No recalculation of analytical fields or networks.')
(ROOT/'basemap_source.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(record,ensure_ascii=False))
