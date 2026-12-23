from pathlib import Path
import sys,json,sqlite3,hashlib,csv,shutil,html,os
from collections import Counter
sys.path.insert(0,'C:/Users/Vlada/Documents/Codex/2026-10-28/x20/work/nir3_review_maps/services/vendor')
import osmium
from qgis.core import *
from qgis.PyQt.QtCore import QVariant,QSize
from qgis.PyQt.QtGui import QColor

ROOT=Path(__file__).resolve().parents[1]/'outputs'/'Транспортная_основа_Казани_2026-12-06'
GIS=ROOT/'gis';GIS.mkdir(exist_ok=True);(ROOT/'tables').mkdir(exist_ok=True);(ROOT/'code').mkdir(exist_ok=True)
GPKG=GIS/'Kazan_Transport.gpkg'
assert not GPKG.exists(),'Use a new output or inspect existing result before rebuilding'
app=QgsApplication([],False);app.initQgis();project=QgsProject.instance();project.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
old=Path('C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205/gis')
city=QgsVectorLayer(str(old/'tourism_series.gpkg')+'|layername=kazan_boundary','city','ogr');assert city.isValid()
citygeom=QgsGeometry.unaryUnion([f.geometry() for f in city.getFeatures()]);area=citygeom.buffer(1500,12)
tr=QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),project.crs(),project)
snapshot=json.loads((ROOT/'sources/pbf_source.json').read_text(encoding='utf-8'))
stamp=snapshot['state'].split('timestamp=')[-1].strip().replace('\\','')
B=(48.775,55.575,49.43,55.96)
def near(x,y):return B[0]<=x<=B[2] and B[1]<=y<=B[3]
def geomline(coords):
 if len(coords)<2:return None
 g=QgsGeometry.fromPolylineXY([QgsPointXY(x,y) for x,y in coords]);g.transform(tr)
 return g if g.intersects(area) and g.length()>0 else None
class Extract(osmium.SimpleHandler):
 def __init__(self):super().__init__();self.ways={};self.points=[];self.relations=[];self.localnodes=set();self.invalid=0
 def node(self,n):
  if not near(n.lon,n.lat):return
  self.localnodes.add(n.id);t=dict(n.tags)
  if t.get('public_transport') or t.get('highway') in {'bus_stop','crossing','traffic_signals'} or t.get('railway') in {'station','halt','tram_stop','subway_entrance'} or t.get('barrier') or t.get('amenity')=='parking':self.points.append(('node',n.id,n.lon,n.lat,t))
 def way(self,w):
  t=dict(w.tags)
  if not (t.get('highway') or t.get('railway') or t.get('public_transport') or t.get('amenity')=='parking'):return
  if not any(n.location.valid() and near(n.lon,n.lat) for n in w.nodes):return
  if any(not n.location.valid() for n in w.nodes):self.invalid+=1;return
  coords=[(n.lon,n.lat) for n in w.nodes];g=geomline(coords)
  if g:self.ways[w.id]={'id':w.id,'t':t,'g':g,'nodes':[n.ref for n in w.nodes]}
 def relation(self,r):
  t=dict(r.tags)
  if t.get('type')=='restriction' or t.get('route') in {'bus','trolleybus','tram','subway','light_rail'}:
   self.relations.append({'id':r.id,'t':t,'members':[(m.type,m.ref,m.role) for m in r.members]})
h=Extract();print('EXTRACT_START',flush=True)
pbf_ascii=Path(__file__).parent/'transport_source.osm.pbf'
if not pbf_ascii.exists():os.link(ROOT/'sources/tatarstan_republic.osm.pbf',pbf_ascii)
h.apply_file(str(pbf_ascii),locations=True,idx='flex_mem')
print('EXTRACTED',len(h.ways),len(h.points),len(h.relations),flush=True)
layers={};counts={};audit=[]
common=['osm_type','osm_id','name','kind','access','foot','vehicle','motor_vehicle','oneway','maxspeed','surface','sidewalk','bridge','tunnel','layer','junction','node_start','node_end','node_ids','tags_json','osm_date','selection']
def mem(key,typ,fields):
 l=QgsVectorLayer(typ+'?crs=EPSG:32639',key,'memory');p=l.dataProvider();p.addAttributes([QgsField(n,QVariant.String) for n in fields]);l.updateFields();layers[key]=l;return l
