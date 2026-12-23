from pathlib import Path
import json,sqlite3,shutil
from collections import Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
W=Path(__file__).parent;ROOT=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';OUT=ROOT/'Карта';OUT.mkdir(exist_ok=True);(OUT/'gis').mkdir(exist_ok=True);(OUT/'code').mkdir(exist_ok=True)
DEST=OUT/'gis/Kazan_Tourism_Final.gpkg';assert not DEST.exists()
old=W.parent/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07/gis/Kazan_Tourism_Final.gpkg';shutil.copy2(old,DEST)
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
def load(file,key):
 l=QgsVectorLayer(str(file)+'|layername='+key,key,'ogr');assert l.isValid();return l
def save(mem,key):
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=key;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
 r=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(DEST),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
metrics=load(ROOT/'gis/Kazan_Real_Path_Scenarios.gpkg','hex_scenario_metrics');base=load(ROOT/'gis/Kazan_Tourism_Boundary.gpkg','hex_all');oldmetrics=load(old,'hex_metrics');services={f['hex_id']:f for f in oldmetrics.getFeatures()}
allmem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','hex_metrics','memory');allmem.dataProvider().addAttributes(list(oldmetrics.fields()));allmem.updateFields();fs=[];counts=Counter()
servicefields=['n_food','n_toilet','n_wc_open','n_wc_unknown','n_wc_limited','n_rest_pts','rest_area_m2','n_categories']
for f in metrics.getFeatures():
 hid=f['hex_id'];s=services[hid];tour=int(f['tourism']);connector=int(f['walk_connector']);included=int(f['walk_included']);a={k:f[k] for k in ['hex_id','K','U','O']};a.update(tourism=tour,connector=connector,included=included,path_m=float(f['walk_m']),component_id=None,status='tourism' if tour else 'connector' if connector else 'official_only' if int(f['O']) else 'no_evidence')
 for k in servicefields:a[k]=s[k]
 nf=QgsFeature(allmem.fields());nf.setGeometry(f.geometry());nf.setAttributes([a.get(n) for n in allmem.fields().names()]);fs.append(nf);counts[a['status']]+=1
assert allmem.dataProvider().addFeatures(fs)[0];allmem.updateExtents();save(allmem,'hex_metrics')
for key,expr in [('tourism_hex','tourism=1'),('connector_hex','connector=1'),('included_hex','included=1'),('official_only_hex','included=0 AND K=0 AND U=0 AND O>0')]:
 l=load(DEST,'hex_metrics');l.setSubsetString(expr);save(l,key)
included=load(DEST,'included_hex');union=QgsGeometry.unaryUnion([f.geometry() for f in included.getFeatures()]);mem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','extent','memory');g=QgsGeometry(union);g.convertToMultiType();f=QgsFeature();f.setGeometry(g);assert mem.dataProvider().addFeatures([f])[0];save(mem,'walk15_extent')
paths=load(ROOT/'gis/Kazan_Real_Path_Scenarios.gpkg','walk_paths');mem=QgsVectorLayer('MultiLineString?crs=EPSG:32639','paths','memory');mem.dataProvider().addAttributes(list(paths.fields())+[QgsField('minutes_model',QVariant.Double)]);mem.updateFields();features=[]
for f in paths.getFeatures():
 assert float(f['distance_m'])<=1125.001;nf=QgsFeature(mem.fields());nf.setGeometry(f.geometry());nf.setAttributes(f.attributes()+[float(f['distance_m'])/75]);features.append(nf)
assert mem.dataProvider().addFeatures(features)[0];save(mem,'walk15_paths')
for key in ['all_places_points','all_places_lines','all_places_areas']:save(load(ROOT/'gis/Kazan_Tourism_Boundary.gpkg',key),key)
# Raw ledgers remain attached to the final GeoPackage, including every unlocalized/contextual record.
db=sqlite3.connect(DEST);source=sqlite3.connect(ROOT/'gis/Kazan_Tourism_Boundary.gpkg')
for name in ['review_source_ledger','program_source_ledger','geometry_recovery']:
 sql=source.execute('select sql from sqlite_master where name=?',(name,)).fetchone()[0];db.execute('DROP TABLE IF EXISTS '+name);db.execute(sql);rows=source.execute('select * from '+name).fetchall();db.executemany('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in rows[0])+')',rows);db.execute('DELETE FROM gpkg_contents WHERE table_name=?',(name,));db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description,srs_id) VALUES (?,'attributes',?,?,NULL)",(name,name,'Complete source-to-map accounting'))
db.commit();assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close();source.close()
report={'tourist_hexes':counts['tourism'],'connector_hexes':counts['connector'],'total_hexes':counts['tourism']+counts['connector'],'official_only_hexes':counts['official_only'],'paths':len(features),'area_km2':union.area()/1e6}
(ROOT/'Показатели_итогового_каркаса.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
print(json.dumps(report,ensure_ascii=False),flush=True)
