from pathlib import Path
import json,shutil
from collections import Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase,QFontMetrics
ROOT=Path(__file__).resolve().parents[1]/'outputs/Границы_К_И_У_2026-12-07'
OUT=ROOT/'Пешеходный_вариант_15_мин';OUT.mkdir(exist_ok=True);(OUT/'gis').mkdir(exist_ok=True);(OUT/'code').mkdir(exist_ok=True)
GPKG=OUT/'gis/Kazan_Walk15.gpkg';assert not GPKG.exists()
app=QgsApplication([],False);app.initQgis()
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
def load(file,name):
 l=QgsVectorLayer(str(file)+'|layername='+name,name,'ogr');assert l.isValid(),(file,name);return l
base=ROOT/'gis/Kazan_Tourism_Boundary.gpkg';network=ROOT/'gis/Kazan_Real_Path_Scenarios.gpkg';allhex=load(base,'hex_all');tour=load(base,'tourism_hex');paths=load(network,'walk_paths');tourids={f['hex_id'] for f in tour.getFeatures()}
selected=[f for f in paths.getFeatures() if float(f['distance_m'])<=1125+.0001]
# Thresholding a minimum spanning tree preserves the connectivity components of the full pairwise distance graph at the same threshold.
routegeom=QgsGeometry.unaryUnion([f.geometry() for f in selected]);adj={i:set() for i in tourids}
for f in selected:adj[f['from_hex']].add(f['to_hex']);adj[f['to_hex']].add(f['from_hex'])
groups=[];remaining=set(tourids)
while remaining:
 start=min(remaining);remaining.remove(start);part={start};todo=[start]
 while todo:
  for j in adj[todo.pop()]:
   if j in remaining:remaining.remove(j);part.add(j);todo.append(j)
 groups.append(part)
groups.sort(key=lambda x:(-len(x),min(x)));groupid={h:i for i,g in enumerate(groups,1) for h in g}
SERVICE=Path('C:/Users/Vlada/Documents/Codex/2026-10-28/x20/work/nir3_review_maps/services/kazan_service_250m.gpkg')
service=load(SERVICE,'service_hex_250');serv={f['hex_id']:f for f in service.getFeatures()};assert set(serv)=={f['hex_id'] for f in allhex.getFeatures()}
fields=[QgsField(k,QVariant.String if k=='hex_id' or k=='status' else QVariant.Double if k in {'path_m','rest_area_m2'} else QVariant.Int) for k in ['hex_id','K','U','O','tourism','connector','included','path_m','component_id','status','n_food','n_toilet','n_wc_open','n_wc_unknown','n_wc_limited','n_rest_pts','rest_area_m2','n_categories']]
data=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','Ячейки · пешеходный вариант 15 минут','memory');data.dataProvider().addAttributes(fields);data.updateFields();outfeatures=[];counts=Counter();servicecounts=Counter();geomcheck=0
for f in allhex.getFeatures():
 hid=f['hex_id'];s=serv[hid];assert f.geometry().symDifference(s.geometry()).area()<.01,hid;geomcheck+=1
 length=routegeom.intersection(f.geometry()).length() if routegeom.intersects(f.geometry()) else 0.;is_t=hid in tourids;conn=length>.01 and not is_t;included=is_t or conn
 a={k:f[k] for k in ['K','U','O']};a.update(hex_id=hid,tourism=int(is_t),connector=int(conn),included=int(included),path_m=length,component_id=groupid.get(hid),status='tourism' if is_t else 'connector_15min' if conn else 'single_source' if int(f['K'])>0 or int(f['U'])>0 else 'official_only' if int(f['O'])>0 else 'no_evidence')
 for k in ['n_food','n_toilet','n_wc_open','n_wc_unknown','n_wc_limited','n_rest_pts','rest_area_m2','n_categories']:a[k]=s[k]
 nf=QgsFeature(data.fields());nf.setGeometry(f.geometry());nf.setAttributes([a.get(k) for k in data.fields().names()]);outfeatures.append(nf)
 counts[a['status']]+=1
 if conn:servicecounts[int(s['n_categories'])]+=1
assert data.dataProvider().addFeatures(outfeatures)[0];data.updateExtents()
created={}
def save(l,key,title=None):
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=key;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if GPKG.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 r=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(GPKG),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
 result=load(GPKG,key);result.setName(title or key);created[key]=result;return result