def add(l,g,a):
 f=QgsFeature(l.fields());f.setGeometry(g);f.setAttributes([str(a.get(n,'')) if a.get(n) is not None else '' for n in l.fields().names()]);assert l.dataProvider().addFeatures([f])[0]
def attrs(w,selection='raw'):
 t=w['t'];ns=w['nodes'];a={k:t.get(k,'') for k in common};a.update(osm_type='way',osm_id=w['id'],kind=t.get('highway',t.get('railway',t.get('public_transport',''))),node_start=ns[0],node_end=ns[-1],node_ids=json.dumps(ns),tags_json=json.dumps(t,ensure_ascii=False),osm_date=stamp,selection=selection);return a
for key in ['roads_all','drive_candidates','walk_candidates','rail_infrastructure']:mem(key,'LineString',common)
no={'no','private','military','permit'}
car={'motorway','motorway_link','trunk','trunk_link','primary','primary_link','secondary','secondary_link','tertiary','tertiary_link','unclassified','residential','living_street','service','track','road'}
walk={'footway','pedestrian','path','steps','living_street','residential','unclassified','service','track','tertiary','tertiary_link','corridor'}
for w in h.ways.values():
 t=w['t'];high=t.get('highway');g=w['g']
 if high:
  add(layers['roads_all'],g,attrs(w))
  permit=t.get('motorcar',t.get('motor_vehicle',t.get('vehicle',t.get('access','yes'))))
  if high in car and permit not in no:add(layers['drive_candidates'],g,attrs(w,'motorcar/vehicle/access filter; restrictions not applied'))
  fp=t.get('foot',t.get('access','yes'));explicit=t.get('foot') in {'yes','designated','permissive','official'}
  if fp not in no and t.get('motorroad')!='yes' and (explicit or high in walk or (high in {'primary','secondary','trunk','primary_link','secondary_link','trunk_link'} and t.get('sidewalk') in {'yes','both','left','right'})):
   add(layers['walk_candidates'],g,attrs(w,'walking candidate; connectivity and crossings require validation'))
 if t.get('railway') in {'tram','subway','light_rail'}:add(layers['rail_infrastructure'],g,attrs(w))
pf=['osm_type','osm_id','name','kind','public_transport','highway','railway','ref','local_ref','bus','tram','trolleybus','subway','tags_json','osm_date']
for key in ['stops','metro_entrances','crossings','barriers','parking']:mem(key,'Point',pf)
def point_record(typ,oid,g,t):
 if not g.intersects(area):return
 a={k:t.get(k,'') for k in pf};a.update(osm_type=typ,osm_id=oid,kind=t.get('public_transport',t.get('highway',t.get('railway',t.get('barrier',t.get('amenity',''))))),tags_json=json.dumps(t,ensure_ascii=False),osm_date=stamp)
 if t.get('public_transport') in {'platform','stop_position','station'} or t.get('highway')=='bus_stop' or t.get('railway') in {'station','halt','tram_stop'}:add(layers['stops'],g,a)
 if t.get('railway')=='subway_entrance':add(layers['metro_entrances'],g,a)
 if t.get('highway') in {'crossing','traffic_signals'}:add(layers['crossings'],g,a)
 if t.get('barrier'):add(layers['barriers'],g,a)
 if t.get('amenity')=='parking':add(layers['parking'],g,a)
for typ,oid,x,y,t in h.points:
 g=QgsGeometry.fromPointXY(QgsPointXY(x,y));g.transform(tr);point_record(typ,oid,g,t)
for w in h.ways.values():
 t=w['t']
 if t.get('public_transport') in {'platform','station'} or t.get('railway') in {'platform','station'} or t.get('amenity')=='parking':
  point_record('way',w['id'],w['g'].pointOnSurface(),t)
