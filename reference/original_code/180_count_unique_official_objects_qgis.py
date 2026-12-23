"""QGIS point-in-polygon count: one registered object contributes at most one.

The prepared registry preserves the original local corpus and coordinates.
No line geometry or route-frequency weights enter the indicator.
"""
import argparse
import collections
import csv
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from qgis.core import (Qgis,QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsField,
    QgsFillSymbol,QgsGeometry,QgsGraduatedSymbolRenderer,QgsLayoutExporter,QgsLayoutItemLabel,QgsLayoutItemMap,
    QgsLayoutItemPage,QgsLayoutItemScaleBar,QgsLayoutItemShape,QgsLayoutPoint,QgsLayoutSize,QgsMarkerSymbol,
    QgsPalLayerSettings,QgsPointXY,QgsPrintLayout,QgsProject,QgsRasterLayer,QgsRectangle,QgsReferencedRectangle,
    QgsRendererRange,QgsSpatialIndex,QgsTextBufferSettings,QgsTextFormat,QgsUnitTypes,QgsVectorFileWriter,
    QgsVectorLayer,QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase

sys.stdout.reconfigure(encoding='utf-8')
parser=argparse.ArgumentParser(description='Count unique official-tourism objects in a hexagonal grid')
parser.add_argument('--registry',type=Path)
parser.add_argument('--grid',type=Path)
parser.add_argument('--output',type=Path)
args=parser.parse_args()
BASE=Path(__file__).resolve().parents[1] if Path(__file__).parent.name=='work' else Path(__file__).resolve().parents[2]
REGISTRY=args.registry or (Path(__file__).with_name('Реестр_уникальных_объектов.json') if Path(__file__).with_name('Реестр_уникальных_объектов.json').exists() else BASE/'work/local_unique_official_objects.json')
GRID=args.grid or BASE/'outputs/Казань_гексагоны_500м/kazan_hex_500m.gpkg'
OUTPUT=args.output or BASE/'outputs/Казань_уникальные_объекты_официальных_маршрутов_500м'
if OUTPUT.exists():raise RuntimeError('Choose a new output directory; existing files are not overwritten')
OUTPUT.mkdir(parents=True)
registry=json.loads(REGISTRY.read_text(encoding='utf-8'))
source_path=Path(registry['corpus_source'])
source_rows=list(csv.DictReader(source_path.open(encoding='utf-8-sig')))
source_hash=hashlib.sha256(source_path.read_bytes()).hexdigest()
source_mtime=source_path.stat().st_mtime_ns
grid_hash=hashlib.sha256(GRID.read_bytes()).hexdigest()
assert source_hash==registry['source_sha256']
objects=registry['objects']
assert len({o['object_id'] for o in objects})==len(objects)==173
source_coordinates={(float(r['lon']),float(r['lat'])) for r in source_rows}
assert all(tuple(o['coordinate']) in source_coordinates for o in objects)
GPKG=OUTPUT/'kazan_official_unique_objects_hex500.gpkg'
QGZ=OUTPUT/'Казань_НИР3_уникальные_объекты_500м.qgz'
app=QgsApplication([],False);app.initQgis()
for name in ('arial.ttf','arialbd.ttf'):
    path=Path(r'C:\Windows\Fonts')/name
    if path.exists():QFontDatabase.addApplicationFont(str(path))
project=QgsProject.instance();crs=QgsCoordinateReferenceSystem('EPSG:32639');wgs=QgsCoordinateReferenceSystem('EPSG:4326')
project.setCrs(crs);project.setEllipsoid('WGS84');project.setTitle('Казань — уникальные объекты официальных маршрутов')
project.setFileName(str(QGZ));project.setFilePathStorage(Qgis.FilePathType.Relative)
context=project.transformContext();reproject=QgsCoordinateTransform(wgs,crs,context)
city=QgsVectorLayer(str(GRID)+'|layername=hex_500_city','Исходная сетка','ogr')
boundary=QgsVectorLayer(str(GRID)+'|layername=kazan_boundary','Исследовательская граница Казани','ogr')
assert city.isValid() and boundary.isValid() and city.featureCount()==3018
cells={f.id():f for f in city.getFeatures()};spatial=QgsSpatialIndex(city.getFeatures())
def memory(kind,name,fields):
    layer=QgsVectorLayer(kind+'?crs=EPSG:32639',name,'memory');layer.dataProvider().addAttributes(fields);layer.updateFields();return layer
def add(layer,attributes,geometry=None):
    feature=QgsFeature(layer.fields());feature.setAttributes(attributes)
    if geometry is not None:feature.setGeometry(geometry)
    assert layer.dataProvider().addFeatures([feature])[0]
S=QVariant.String;I=QVariant.Int;D=QVariant.Double
object_fields=[QgsField('object_id',S),QgsField('object_name',S),QgsField('hex_id',S),QgsField('in_mask',I),
    QgsField('routes_n',I),QgsField('route_ids',S),QgsField('status',S),QgsField('source_rows',S),
    QgsField('lon',D),QgsField('lat',D),QgsField('coord_method',S),QgsField('coord_review',I),QgsField('coord_relinked',I)]
points=memory('Point','Уникальные объекты — исходные координаты',object_fields)
catalogue=memory('None','Реестр всех именованных объектов',object_fields)
members=memory('None','Связи объект — маршрут (не веса)',[QgsField('object_id',S),QgsField('route_id',S)])
rejected=memory('None','Исключенные служебные записи',[QgsField('source_row',I),QgsField('route_id',S),QgsField('label',S),QgsField('reason',S)])
by_hex=collections.defaultdict(list);assignment=[];boundary_ties=[]
for obj in objects:
    longitude,latitude=obj['coordinate']
    geom=QgsGeometry.fromPointXY(QgsPointXY(longitude,latitude));geom.transform(reproject)
    if obj['coord_review']:
        hits=[];status='needs_coordinate_review';hex_id=None;in_mask=0
    else:
        hits=[fid for fid in spatial.intersects(geom.boundingBox()) if cells[fid].geometry().intersects(geom)]
        hits.sort(key=lambda fid:(cells[fid]['grid_col'],cells[fid]['grid_row'],cells[fid]['hex_id']))
        hex_id=cells[hits[0]]['hex_id'] if hits else None;in_mask=int(bool(hits));status='counted' if hits else 'outside_mask'
        if len(hits)>1:boundary_ties.append(obj['object_id'])
        if hits:by_hex[hex_id].append(obj)
    values=[obj['object_id'],obj['object_name'],hex_id,in_mask,len(obj['route_ids']),';'.join(obj['route_ids']),status,
        ';'.join(str(n) for n in obj['source_rows']),longitude,latitude,obj['coordinate_choice'],obj['coord_review'],int(obj['name_point_reassigned'])]
    add(catalogue,values)
    if not obj['coord_review']:add(points,values,geom)
    for rid in obj['route_ids']:add(members,[obj['object_id'],rid])
    assignment.append(dict(zip([f.name() for f in object_fields],values)))
for row in registry['excluded_records']:
    add(rejected,[row['source_row'],f'OFF{int(row["route_id"]):02d}',row['object_name'],row['reason']])
grid_fields=[f for f in city.fields() if f.name()!='fid']
count_fields=grid_fields+[QgsField('off_obj_n',I),QgsField('off_obj_ids',S),QgsField('off_obj_names',S)]
counts=memory('MultiPolygon','Уникальные объекты официального предложения — количество',count_fields)
for cell in city.getFeatures():
    items=sorted(by_hex.get(cell['hex_id'],[]),key=lambda o:o['object_name'])
    add(counts,[cell[f.name()] for f in grid_fields]+[len(items),';'.join(o['object_id'] for o in items),' | '.join(o['object_name'] for o in items)],cell.geometry())
for layer in (points,counts):layer.updateExtents()
histogram=dict(sorted(collections.Counter(len(by_hex.get(f['hex_id'],[])) for f in city.getFeatures()).items()))
counted=sum(len(v) for v in by_hex.values());positive=len(by_hex);maximum=max(histogram)
assert sum(f['off_obj_n'] for f in counts.getFeatures())==counted
assert counted==sum(a['status']=='counted' for a in assignment)
assert len({o['object_id'] for items in by_hex.values() for o in items})==counted

def save(layer,name,first=False):
    options=QgsVectorFileWriter.SaveVectorOptions();options.driverName='GPKG';options.layerName=name;options.fileEncoding='UTF-8'
    options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteFile if first else QgsVectorFileWriter.CreateOrOverwriteLayer
    result=QgsVectorFileWriter.writeAsVectorFormatV3(layer,str(GPKG),context,options)
    assert result[0]==QgsVectorFileWriter.NoError,result
    saved=QgsVectorLayer(str(GPKG)+'|layername='+name,layer.name(),'ogr');assert saved.isValid() and saved.featureCount()==layer.featureCount()
    for field,alias in {'off_obj_n':'Уникальных объектов, шт.','off_obj_names':'Объекты в гексагоне','off_obj_ids':'ID учтенных объектов','routes_n':'Маршрутов в источнике — справочно, без веса'}.items():
        index=saved.fields().indexFromName(field)
        if index>=0:saved.setFieldAlias(index,alias)
    metadata=saved.metadata();metadata.setTitle(layer.name())
    metadata.setAbstract('НИР-3. Один уникальный именованный объект дает 1 в одной ячейке. Источник состава и координат — сохраненные локальные CSV, 32 маршрута. Исключены служебные подписи Точка N. Координатные варианты сверены; использованы только существовавшие исходные координаты. Один спорный объект не включен в пространственный счет. Частота включения в маршруты не является весом. Линии между объектами не используются. См. Методика_и_качество_данных.txt.')
    saved.setMetadata(metadata);return saved
saved_boundary=save(boundary,'kazan_boundary',True)
saved_counts=save(counts,'hex_official_objects')
saved_points_all=save(points,'official_objects')
saved_catalogue=save(catalogue,'object_registry')
saved_members=save(members,'object_route_membership')
saved_rejected=save(rejected,'rejected_source_rows')
saved_points=QgsVectorLayer(str(GPKG)+'|layername=official_objects','Объекты, учтенные в гексагонах','ogr')
saved_points.setSubsetString('"in_mask" = 1')
classes=[(0,0,'0','#F2F2F2'),(1,1,'1','#FEE8C8'),(2,2,'2','#FDBB84'),(3,4,'3–4','#FC8D59'),(5,8,'5–8','#E34A33')]
if maximum>=9:classes.append((9,maximum,f'9–{maximum}' if maximum>9 else '9','#B30000'))
ranges=[]
for low,high,label,color in classes:
    symbol=QgsFillSymbol.createSimple({'color':color,'outline_color':'135,140,140,180','outline_width':'0.12','outline_width_unit':'MM'})
    ranges.append(QgsRendererRange(low,high,symbol,label))
saved_counts.setRenderer(QgsGraduatedSymbolRenderer('off_obj_n',ranges))
label=QgsPalLayerSettings();label.fieldName='CASE WHEN "off_obj_n" > 0 THEN "off_obj_n" END';label.isExpression=True
text=QgsTextFormat();text.setFont(QFont('Arial',8));text.setSize(8);text.setColor(QColor('#202D35'))
buffer=QgsTextBufferSettings();buffer.setEnabled(True);buffer.setColor(QColor('white'));buffer.setSize(.7);text.setBuffer(buffer);label.setFormat(text)
saved_counts.setLabeling(QgsVectorLayerSimpleLabeling(label));saved_counts.setLabelsEnabled(True)
configuration=saved_counts.attributeTableConfig();columns=configuration.columns()
priority={'hex_id':0,'off_obj_n':1,'off_obj_names':2,'off_obj_ids':3};columns.sort(key=lambda c:priority.get(c.name,4))
for column in columns:
    if column.name=='hex_id':column.width=230
    elif column.name=='off_obj_n':column.width=160
    elif column.name=='off_obj_names':column.width=650
configuration.setColumns(columns);saved_counts.setAttributeTableConfig(configuration)
for layer in (saved_points,saved_points_all):
    layer.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'27,105,120,235','outline_color':'255,255,255,255','outline_width':'0.2','size':'1.8','size_unit':'MM'}))