joined=save(data,'hex_metrics','Все ячейки · туризм, связи и сервисы')
def subset(key,title,expr):
 l=load(GPKG,'hex_metrics');l.setSubsetString(expr);return save(l,key,title)
tourlayer=subset('tourism_hex','Туристские ячейки','tourism=1');connect=subset('connector_hex','Связующие ячейки · до 15 минут','connector=1');included=subset('included_hex','Пешеходное поле · исходные и связующие','included=1');official=subset('official_only_hex','Только официальное предложение · вне поля',"included=0 AND O>0 AND K=0 AND U=0")
pathmem=QgsVectorLayer('MultiLineString?crs=EPSG:32639','paths','memory');pathmem.dataProvider().addAttributes(list(paths.fields())+[QgsField('minutes_model',QVariant.Double)]);pathmem.updateFields();fs=[]
for f in selected:
 nf=QgsFeature(pathmem.fields());nf.setGeometry(f.geometry());nf.setAttributes(f.attributes()+[float(f['distance_m'])/75]);fs.append(nf)
assert pathmem.dataProvider().addFeatures(fs)[0];pathlayer=save(pathmem,'walk15_paths','Пути · модель до 15 минут')
extentmem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','extent','memory');geom=QgsGeometry.unaryUnion([f.geometry() for f in included.getFeatures()]);nf=QgsFeature();geom.convertToMultiType();nf.setGeometry(geom);assert extentmem.dataProvider().addFeatures([nf])[0];extent=save(extentmem,'walk15_extent','Граница пешеходного варианта')
for key,title in [('service_points','Сервисы · исходные точки OSM'),('service_rest_areas','Территории отдыха · OSM')]:save(load(SERVICE,key),key,title)
save(load(base,'kazan_boundary'),'kazan_boundary','Граница Казани')
old=Path('C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205/gis')
for key in ['water','streets']:
 l=load(old/'osm_full_context.gpkg',key)
 if key=='streets':l.setSubsetString("kind='arterial'")
 mem=QgsVectorLayer(('MultiPolygon' if key=='water' else 'MultiLineString')+'?crs=EPSG:32639',key,'memory');mem.dataProvider().addAttributes(list(l.fields()));mem.updateFields();features=[];request=QgsFeatureRequest().setFilterRect(created['kazan_boundary'].extent())
 for f in l.getFeatures(request):
  nf=QgsFeature(mem.fields());g=f.geometry();g.convertToMultiType();nf.setGeometry(g);nf.setAttributes(f.attributes());features.append(nf)
 assert mem.dataProvider().addFeatures(features)[0];save(mem,key,'Вода' if key=='water' else 'Основные улицы')
labels=load(old/'tourism_updated.gpkg','orientation_labels');labels.setSubsetString("name IN ('Казанский Кремль','Центр семьи «Казан»','Храм всех религий','Фабрика Алафузова')");label=save(labels,'landmarks','Ориентиры')
def fill(l,color,outline='#ffffff',width='.10',style='solid'):
 l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':color,'outline_color':outline,'outline_width':width,'outline_style':style}))
fill(tourlayer,'#31765d');fill(connect,'#e2ab54');fill(official,'transparent','#ba9070','.20');fill(created['water'],'#dfeef3','#bdd9e1','.10');fill(created['kazan_boundary'],'transparent','#9ba6aa','.20','dash')
pathlayer.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#995d18','line_width':'.22'}));created['streets'].renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#c6ccce','line_width':'.15'}))
label.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#23343b','outline_color':'white','outline_width':'.3','size':'1.7'}))
pal=QgsPalLayerSettings();pal.fieldName='name';text=QgsTextFormat();text.setFont(QFont('Arial',8));text.setSize(8);text.setColor(QColor('#27393d'));buffer=QgsTextBufferSettings();buffer.setEnabled(True);buffer.setSize(.7);buffer.setColor(QColor('white'));text.setBuffer(buffer);pal.setFormat(text);pal.dist=1.5;label.setLabeling(QgsVectorLayerSimpleLabeling(pal));label.setLabelsEnabled(True)
serviceview=load(GPKG,'connector_hex');serviceview.setName('Связующие ячейки · обеспеченность сервисами');cats=[]
palette={0:'#d5d5d5',1:'#efc477',2:'#79b5a0',3:'#286f77'}
for i in range(4):cats.append(QgsRendererCategory(i,QgsFillSymbol.createSimple({'color':palette[i],'outline_color':'#ffffff','outline_width':'.10'}),str(i)+' категории сервисов'))
serviceview.setRenderer(QgsCategorizedSymbolRenderer('n_categories',cats));created['service_connector_view']=serviceview
basemap=[created['kazan_boundary'],created['streets'],created['water']]
regular=[label,pathlayer,tourlayer,connect,official]+basemap
services=[label,tourlayer,serviceview]+basemap
for key,l in created.items():
 p.addMapLayer(l);p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(l in regular)
