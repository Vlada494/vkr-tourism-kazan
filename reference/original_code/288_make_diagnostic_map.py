from pathlib import Path
import json,math,shutil,hashlib,csv,sqlite3,gzip,zipfile,html
from concurrent.futures import ThreadPoolExecutor
import requests
from shapely.geometry import shape,mapping,Polygon
from shapely.ops import transform,unary_union
from pyproj import Transformer
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase,QFontMetrics,QPolygonF
from qgis.PyQt.QtCore import QPointF

B=Path(__file__).resolve().parents[2];W=Path(__file__).resolve().parent/'map';W.mkdir(exist_ok=True)
SRC=B/'outputs/Кингисепп_этапы_алгоритма_2026-12-11'
V9=B/'outputs/Кингисепп_четыре_карты_картографическая_подложка_v9'
OUT=B/'outputs/Кингисепп_сводная_диагностическая_карта_2026-12-11'
for d in ['gis','maps','audit','sources','code']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
inputs=[p for r in [SRC,V9] for p in r.rglob('*') if p.is_file()]
before={str(p):sha(p)for p in inputs}
TM=Transformer.from_crs(4326,32635,always_xy=True).transform
LL=Transformer.from_crs(32635,4326,always_xy=True).transform
data=json.loads((SRC/'gis/07_Гексагоны_диагностики.geojson').read_text(encoding='utf-8'))
ORDER=['T','P','M','K','O']
COLORS={'T':'#557D96','P':'#4C8D7D','M':'#C39132','K':'#B75F50','O':'#7D8193'}
NAMES={'T':'Туристская представленность','P':'Расчётный потенциал','M':'Практики жителей','K':'Датированные помехи','O':'Условия и режимы занятий'}
parts=[];tests=[]
# The Kazan equal-area sector construction, with the Kingisepp metric CRS.
for f in data['features']:
 g=transform(TM,shape(f['geometry']));types=[k for k in ORDER if f['properties'][k]]
 if not types:continue
 x,y=g.centroid.x,g.centroid.y
 def wedge(a,b):
  if b-a>359.999999:return g
  steps=max(1,math.ceil((b-a)/5));angles=[a+(b-a)*i/steps for i in range(steps+1)]
  return g.intersection(Polygon([(x,y)]+[(x+1500*math.cos(math.radians(t)),y+1500*math.sin(math.radians(t)))for t in angles]+[(x,y)]))
 cuts=[0.]
 for n in range(1,len(types)):
  lo,hi=cuts[-1],360.
  for _ in range(32):
   mid=(lo+hi)/2
   if wedge(0,mid).area<g.area*n/len(types):lo=mid
   else:hi=mid
  cuts.append((lo+hi)/2)
 cuts.append(360.);gs=[]
 for j,k in enumerate(types):
  gg=wedge(cuts[j],cuts[j+1]);assert gg.is_valid and not gg.is_empty
  err=abs(gg.area/g.area-1/len(types));assert err<1e-6
  parts.append(dict(type='Feature',geometry=mapping(transform(LL,gg)),properties=dict(hex_id=f['properties']['hex_id'],zone=k,zone_name=NAMES[k],zone_n=len(types),presence=1,meaning='Равная доля ячейки означает наличие признака, не интенсивность и не площадь его распространения')))
  gs.append(gg)
 tests.append(dict(hex_id=f['properties']['hex_id'],parts=len(gs),max_equal_area_error=max(abs(q.area/g.area-1/len(types))for q in gs),symmetric_difference_m2=unary_union(gs).symmetric_difference(g).area))