saved_boundary.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'255,255,255,0','outline_color':'43,67,75,255','outline_width':'0.3'}))
tree=project.layerTreeRoot();main=tree.addGroup('01. Актуальная карта — уникальные объекты')
details=tree.addGroup('02. Реестр, повторы и качество данных')
for layer,group,visible in [(saved_points,main,True),(saved_boundary,main,True),(saved_counts,main,True),
    (saved_points_all,details,False),(saved_catalogue,details,False),(saved_members,details,False),(saved_rejected,details,False)]:
    project.addMapLayer(layer,False);node=group.addLayer(layer);node.setItemVisibilityChecked(visible)
details.setExpanded(False)
online=tree.addGroup('03. OpenStreetMap — необязательная подложка')
osm=QgsRasterLayer('type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmin=0&zmax=19','OpenStreetMap','wms')
if osm.isValid():project.addMapLayer(osm,False);online.addLayer(osm).setItemVisibilityChecked(False)
online.setExpanded(False)
max_cell=next(f for f in saved_counts.getFeatures() if f['off_obj_n']==maximum);center=max_cell.geometry().centroid().asPoint()
central=QgsRectangle(center.x()-4000,center.y()-3200,center.x()+4000,center.y()+3200)
city_extent=QgsRectangle(saved_boundary.extent());city_extent.scale(1.05)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(central,crs));project.setBackgroundColor(QColor('#FAFCFC'))