p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(included.extent(),p.crs()));p.setTitle('К > 0 И У > 0 · пешеходные связи до 15 минут · сервисы')
def labelitem(layout,text,x,y,w,h,size=10,bold=False):
 l=QgsLayoutItemLabel(layout);layout.addLayoutItem(l);l.setText(text);l.setFont(QFont('Arial',size,QFont.Bold if bold else QFont.Normal));l.setFontColor(QColor('#263d43'));l.attemptMove(QgsLayoutPoint(x,y));l.attemptResize(QgsLayoutSize(w,h));return l
def swatch(layout,x,y,color,text,outline='#ffffff'):
 box=QgsLayoutItemShape(layout);box.setShapeType(QgsLayoutItemShape.Rectangle);box.setSymbol(QgsFillSymbol.createSimple({'color':color,'outline_color':outline,'outline_width':'.2'}));layout.addLayoutItem(box);box.attemptMove(QgsLayoutPoint(x,y));box.attemptResize(QgsLayoutSize(6,4));labelitem(layout,text,x+8,y-1,172,7,9)
cityextent=QgsRectangle(included.extent());cityextent.scale(1.06)
# A fixed central extent derived from the largest spatial group; its content is not a new selection rule.
reference_core=Path(__file__).resolve().parents[1]/'outputs/Границы_туристского_каркаса_2026-12-07/gis/Kazan_Tourism_Boundary.gpkg'
component=load(reference_core,'tourism_components');core=next(f for f in component.getFeatures() if int(f['component_id'])==1).geometry().boundingBox();core.scale(1.20)
for tag,title,box in [('01','Весь выявленный охват',cityextent),('02','Центральный фрагмент',core)]:
 layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName(tag+' · '+title);layout.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
 labelitem(layout,'Туристский каркас: К > 0 И У > 0',10,5,400,12,19,True)
 labelitem(layout,title+'  |  до 15 минут на одну связь по сети  |  расчётный сценарий, 07.12.2026',10,20,400,8,10)
 labelitem(layout,'Туристские ячейки и пешеходные связи',10,32,196,8,12,True)
 labelitem(layout,'Сервисы в связующих ячейках',214,32,196,8,12,True)
 for x,layers in [(10,regular),(214,services)]:
  m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,43));m.attemptResize(QgsLayoutSize(196,190));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.setKeepLayerStyles(True);m.zoomToExtent(box);m.setFrameEnabled(True)
  sc=QgsLayoutItemScaleBar(layout);sc.setStyle('Single Box');sc.setLinkedMap(m);sc.applyDefaultSize();sc.setUnits(QgsUnitTypes.DistanceKilometers);sc.setUnitsPerSegment(1 if tag=='02' else 2);sc.setNumberOfSegments(2);sc.setNumberOfSegmentsLeft(0);sc.setUnitLabel('км');sc.setFont(QFont('Arial',8));layout.addLayoutItem(sc);sc.attemptMove(QgsLayoutPoint(x+3,224));sc.attemptResize(QgsLayoutSize(45,6))
 swatch(layout,10,239,'#31765d','Исходные туристские ячейки: К > 0 и У > 0')
 swatch(layout,10,247,'#e2ab54','Связующие ячейки: выбранные пути до 15 минут')
 swatch(layout,10,255,'transparent','Только официальное предложение, вне отбора','#ba9070')
 for i in range(4):swatch(layout,214+(i%2)*98,239+(i//2)*8,palette[i],('Нет записей о сервисах' if i==0 else str(i)+' из 3 категорий'))
 labelitem(layout,'Категории: питание; туалеты; места / территории отдыха.\nНаличие в ячейке не гарантирует доступность, режим работы и качество.',214,256,196,12,8)
 labelitem(layout,f"{len(tourids)} исходных + {counts['connector_15min']} связующих = {len(tourids)+counts['connector_15min']} ячеек. Порог: 1125 м при 4,5 км/ч. Без ожидания на переходах и поправок на уклон.",10,272,400,6,8)
 labelitem(layout,'Связи выбраны минимальным остовом; показаны возможные пути, а не наблюдаемые траектории. Сервисы границу не изменяют.',10,279,400,6,8)
 labelitem(layout,'Туристские данные: выпуск 05.12.2026. Транспорт и сервисы: OSM 03.11.2026. © OpenStreetMap contributors, ODbL.',10,286,400,6,8)
 p.layoutManager().addLayout(layout);settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=220;assert QgsLayoutExporter(layout).exportToImage(str(OUT/(tag+'_'+title+'.png')),settings)==QgsLayoutExporter.Success
assert p.write(str(OUT/'gis/Kazan_Walk15.qgz'))
report={'rule':'K>0 AND U>0','walking_limit_min':15,'assumed_speed_kmh':4.5,'network_distance_limit_m':1125,'links_retained':len(selected),'links_removed_over_limit':paths.featureCount()-len(selected),'original_tourist_hexes':len(tourids),'connector_hexes':counts['connector_15min'],'total_included':len(tourids)+counts['connector_15min'],'area_km2':geom.area()/1e6,'tourist_graph_components':len(groups),'component_sizes':[len(g) for g in groups],'services_in_connector_hexes':dict(sorted(servicecounts.items())),'service_categories':'food; toilets including unknown access; rest points or >=1 m2 rest area','service_grid_geometry_matches_checked':geomcheck,'services_change_boundary':False,'limits':['distance-based model, no crossing wait or slope penalties','minimum spanning forest of pairwise network distance graph, not all possible paths','15 min applies to each connecting edge, not to a complete tour','isolated tourist hexes remain included','no automobile paths in this working variant','public transport is outside the pedestrian scenario; no claim of full city tourism framework']}
(OUT/'Результат_15_мин_и_сервисы.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'00_ПРОЧИТАТЬ.txt').write_text('ПЕШЕХОДНЫЙ ВАРИАНТ: 15 МИНУТ И СЕРВИСЫ.\nДве карты PNG: весь охват и центральный фрагмент. На каждой слева — исходные и связующие ячейки; справа — сервисы в связующих ячейках. Поле не объявляется окончательной границей всего туристского каркаса города.\nРабочий проект: gis/Kazan_Walk15.qgz; все данные — gis/Kazan_Walk15.gpkg.\nПорог — 1125 м по сети, при скорости 4,5 км/ч. Не учитывает ожидание на переходах, уклон, индивидуальный темп. До 15 минут относится к одной связи между ячейками. Цепочка из нескольких связей может быть длиннее 15 минут. Порог применён к ранее рассчитанному минимальному остову; по свойству остова это сохраняет компоненты связности полного графа сетевых расстояний при таком пороге. Сохранены выбранные минимальные соединения, а не все возможные короткие пути.\nСервисы присоединены по hex_id; совпадение геометрии проверено для всех 11572 ячеек. Питание: OSM кафе/рестораны/быстрое питание/столовые. Туалеты: наличие записи, доступ может быть неизвестным или ограниченным (отдельные поля). Отдых: отмеченные точки или пересечение территории отдыха не менее 1 м². Ноль означает отсутствие записей, а не доказанное отсутствие сервиса. Пространственный порог для покрытия сервисом за пределами ячейки не применялся.\nСервисы характеризуют обеспеченность возможных связей, но не добавляют и не исключают ячейки. Оригинальные точки, территории и поля доступа сохранены.\nАвтомобильные сценарии не показаны. Общественный транспорт не включён: это пешеходная часть туристского поля, а не вся общегородская система перемещений. Изолированные туристские ячейки остаются в составе отбора.\n',encoding='utf-8')
shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
print(json.dumps(report,ensure_ascii=False),flush=True)
