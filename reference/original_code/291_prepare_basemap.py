from pathlib import Path
import json,requests,sqlite3,gzip,math,hashlib
from concurrent.futures import ThreadPoolExecutor
from qgis.core import *
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parents[1]
a=QgsApplication([],False);a.initQgis();p=QgsProject.instance();assert p.read(str(BASE/'outputs/Кингисепп_карты_единый_стиль_v8/gis/Кингисепп_единый_стиль.qgz'))
layout=next(l for l in p.layoutManager().layouts() if l.name()=='04_Туристский_каркас')
tilejson=json.load(open(ROOT/'openmaptiles_tilejson.json',encoding='utf8'));url=tilejson['tiles'][0]
tiles=set();views=[];half=20037508.342789244
for i in layout.items():
 if not isinstance(i,QgsLayoutItemMap):continue
 e=QgsCoordinateTransform(i.crs(),QgsCoordinateReferenceSystem('EPSG:3857'),p).transformBoundingBox(i.extent());z=QgsVectorTileUtils.scaleToZoomLevel(i.scale(),0,14)
 n=2**z
 x0=math.floor((e.xMinimum()+half)/(2*half)*n);x1=math.floor((e.xMaximum()+half)/(2*half)*n)
 y0=math.floor((half-e.yMaximum())/(2*half)*n);y1=math.floor((half-e.yMinimum())/(2*half)*n)
 tiles.update((z,x,y)for x in range(x0,x1+1)for y in range(y0,y1+1));views.append(dict(view=i.id(),zoom=z,extent3857=e.toString()))
assert len(tiles)<3000
cache=ROOT/'tile_cache';cache.mkdir(exist_ok=True)
def get(k):
 z,x,y=k;f=cache/f'{z}_{x}_{y}.pbf'
 if not f.exists():
  r=requests.get(url.format(z=z,x=x,y=y),timeout=45,headers={'User-Agent':'KingiseppNIRCartography/1.0'});r.raise_for_status();f.write_bytes(r.content)
 return k,f.read_bytes()
with ThreadPoolExecutor(max_workers=4)as pool:results=list(pool.map(get,sorted(tiles)))
assert sum(len(b)for _,b in results)<50*1024*1024
db=ROOT/'OpenFreeMap_Kingisepp.mbtiles';con=sqlite3.connect(db);con.execute('CREATE TABLE IF NOT EXISTS metadata (name TEXT,value TEXT)');con.execute('CREATE TABLE IF NOT EXISTS tiles (zoom_level INTEGER,tile_column INTEGER,tile_row INTEGER,tile_data BLOB,PRIMARY KEY (zoom_level,tile_column,tile_row))');con.execute('DELETE FROM metadata')
meta={'name':'OpenFreeMap Positron — Kingisepp print viewports','format':'pbf','minzoom':str(min(z for z,x,y in tiles)),'maxzoom':str(max(z for z,x,y in tiles)),'type':'baselayer','version':'1.0','attribution':'© OpenMapTiles; © OpenStreetMap contributors; OpenFreeMap','json':json.dumps({'vector_layers':tilejson.get('vector_layers',[])})}
con.executemany('INSERT INTO metadata VALUES (?,?)',meta.items())
for(z,x,y),b in results:con.execute('INSERT OR REPLACE INTO tiles VALUES (?,?,?,?)',(z,x,2**z-1-y,b if b[:2]==b'\x1f\x8b' else gzip.compress(b)))
con.commit();con.close()
record=dict(provider='OpenFreeMap',data='OpenStreetMap / OpenMapTiles',style_url='https://tiles.openfreemap.org/styles/positron',tilejson_url='https://tiles.openfreemap.org/planet',tile_url=url,views=views,tiles=len(tiles),bytes=sum(len(b)for _,b in results),parallel_requests=4,policy='https://openfreemap.org/quick_start/',allowed_download_limit_tiles=3000,allowed_download_limit_bytes=50*1024*1024,captured='2026-12-10',analytical_data_changed=False,sha256=hashlib.sha256(db.read_bytes()).hexdigest())
(ROOT/'basemap_provenance.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(record,ensure_ascii=False),flush=True)