def layout(name,extent,filename):
    page=QgsPrintLayout(project);page.initializeDefaults();page.setName(name)
    page.pageCollection().pages()[0].setPageSize('A4',QgsLayoutItemPage.Landscape)
    def caption(value,x,y,width,height,size=9,bold=False):
        item=QgsLayoutItemLabel(page);item.setText(value);item.setFont(QFont('Arial',size,75 if bold else 50));item.setFontColor(QColor('#263F48'))
        page.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(x,y));item.attemptResize(QgsLayoutSize(width,height));return item
    caption('КАЗАНЬ · ОБЪЕКТЫ ОФИЦИАЛЬНОГО ТУРИСТСКОГО ПРЕДЛОЖЕНИЯ',9,6,280,11,13,True)
    caption('Уникальные объекты по точкам · гексагоны 500 м · один объект учитывается один раз',9,18,280,8,9)
    map_item=QgsLayoutItemMap(page);page.addLayoutItem(map_item);map_item.attemptMove(QgsLayoutPoint(9,30));map_item.attemptResize(QgsLayoutSize(190,163))
    map_item.setCrs(crs);map_item.setLayers([saved_points,saved_boundary,saved_counts]);map_item.setKeepLayerSet(True);map_item.zoomToExtent(extent);map_item.setFrameEnabled(True);map_item.setFrameStrokeColor(QColor('#CAD5D8'))
    caption('УНИКАЛЬНЫХ ОБЪЕКТОВ',207,31,82,9,10,True)
    for index,(low,high,text_value,color) in enumerate(classes):
        y=43+index*8
        item=QgsLayoutItemShape(page);item.setShapeType(QgsLayoutItemShape.Rectangle);item.setSymbol(QgsFillSymbol.createSimple({'color':color,'outline_color':'130,135,135,255','outline_width':'0.15'}))
        page.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(208,y));item.attemptResize(QgsLayoutSize(8,5));caption(text_value,220,y-1,60,7,10)
    caption(f'Реестр: {len(objects)} объекта\nУчтено в городе: {counted}\nЯчеек с объектами: {positive}\nМаксимум в ячейке: {maximum}\n\nБирюзовые точки — объекты.\nПовторы в разных маршрутах\nне увеличивают значение.',207,99,82,55,9)
    caption('СОСТАВ И ОГРАНИЧЕНИЯ',207,159,82,8,10,True)
    outside=sum(a['status']=='outside_mask' for a in assignment);review=sum(a['status']=='needs_coordinate_review' for a in assignment)
    caption(f'Сохраненная выборка: 32 маршрута.\nВне маски: {outside}; на проверке: {review}.\nСлужебные точки исключены.\nПоказатель не измеряет популярность.\nПлощади и улицы представлены\nвыбранными точками.',207,169,82,25,8)
    scale=QgsLayoutItemScaleBar(page);scale.setStyle('Single Box');scale.setLinkedMap(map_item);scale.applyDefaultSize();scale.setUnits(QgsUnitTypes.DistanceKilometers);scale.setUnitsPerSegment(1);scale.setNumberOfSegments(2);scale.setNumberOfSegmentsLeft(0);scale.setUnitLabel('км');scale.setFont(QFont('Arial',8));page.addLayoutItem(scale);scale.attemptMove(QgsLayoutPoint(13,182))
    caption('Источник: локальные данные официальных маршрутов go.kzn.ru. EPSG:32639. Граница и ID сетки сохранены.',9,198,280,6,8)
    project.layoutManager().addLayout(page)
    settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=180
    assert QgsLayoutExporter(page).exportToImage(str(OUTPUT/filename),settings)==QgsLayoutExporter.Success