rf=['relation_id','ref','name','mode','from_name','to_name','operator','network','member_n','local_way_n','tags_json','osm_date']
for mode in ['bus','trolleybus','tram','subway','light_rail']:mem('routes_'+mode,'MultiLineString',rf)
route_rows=[];members=[];restrictions=[]
for r in h.relations:
 t=r['t'];local=[(i,ref,role) for i,(typ,ref,role) in enumerate(r['members']) if typ=='w' and ref in h.ways]
 localnode=any(typ=='n' and ref in h.localnodes for typ,ref,_ in r['members'])
 if not local and not localnode:continue
 if t.get('type')=='restriction':restrictions.append({'relation_id':r['id'],'tags_json':json.dumps(t,ensure_ascii=False),'members_json':json.dumps(r['members'],ensure_ascii=False)});continue
 mode=t.get('route');segments=[]
 for i,ref,role in local:
  if role.startswith(('stop','platform')):continue
  g=h.ways[ref]['g'].intersection(area)
  if not g.isEmpty():
   if g.isMultipart():segments.extend(g.asMultiPolyline())
   else:
    line=g.asPolyline()
    if line:segments.append(line)
 a=dict(relation_id=r['id'],ref=t.get('ref',''),name=t.get('name',''),mode=mode,from_name=t.get('from',''),to_name=t.get('to',''),operator=t.get('operator',''),network=t.get('network',''),member_n=len(r['members']),local_way_n=len(local),tags_json=json.dumps(t,ensure_ascii=False),osm_date=stamp)
 route_rows.append(a)
 for i,(typ,ref,role) in enumerate(r['members']):members.append({'relation_id':r['id'],'sequence':i,'member_type':typ,'member_id':ref,'role':role,'local_geometry':int((typ=='w' and ref in h.ways) or (typ=='n' and ref in h.localnodes))})
 if segments:add(layers['routes_'+mode],QgsGeometry.fromMultiPolylineXY(segments),a)
 else:audit.append({'relation_id':r['id'],'issue':'no line geometry in city buffer','mode':mode})
def save(l,key):
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=key;op.fileEncoding='UTF-8';op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if GPKG.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 result=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(GPKG),project.transformContext(),op);assert result[0]==QgsVectorFileWriter.NoError,(key,result)
 counts[key]=l.featureCount();print('LAYER',key,counts[key],flush=True)