(OUT/'gis/Секторы_пяти_признаков.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=parts),ensure_ascii=False,indent=2),encoding='utf-8')
for src,name in [(SRC/'gis/07_Гексагоны_диагностики.geojson','Гексагоны_250м.geojson'),(SRC/'gis/10_Исходный_каркас_без_изменений.geojson','Исходный_каркас.geojson'),(V9/'gis/city_boundary.geojson','Граница_поселения.geojson')]:shutil.copy2(src,OUT/'gis'/name)
shutil.copy2(SRC/'tables/09_Диагностика_пяти_признаков_по_гексагонам.csv',OUT/'sources/Диагностика_гексагонов.csv')
shutil.copy2(SRC/'tables/18_Реестр_ограничений_по_действиям.csv',OUT/'sources/Ограничения_по_действиям.csv')
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for f in ['arial.ttf','arialbd.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();assert p.read(str(V9/'gis/Кингисепп_четыре_карты.qgz'))
oldbg=next(l for l in p.mapLayers().values() if isinstance(l,QgsVectorTileLayer))
bg_renderer=oldbg.renderer().clone();p.clear();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32635'))
def load(file,name):
 l=QgsVectorLayer(str(OUT/'gis'/file),name,'ogr');assert l.isValid(),file;l.setLabelsEnabled(False);p.addMapLayer(l);return l
def fill(c,o='transparent',w=.1):return QgsFillSymbol.createSimple(dict(color=c,outline_color=o,outline_width=str(w),outline_style='no' if o=='transparent' else 'solid'))
def line(c,w):return QgsLineSymbol.createSimple(dict(line_color=c,line_width=str(w)))
def style(l,s):l.setRenderer(QgsSingleSymbolRenderer(s));return l
city=style(load('Граница_поселения.geojson','Граница поселения'),fill('transparent','#8e8e8e',.25))
grid=style(load('Гексагоны_250м.geojson','Сетка 250 м'),fill('transparent','185,195,190,75',.055))
border=style(load('Исходный_каркас.geojson','Исходная граница туристского каркаса'),fill('transparent','#426F68',.55))
sectors=load('Секторы_пяти_признаков.geojson','Пять признаков · равновеликие секторы');cats=[]
for k in ORDER:cats.append(QgsRendererCategory(k,fill(COLORS[k],'#FFFFFF',.11),NAMES[k]))
sectors.setRenderer(QgsCategorizedSymbolRenderer('zone',cats));sectors.setOpacity(.73)
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Кингисепп_сводная_диагностика');layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
def txt(x,y,w,h,t,size=9,bold=False):
 i=QgsLayoutItemLabel(layout);i.setText(t);f=QFont('Arial');f.setPointSizeF(size);f.setBold(bold);i.setFont(f);i.setMargin(0);i.setFontColor(QColor('#26392f'));layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def box(x,y,w,h,s):
 i=QgsLayoutItemShape(layout);i.setSymbol(s);layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def mapitem(x,y,w,h,e,key):
 m=QgsLayoutItemMap(layout);m.setId(key);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#939393'));m.zoomToExtent(e);return m
focus=unary_union([transform(TM,shape(f['geometry'])) for f in data['features'] if any(f['properties'][k] for k in ['T','M','K','P'])])
ext=QgsRectangle(*focus.bounds);ext.grow(180)
ce=QgsCoordinateTransform(city.crs(),p.crs(),p).transformBoundingBox(city.extent());ce.grow(max(ce.width(),ce.height())*.025)
txt(8,3,404,10,'Диагностика туристского каркаса Кингисеппа',12)
overview=mapitem(8,17,96,230,ce,'city_overview');detail=mapitem(112,17,300,230,ext,'detail')
ind=QgsLayoutItemMapOverview('Рамка увеличения',overview);ind.setLinkedMap(detail);ind.setFrameSymbol(fill('transparent','#444444',.4));overview.overviews().addOverview(ind)
# Expand the offline cartographic basemap for these exact viewports, keeping the previous snapshot.
tilejson=json.loads((B/'work/kingisepp_v9/openmaptiles_tilejson.json').read_text(encoding='utf-8'));url=tilejson['tiles'][0]
db=OUT/'gis/OpenFreeMap_Kingisepp.mbtiles';shutil.copy2(V9/'gis/OpenFreeMap_Kingisepp.mbtiles',db)
con=sqlite3.connect(db);available={(z,x,2**z-1-y)for z,x,y in con.execute('SELECT zoom_level,tile_column,tile_row FROM tiles')}
needed=set();views=[];half=20037508.342789244
for m in [overview,detail]:
 e=QgsCoordinateTransform(m.crs(),QgsCoordinateReferenceSystem('EPSG:3857'),p).transformBoundingBox(m.extent());z=QgsVectorTileUtils.scaleToZoomLevel(m.scale(),0,14);n=2**z
 x0=math.floor((e.xMinimum()+half)/(2*half)*n);x1=math.floor((e.xMaximum()+half)/(2*half)*n);y0=math.floor((half-e.yMaximum())/(2*half)*n);y1=math.floor((half-e.yMinimum())/(2*half)*n)
 needed.update((z,x,y)for x in range(x0,x1+1)for y in range(y0,y1+1));views.append(dict(view=m.id(),zoom=z,extent3857=e.toString(),scale=m.scale()))
missing=needed-available;assert len(needed)<3000
cache=B/'work/kingisepp_v9/tile_cache'
def get(k):
 z,x,y=k;f=cache/f'{z}_{x}_{y}.pbf'
 if f.exists():return k,f.read_bytes()
 r=requests.get(url.format(z=z,x=x,y=y),timeout=45,headers={'User-Agent':'KingiseppNIRDiagnosticMap/1.0'});r.raise_for_status();return k,r.content
with ThreadPoolExecutor(max_workers=4)as pool:downloaded=list(pool.map(get,sorted(missing)))
assert sum(len(b)for _,b in downloaded)<50*1024*1024
for (z,x,y),b in downloaded:con.execute('INSERT OR REPLACE INTO tiles VALUES (?,?,?,?)',(z,x,2**z-1-y,b if b[:2]==b'\x1f\x8b' else gzip.compress(b)))
zs=[r[0]for r in con.execute('SELECT DISTINCT zoom_level FROM tiles')]
for key,val in [('minzoom',str(min(zs))),('maxzoom',str(max(zs)))]:con.execute('UPDATE metadata SET value=? WHERE name=?',(val,key))
con.commit();present={(z,x,2**z-1-y)for z,x,y in con.execute('SELECT zoom_level,tile_column,tile_row FROM tiles')};assert needed<=present
con.close()
uri=QgsDataSourceUri();uri.setParam('type','mbtiles');uri.setParam('url',str(db))
bg=QgsVectorTileLayer(bytes(uri.encodedUri()).decode(),'Подложка OSM · OpenFreeMap Positron');assert bg.isValid();bg.setRenderer(bg_renderer);bg.setLabelsEnabled(False);p.addMapLayer(bg)
for m in [overview,detail]:m.setLayers([border,sectors,city,grid,bg]);m.setKeepLayerSet(True)
txt(8,252,404,7,'Признаки в гексагонах 250 м',10,True)
legend_order=['T','M','K','P','O']
legend_text={'T':'Туристская\nпредставленность','M':'Практики жителей','K':'Датированные\nпомехи','P':'Расчётный\nпотенциал','O':'Условия и режимы\nзанятий (О)'}
for j,k in enumerate(legend_order):
 x=8+j*80.8;box(x,264,9,4,fill(COLORS[k]));txt(x+12,259,66.8,13,legend_text[k],8.5)
item=QgsLayoutItemPolyline(QPolygonF([QPointF(8,277),QPointF(17,277)]),layout);item.setSymbol(line('#426F68',.55));layout.addLayoutItem(item)
txt(20,272,120,11,'Исходная граница каркаса',8.5)
box(149,275,9,4,fill('transparent','#b9c3be',.1));txt(161,272,245,11,'Нет локализованного основания в использованном корпусе',8.2)
txt(8,283,404,7,'Равные секторы показывают наличие признаков, а не их частоту. О относится к конкретному занятию;\nактуальность датированного режима требует проверки и не означает запрета всей территории.',7.3)
txt(8,291,404,5,'Диагностика: 11.12.2026. Подложка: OpenFreeMap · © OpenMapTiles · © OpenStreetMap contributors',6.8)
p.layoutManager().addLayout(layout);p.setTitle('Кингисепп — сводная диагностика по казанской схеме');p.setFilePathStorage(Qgis.FilePathType.Relative)
assert p.write(str(OUT/'gis/Кингисепп_сводная_диагностика.qgz'))
stem='Кингисепп_сводная_диагностика_250м'
ex=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
assert ex.exportToImage(str(OUT/'maps'/(stem+'.png')),png)==QgsLayoutExporter.Success
assert ex.exportToPdf(str(OUT/'maps'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
preview=QgsLayoutExporter.ImageExportSettings();preview.dpi=110;assert ex.exportToImage(str(OUT/'maps/Предпросмотр.png'),preview)==QgsLayoutExporter.Success
assert before=={str(p):sha(p)for p in inputs}
record=dict(date='2026-12-11',source_files_checked=len(before),sources_unchanged=True,source_hexes=len(data['features']),colored_hexes=len(tests),sector_features=len(parts),equal_area_sectors=True,max_partition_error_m2=max(t['symmetric_difference_m2']for t in tests),zone_counts={k:sum(f['properties'][k]for f in data['features'])for k in ORDER},boundary_unchanged=sha(OUT/'gis/Исходный_каркас.geojson')==sha(SRC/'gis/10_Исходный_каркас_без_изменений.geojson'),object_labels=False,basemap_labels=False,cartographic_style='OpenFreeMap Positron / OpenMapTiles / OSM',tiles_required=len(needed),tiles_added=len(downloaded),tile_snapshot=url,views=views,legend_explains_conditional_restrictions=True,student_project_used=False,classification_recalculated=False)
(OUT/'audit/Проверка_карты.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'audit/Сохранность_входных_файлов.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
notes='''Сводная карта пяти независимых диагностических признаков по казанской схеме. Расчётные данные из выпуска «Кингисепп_этапы_алгоритма_2026-12-11» не изменялись. Равновеликие секторы делят ячейку между присутствующими признаками; их площади не показывают частоту или силу явлений. Палитра и алгоритм секторов взяты из казанского комплекта: Т — синий, П — зелёный, М — охристый, К — красно-коричневый, О — серый.

Т: 22 ячейки с O/K/U; М: 23 ячейки зарегистрированных частых практик трёх геопривязанных территорий; К: один датированный случай у общей точки автостанции (не утверждение нынешнего дефекта и не установленная туристская причина); П: 18 ячеек (8 исходных связующих внутри и 10 внешних кандидатов); О: 128 ячеек контекста известной акватории и условного режима водного занятия, включая 4 полностью водные ячейки без зарегистрированного допустимого пешеходного моста. О не означает действующий универсальный запрет на всю ячейку, прогулку по берегу или посещение наследия. Текущая применимость датированного ледового режима не установлена.

Зона Т и исходная граница различаются: наличие О/К/У достаточно для Т, но исходный контур v7 построен по К/У и сетевым соединениям. Он сохранён без расширения. Сетка 250 м между противоположными сторонами; метрика EPSG:32635, выходные GeoJSON WGS84. Сохранены исходные идентификаторы ячеек. Культурные кандидаты и связи не являются существующими экскурсиями. Студенческий проект не использован.

Неокрашенная ячейка означает отсутствие локализованного основания в данном наборе, а не отсутствие ресурса, практики или ограничения в действительности. Сеть и POI охватывают прежде всего центральную часть. Неоднозначные места не были геопривязаны предположительно.

Оформление A3: название, два окна карты (обзор поселения и увеличенная центральная часть), условные обозначения снизу, без подписей объектов. Полная картографическая подложка OSM в стиле OpenFreeMap Positron, подписи отключены. Для окон сохранены необходимые векторные тайлы, поэтому QGIS-проект работает без интернета на сохранённых масштабах. Условия: https://openfreemap.org/quick_start/ — до 3000 тайлов / 50 МБ, не более 4 параллельных запросов; фактический охват в audit. Подложка не обновляет аналитический граф. Геоданные и таблицы источников сохраняют ограничения каждого показателя.
'''
(OUT/'Пояснения_к_карте.txt').write_text(notes,encoding='utf-8')
report='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Кингисепп — сводная диагностическая карта</title><style>body{font:17px/1.6 Arial;max-width:1280px;margin:32px auto;padding:0 24px;color:#26392f}a{color:#176181}img{width:100%;border:1px solid #ddd}pre{white-space:pre-wrap;font:inherit}</style><h1>Кингисепп: сводная диагностическая карта</h1><p>Казанская схема равновеликих секторов, прежняя сетка 250 м, картографическая подложка OSM. Подписи объектов отключены.</p><p><a href="maps/'''+stem+'''.pdf">PDF A3</a> · <a href="maps/'''+stem+'''.png">PNG 300 dpi</a> · <a href="gis/Кингисепп_сводная_диагностика.qgz">Проект QGIS</a> · <a href="Кингисепп_сводная_карта_комплект.zip">Весь комплект</a></p><img src="maps/Предпросмотр.png" alt="Сводная диагностическая карта Кингисеппа"><h2>Как читать карту</h2><pre>'''+html.escape(notes)+'''</pre><p><a href="../Кингисепп_этапы_алгоритма_2026-12-11/00_Проверка_алгоритма_и_результаты.html">Исходная диагностика и аудит алгоритма</a></p></html>'''
(OUT/'00_Сводная_карта_Кингисеппа.html').write_text(report,encoding='utf-8')
shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
with zipfile.ZipFile(OUT/'Кингисепп_сводная_карта_комплект.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in OUT.rglob('*'):
  if f.is_file()and f.suffix!='.zip':z.write(f,f.relative_to(OUT))
print(json.dumps(record,ensure_ascii=False),flush=True)