layout('Уникальные объекты — центр',central,'Карта_уникальные_объекты_центр.png')
layout('Уникальные объекты — весь город',city_extent,'Карта_уникальные_объекты_город.png')
assert project.write(),project.error()
saved_counts.saveNamedStyle(str(OUTPUT/'hex_official_objects.qml'))
def csv_write(filename,rows,fields):
    with (OUTPUT/filename).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
csv_write('Уникальные_объекты_по_гексагонам.csv',[{'hex_id':f['hex_id'],'off_obj_n':f['off_obj_n'],'off_obj_names':f['off_obj_names'],'off_obj_ids':f['off_obj_ids']} for f in saved_counts.getFeatures()],['hex_id','off_obj_n','off_obj_names','off_obj_ids'])
csv_write('Реестр_объектов.csv',assignment,[f.name() for f in object_fields])
csv_write('Исключенные_служебные_записи.csv',registry['excluded_records'],['source_row','route_id','seq','object_name','lat','lon','reason'])
csv_write('Объекты_требующие_проверки.csv',[r for r in assignment if r['status']=='needs_coordinate_review'],[f.name() for f in object_fields])
csv_write('Связи_объект_маршрут.csv',[{'object_id':o['object_id'],'route_id':rid} for o in objects for rid in o['route_ids']],['object_id','route_id'])
shutil.copy2(REGISTRY,OUTPUT/'Реестр_уникальных_объектов.json');shutil.copy2(source_path,OUTPUT/'Исходные_записи_объектов_324.csv')
shutil.copy2(Path(__file__),OUTPUT/'count_unique_official_objects_qgis.py')
assert hashlib.sha256(source_path.read_bytes()).hexdigest()==source_hash and source_path.stat().st_mtime_ns==source_mtime
assert hashlib.sha256(GRID.read_bytes()).hexdigest()==grid_hash
stats={'prepared_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'qgis_version':Qgis.QGIS_VERSION,'crs':'EPSG:32639',
    'input_routes':32,'input_records':324,'excluded_placeholders':len(registry['excluded_records']),
    'named_records':sum(o['source_record_n'] for o in objects),'unique_objects':len(objects),
    'duplicate_inclusions_removed':sum(o['source_record_n']-1 for o in objects),'counted_objects_in_mask':counted,
    'outside_objects':[r for r in assignment if r['status']=='outside_mask'],
    'coordinate_review_objects':[r for r in assignment if r['status']=='needs_coordinate_review'],
    'hex_count':3018,'positive_hex_count':positive,'zero_hex_count':3018-positive,'max_objects_per_hex':maximum,
    'histogram':histogram,'boundary_ties':boundary_ties,'count_field':'off_obj_n','weight_per_object':1,
    'coordinate_reassignments':sum(o['name_point_reassigned'] for o in objects),
    'all_coordinates_from_original_source':True,'original_sources_unchanged':True,
    'source_file':str(source_path),'source_sha256':source_hash,'grid_sha256':grid_hash,
    'old_line_based_result_applicable':False,'project':str(QGZ),'gpkg':str(GPKG)}
(OUTPUT/'Результаты_пересчета.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(stats,ensure_ascii=False,indent=2),flush=True)