for key,l in layers.items():save(l,key)
save(city,'kazan_boundary')
grid=QgsVectorLayer(str(old/'tourism_updated.gpkg')+'|layername=hex_indicators','grid','ogr');save(grid,'tourism_hex250_reference')
db=sqlite3.connect(GPKG)
def table(name,rows):
 if not rows:return
 fields=list(rows[0]);db.execute('CREATE TABLE "'+name+'" ('+','.join('"'+f+'" TEXT' for f in fields)+')');db.executemany('INSERT INTO "'+name+'" VALUES ('+','.join('?' for _ in fields)+')',[[str(r[f]) for f in fields] for r in rows]);db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description,srs_id) VALUES (?,'attributes',?,?,NULL)",(name,name,'OSM source records'))
 with open(ROOT/'tables'/(name+'.csv'),'w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
table('route_index',route_rows);table('route_members',members);table('turn_restrictions',restrictions);table('extraction_audit',audit);db.commit();assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close()
titles={'roads_all':'Все улицы и пути · исходные OSM','drive_candidates':'Автомобильные дороги · кандидаты','walk_candidates':'Пешеходная сеть · кандидаты','rail_infrastructure':'Рельсовая инфраструктура','stops':'Остановки и станции · исходные объекты','metro_entrances':'Входы в метро','crossings':'Переходы и светофоры','barriers':'Барьеры и ограничения','parking':'Парковки · точки представления','routes_bus':'Автобусные маршруты OSM','routes_trolleybus':'Троллейбусные маршруты OSM','routes_tram':'Трамвайные маршруты OSM','routes_subway':'Маршруты метро OSM','routes_light_rail':'Маршруты лёгкого рельсового транспорта OSM','kazan_boundary':'Граница Казани','tourism_hex250_reference':'Туристская сетка 250 м · исходные К, У, О'}
colors={'drive_candidates':'#b8b8b8','walk_candidates':'#c9c1ad','routes_bus':'#388b58','routes_trolleybus':'#277fbc','routes_tram':'#df842c','routes_subway':'#a44896','rail_infrastructure':'#7f658a','kazan_boundary':'#363e48'}
loaded={};root=project.layerTreeRoot()
groups={k:root.addGroup(k) for k in ['Общественный транспорт','Остановки и доступ','Дороги и пешеходные пути','Основа и исходные данные']}
order=['routes_subway','routes_tram','routes_trolleybus','routes_bus','routes_light_rail','stops','metro_entrances','crossings','barriers','parking','rail_infrastructure','walk_candidates','drive_candidates','roads_all','kazan_boundary','tourism_hex250_reference']
for key in order:
 l=QgsVectorLayer(str(GPKG)+'|layername='+key,titles[key],'ogr');assert l.isValid();loaded[key]=l
 if l.geometryType()==QgsWkbTypes.LineGeometry:l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':colors.get(key,'#aaaaaa'),'line_width':'0.65' if key.startswith('routes_') else '0.22'}))
 elif l.geometryType()==QgsWkbTypes.PointGeometry:l.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#315a78' if key=='stops' else '#ad6149','outline_style':'no','size':'1.3'}))
 else:l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'transparent','outline_color':colors.get(key,'#bbbbbb'),'outline_width':'0.45' if key=='kazan_boundary' else '0.1'}))
 l.setAbstract('OpenStreetMap contributors, ODbL; snapshot '+stamp+'. Prepared 2026-12-06. No independent official route validation. Network candidate layers are not ready routing graphs.')
 project.addMapLayer(l,False)
 group='Общественный транспорт' if key.startswith('routes_') else 'Остановки и доступ' if key in ['stops','metro_entrances','crossings','barriers','parking'] else 'Дороги и пешеходные пути' if key in ['rail_infrastructure','walk_candidates','drive_candidates'] else 'Основа и исходные данные'
 node=groups[group].addLayer(l);node.setItemVisibilityChecked(key not in {'roads_all','tourism_hex250_reference','crossings','barriers','parking','routes_light_rail','walk_candidates'})
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(city.extent(),project.crs()));project.setFilePathStorage(Qgis.FilePathType.Relative)
project.setTitle('Транспортная основа Казани · подготовлено 06.12.2026 · OSM '+stamp[:10]);assert project.write(str(GIS/'Kazan_Transport.qgz'))
settings=QgsMapSettings();settings.setDestinationCrs(project.crs());settings.setLayers([loaded[k] for k in order if k not in {'roads_all','tourism_hex250_reference','crossings','barriers','parking','routes_light_rail','walk_candidates'}]);settings.setExtent(city.extent());settings.setOutputSize(QSize(1500,1500));settings.setBackgroundColor(QColor('#faf9f6'))
job=QgsMapRendererParallelJob(settings);job.start();job.waitForFinished();assert job.renderedImage().save(str(ROOT/'Транспортная_основа_обзор.png'))
report={'prepared':'2026-12-06','osm_snapshot':stamp,'source_status':snapshot['status'],'area':'Kazan boundary from existing tourism project plus 1500 m buffer; full selected road ways retained','crs':'EPSG:32639','layers':counts,'route_relations':len(route_rows),'routes_by_mode':dict(Counter(r['mode'] for r in route_rows)),'restriction_relations':len(restrictions),'missing_way_coordinates':h.invalid,'audit':audit,'gpkg_integrity':'ok','cautions':['OSM routes not independently verified against official timetable','stops include platforms and stop positions; not deduplicated','car and walk layers are candidates, not routing-ready graphs','turn restriction relations saved but not applied','no schedules, speeds imputed, travel-time or connecting-cell calculations','line crossings do not establish connectivity; node_ids and bridge/tunnel/layer retained','tourism grid copied from 2026-12-05 release without recalculation']}
(ROOT/'tables/Проверка_комплекта.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
readme='''ТРАНСПОРТНАЯ ОСНОВА КАЗАНИ. Подготовлено 06.12.2026.
Открыть gis/Kazan_Transport.qgz в QGIS. Все пространственные слои находятся в gis/Kazan_Transport.gpkg; проект использует относительные пути. Папку можно переносить целиком.
Состояние OSM: STAMP. Статус источника: STATUS.
Охват: граница Казани из туристского проекта и буфер 1500 м. Отобранные дорожные линии сохранены целиком, чтобы не обрезать их исходные вершины; трассы общественного транспорта ограничены буфером. Связи, требующие выезда за буфер, могут быть неполными.
Слои: автомобильные дороги, пешеходные пути, исходная уличная сеть, маршруты автобусов/троллейбусов/трамваев/метро, рельсовая инфраструктура, остановочные объекты, входы метро, переходы/светофоры, барьеры, парковки. Туристская сетка 250 м и граница скопированы из принятого выпуска без пересчёта.
ВАЖНО: это подготовка исходных транспортных слоёв, а не готовая маршрутизация. Пешеходная и автомобильная сети — кандидаты по тегам OSM. Необходимо проверить связность, переходы, доступ и повороты. Ограничения поворотов сохранены таблицей turn_restrictions, но не применены. Теги access, foot, oneway, bridge, tunnel, layer и исходные node_ids сохранены; прочие теги — в tags_json.
Остановки сохранены как исходные объекты: платформы, stop_position и станции могут представлять один комплекс несколькими записями. Это не число уникальных остановок. Полигоны/линии платформ и парковок представлены точками; исходная геометрия доступна в PBF.
Маршруты OSM могут быть неполными/неактуальными. Число отношений не равно числу маршрутов: направления и варианты хранятся отдельно. Таблицы route_index и route_members сохраняют отношения и порядок участников. Геометрия маршрута — совокупность участков, а не автоматически связная линия поездки.
Независимая сверка с официальной маршрутной сетью не выполнена. Источник для проверки: https://kazantransport.ru/ . GTFS, расписания, интервалы, ожидание и время пересадок не добавлены. Связующие туристские ячейки и время проезда не рассчитывались.
sources/ — региональный исходный PBF, дата и происхождение; code/ — скрипты. tables/Проверка_комплекта.json — количества и ограничения. Обзор PNG — для быстрой проверки, редактируемый результат — QGIS.
Источник: © OpenStreetMap contributors, ODbL https://www.openstreetmap.org/copyright . Региональная выгрузка OpenStreetMap France: https://download.openstreetmap.fr/extracts/russia/volga_federal_district/ . Производная база распространяется с указанием ODbL; см. https://opendatacommons.org/licenses/odbl/1-0/ .
'''.replace('STAMP',stamp).replace('STATUS',snapshot['status'])
(ROOT/'00_ПРОЧИТАТЬ.txt').write_text(readme,encoding='utf-8')
rows=''.join('<tr><td>'+html.escape(titles[k])+'</td><td>'+str(v)+'</td></tr>' for k,v in counts.items())
(ROOT/'00_Открыть_комплект.html').write_text('<!doctype html><meta charset="utf-8"><title>Транспортная основа Казани</title><style>body{font:16px Arial;max-width:1000px;margin:40px auto;background:#faf9f6;color:#243646}table{border-collapse:collapse}td{padding:8px;border-bottom:1px solid #ccc}pre{white-space:pre-wrap;line-height:1.5}img{width:100%}</style><h1>Транспортная основа Казани</h1><p><a href="gis/Kazan_Transport.qgz">Открыть проект QGIS</a> · <a href="gis/Kazan_Transport.gpkg">GeoPackage со слоями</a></p><p>Подготовлено 06.12.2026. Снимок OSM: '+html.escape(stamp)+'</p><img src="Транспортная_основа_обзор.png"><table>'+rows+'</table><pre>'+html.escape(readme)+'</pre>',encoding='utf-8')
for file in ['build_transport.py','fetch_pbf.py']:shutil.copy2(Path(__file__).parent/file,ROOT/'code'/file)
print('BUILD_COMPLETE',json.dumps(report,ensure_ascii=False),flush=True)
