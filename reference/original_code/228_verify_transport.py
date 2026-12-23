from pathlib import Path
import json,sqlite3,hashlib,zipfile,xml.etree.ElementTree as ET,sys
from qgis.core import *
app=QgsApplication([],False);app.initQgis()
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'outputs/Транспортная_основа_Казани_2026-12-06'
g=root/'gis/Kazan_Transport.gpkg';db=sqlite3.connect('file:'+g.as_posix()+'?mode=ro',uri=True)
assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
report={};p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Transport.qgz'))
for l in p.mapLayers().values():assert l.isValid(),l.name()
for (name,) in db.execute("select table_name from gpkg_contents where data_type='features'"):
 l=QgsVectorLayer(str(g)+'|layername='+name,name,'ogr');assert l.isValid()
 invalid=empty=0
 for f in l.getFeatures():
  geom=f.geometry()
  if geom.isEmpty():empty+=1
  elif not geom.isGeosValid():invalid+=1
 report[name]={'features':l.featureCount(),'empty':empty,'invalid':invalid,'crs':l.crs().authid()}
 assert empty==0 and invalid==0,(name,empty,invalid)
for k in ['roads_all','walk_candidates','drive_candidates','routes_bus','routes_tram','routes_trolleybus','routes_subway','stops','metro_entrances']:
 assert report[k]['features']>0,k
assert report['tourism_hex250_reference']['features']==11572
assert db.execute('select count(*) from route_index').fetchone()[0]==sum(report[k]['features'] for k in report if k.startswith('routes_'))
assert db.execute('select count(*) from route_members').fetchone()[0]>0
meta=json.loads((root/'sources/pbf_source.json').read_text(encoding='utf-8-sig'))
assert hashlib.sha256((root/'sources/tatarstan_republic.osm.pbf').read_bytes()).hexdigest().lower()==meta['sha256'].lower()
expected=(root/'sources/tatarstan_republic.osm.pbf.md5').read_text().split()[0]
assert hashlib.md5((root/'sources/tatarstan_republic.osm.pbf').read_bytes()).hexdigest()==expected
with zipfile.ZipFile(root/'gis/Kazan_Transport.qgz') as z:
 xml=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.qgs'))))
 sources=[e.text for e in xml.findall('.//projectlayers/maplayer/datasource')]
 assert all(s.startswith('./Kazan_Transport.gpkg') for s in sources),sources
result={'checks':'passed','layers':report,'source_hash_verified':True,'source_md5_verified':True,'project_relative_paths':True}
(root/'tables/Независимая_проверка.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
