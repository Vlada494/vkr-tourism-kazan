"""Overlay saved official route schemes on the existing Kazan 500 m grid.

Run with the installed QGIS Python environment. Original sources are read only.
Selection is explicit in work/official_route_selection.json; one route per ID.
"""
import collections
import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from qgis.core import (
    Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsFeature, QgsField, QgsFillSymbol, QgsGeometry, QgsGraduatedSymbolRenderer,
    QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemPage,
    QgsLayoutItemScaleBar, QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize,
    QgsLineSymbol, QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsRasterLayer,
    QgsRectangle, QgsReferencedRectangle, QgsRendererRange, QgsSpatialIndex,
    QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorFileWriter,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase

sys.stdout.reconfigure(encoding='utf-8')
parser = argparse.ArgumentParser(description='Count selected official route schemes in the Kazan grid')
parser.add_argument('--output',type=Path,help='New result directory')
arguments = parser.parse_args()
BASE = Path(__file__).resolve().parents[1] if Path(__file__).parent.name=='work' else Path(__file__).resolve().parents[2]
SELECTION = Path(__file__).with_name('selection_provenance.json')
if not SELECTION.exists(): SELECTION = BASE / 'work/official_route_selection.json'
GRID = BASE / 'outputs/Казань_гексагоны_500м/kazan_hex_500m.gpkg'
OUTPUT = arguments.output.resolve() if arguments.output else BASE / 'outputs/Казань_официальные_маршруты_гексагоны_500м'
if OUTPUT.exists():
    raise RuntimeError('Output directory exists. Original/new files will not be overwritten.')
OUTPUT.mkdir()
GPKG = OUTPUT / 'kazan_official_routes_hex500.gpkg'
QGZ = OUTPUT / 'Казань_НИР3_официальные_маршруты_500м.qgz'
MIN_LENGTH = 0.01  # metres; numerical guard, not a substantive length threshold

app = QgsApplication([], False)
app.initQgis()
for name in ('arial.ttf', 'arialbd.ttf'):
    font = Path(r'C:\Windows\Fonts') / name
    if font.exists(): QFontDatabase.addApplicationFont(str(font))
project = QgsProject.instance()
crs = QgsCoordinateReferenceSystem('EPSG:32639')
project.setCrs(crs)
project.setEllipsoid('WGS84')
project.setTitle('Казань — официальные маршруты по гексагонам 500 м')
project.setFileName(str(QGZ))
project.setFilePathStorage(Qgis.FilePathType.Relative)
context = project.transformContext()
selection = json.loads(SELECTION.read_text(encoding='utf-8'))
included = [r for r in selection['routes'] if r['status'] == 'included']
assert len({r['route_id'] for r in included}) == len(included) == 30
source_paths = {GRID, SELECTION, Path(selection['catalogue_file'])} | {Path(r['source_file']) for r in included}
source_snapshots = {str(p): {'sha256':hashlib.sha256(p.read_bytes()).hexdigest(), 'mtime_ns':p.stat().st_mtime_ns} for p in source_paths}


def memory(kind, name, fields):
    layer = QgsVectorLayer(f'{kind}?crs=EPSG:32639', name, 'memory')
    layer.dataProvider().addAttributes(fields)
    layer.updateFields()
    return layer


def line_parts(geometry):
    if geometry.isEmpty(): return []
    if geometry.type() == QgsWkbTypes.LineGeometry:
        return geometry.asGeometryCollection() if geometry.isMultipart() else [geometry]
    if QgsWkbTypes.flatType(geometry.wkbType()) == QgsWkbTypes.GeometryCollection:
        return [line for part in geometry.asGeometryCollection() for line in line_parts(part)]
    return []


def as_lines(geometry):
    parts = line_parts(geometry)
    if not parts: return None
    merged = QgsGeometry.unaryUnion(parts)
    merged.convertToMultiType()
    assert merged.type() == QgsWkbTypes.LineGeometry and merged.isGeosValid()
    return merged


boundary = QgsVectorLayer(str(GRID)+'|layername=kazan_boundary', 'Граница Казани — принятая маска', 'ogr')
city = QgsVectorLayer(str(GRID)+'|layername=hex_500_city', 'Исходная сетка в городе', 'ogr')
full = QgsVectorLayer(str(GRID)+'|layername=hex_500_full', 'Исходные полные ячейки', 'ogr')
assert boundary.isValid() and city.isValid() and full.isValid()
assert city.featureCount() == full.featureCount() == 3018
boundary_geometry = QgsGeometry.unaryUnion([f.geometry() for f in boundary.getFeatures()])
route_fields = [QgsField('route_id', QVariant.String), QgsField('route_name', QVariant.String),
                QgsField('category', QVariant.String), QgsField('source_url', QVariant.String),
                QgsField('source_file', QVariant.String), QgsField('line_vertices', QVariant.Int),
                QgsField('geom_note', QVariant.String), QgsField('length_m', QVariant.Double)]
routes = memory('MultiLineString', 'Официальные маршруты — 30 исходных схем', route_fields)
routes_city = memory('MultiLineString', 'Маршруты в границе Казани — 30 схем', route_fields)
route_geometries = {}
route_names = {}
route_stats = []
for record in included:
    source = QgsVectorLayer(record['source_file'], record['route_name'], 'ogr')
    assert source.isValid() and source.featureCount() >= 1 and source.crs().isValid()
    transform = QgsCoordinateTransform(source.crs(), crs, context)
    parts = []
    for feature in source.getFeatures():
        geometry = QgsGeometry(feature.geometry())
        assert geometry.type() == QgsWkbTypes.LineGeometry and geometry.isGeosValid()
        geometry.transform(transform)
        parts.extend(line_parts(geometry))
    geometry = as_lines(QgsGeometry.unaryUnion(parts))
    assert geometry and geometry.length() > 0
    clipped = as_lines(geometry.intersection(boundary_geometry))
    attributes = [record[k] for k in ('route_id','route_name','category','source_url','source_file','line_vertices','geometry_note')]
    feature = QgsFeature(routes.fields()); feature.setGeometry(geometry); feature.setAttributes(attributes+[geometry.length()])
    assert routes.dataProvider().addFeatures([feature])[0]
    if clipped and clipped.length() > MIN_LENGTH:
        feature = QgsFeature(routes_city.fields()); feature.setGeometry(clipped); feature.setAttributes(attributes+[clipped.length()])
        assert routes_city.dataProvider().addFeatures([feature])[0]
        route_geometries[record['route_id']] = clipped
    route_names[record['route_id']] = record['route_name']
    route_stats.append({'route_id':record['route_id'], 'route_name':record['route_name'], 'length_full_m':geometry.length(),
                        'length_in_city_m':clipped.length() if clipped else 0})
routes.updateExtents(); routes_city.updateExtents()
assert routes.featureCount() == len(included)
route_features = {f.id(): f for f in routes_city.getFeatures()}
index = QgsSpatialIndex(routes_city.getFeatures())
grid_fields = [field for field in city.fields() if field.name() != 'fid']
count_fields = grid_fields + [QgsField('off_route_n', QVariant.Int), QgsField('off_route_ids', QVariant.String),
                              QgsField('off_route_names', QVariant.String)]
counts_city = memory('MultiPolygon', 'Число официальных маршрутов — 30 схем', count_fields)
counts_full = memory('Polygon', 'Полные ячейки — то же число маршрутов', count_fields)
pair_fields = [QgsField('hex_id', QVariant.String), QgsField('route_id', QVariant.String),
               QgsField('route_name', QVariant.String), QgsField('length_m', QVariant.Double)]
pairs = memory('MultiLineString', 'Пересечения ячейка — маршрут', pair_fields)
counts = {}
pair_records = []
ignored_touches = 0
ignored_short = 0
for cell in city.getFeatures():
    geometry = cell.geometry()
    matches = {}
    for feature_id in index.intersects(geometry.boundingBox()):
        route = route_features[feature_id]
        if not route.geometry().intersects(geometry): continue
        intersection = as_lines(route.geometry().intersection(geometry))
        if intersection is None:
            ignored_touches += 1
            continue
        length = intersection.length()
        if length <= MIN_LENGTH:
            ignored_short += 1
            continue
        route_id = route['route_id']
        assert route_id not in matches
        matches[route_id] = intersection
        feature = QgsFeature(pairs.fields()); feature.setGeometry(intersection)
        feature.setAttributes([cell['hex_id'], route_id, route['route_name'], length])
        assert pairs.dataProvider().addFeatures([feature])[0]
        pair_records.append({'hex_id':cell['hex_id'], 'route_id':route_id, 'route_name':route['route_name'], 'length_m':length})
    ids = sorted(matches)
    values = [len(ids), ';'.join(ids), ' | '.join(route_names[rid] for rid in ids)]
    counts[cell['hex_id']] = values
    feature = QgsFeature(counts_city.fields()); feature.setGeometry(geometry)
    feature.setAttributes([cell[field.name()] for field in grid_fields]+values)
    assert counts_city.dataProvider().addFeatures([feature])[0]
for cell in full.getFeatures():
    feature = QgsFeature(counts_full.fields()); feature.setGeometry(cell.geometry())
    feature.setAttributes([cell[field.name()] for field in grid_fields]+counts[cell['hex_id']])
    assert counts_full.dataProvider().addFeatures([feature])[0]
for layer in (counts_city, counts_full, pairs): layer.updateExtents()
assert counts_city.featureCount() == counts_full.featureCount() == 3018
assert len({(r['hex_id'], r['route_id']) for r in pair_records}) == len(pair_records)
assert sum(v[0] for v in counts.values()) == pairs.featureCount()
histogram = dict(sorted(collections.Counter(v[0] for v in counts.values()).items()))
positive = sum(v for k,v in histogram.items() if k > 0)
maximum = max(histogram)
per_route = collections.Counter(r['route_id'] for r in pair_records)
for record in route_stats: record['hex_count'] = per_route[record['route_id']]

catalogue_fields = [QgsField('route_id',QVariant.String), QgsField('route_name',QVariant.String),
                    QgsField('status',QVariant.String), QgsField('source_url',QVariant.String),
                    QgsField('source_file',QVariant.String)]
catalogue_table = memory('None', 'Каталог — включенные и недостающие маршруты', catalogue_fields)
for record in selection['routes']:
    feature = QgsFeature(catalogue_table.fields())
    feature.setAttributes([record['route_id'],record['route_name'],record['status'],record['source_url'],record.get('source_file','')])
    assert catalogue_table.dataProvider().addFeatures([feature])[0]
references = memory('MultiLineString', 'Версии вне расчета — для проверки', route_fields)
for item in selection['unselected_lines']:
    source = QgsVectorLayer(item['path'], Path(item['path']).stem, 'ogr')
    for feature in source.getFeatures():
        geometry = QgsGeometry(feature.geometry())
        if geometry.type() != QgsWkbTypes.LineGeometry: continue
        geometry.transform(QgsCoordinateTransform(source.crs(), crs, context))
        geometry = as_lines(geometry)
        reason = 'более ранний вариант OFF23; основной слой соответствует сохраненному проекту' if 'Первый раз' in item['path'] else 'нет соответствия в сохраненном каталоге; официальный источник не подтвержден'
        feature = QgsFeature(references.fields()); feature.setGeometry(geometry)
        feature.setAttributes(['NOT_COUNTED',Path(item['path']).stem,'','',item['path'],item['vertices'],reason,geometry.length()])
        assert references.dataProvider().addFeatures([feature])[0]
references.updateExtents()

def save(layer, layer_name, first=False):
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = 'GPKG'; options.layerName = layer_name; options.fileEncoding = 'UTF-8'
    options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteFile if first else QgsVectorFileWriter.CreateOrOverwriteLayer
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(GPKG), context, options)
    assert result[0] == QgsVectorFileWriter.NoError, result
    saved = QgsVectorLayer(str(GPKG)+'|layername='+layer_name, layer.name(), 'ogr')
    assert saved.isValid() and saved.featureCount() == layer.featureCount()
    aliases = {'off_route_n':'Число разных официальных маршрутов (выборка 30 схем)',
               'off_route_ids':'ID маршрутов в ячейке', 'off_route_names':'Названия маршрутов в ячейке',
               'hex_id':'ID ячейки — сохранен из исходной сетки QGIS', 'length_m':'Длина пересечения в проекции, м'}
    for i, field in enumerate(saved.fields()):
        if field.name() in aliases: saved.setFieldAlias(i, aliases[field.name()])
    metadata = saved.metadata(); metadata.setTitle(layer.name())
    metadata.setAbstract('Казань, НИР-3. EPSG:32639. 30 доступных схем из каталога 32 маршрутов. Каждый route_id учитывается в hex_id один раз при линейном пересечении более 0,01 м. Касания точкой исключены. Ноль относится к доступной выборке. Исходные линии преимущественно соединяют остановки прямыми; это не проверенные пешеходные трассы. См. Методика_и_ограничения.txt.')
    saved.setMetadata(metadata)
    return saved

saved_boundary = save(boundary,'kazan_boundary',True)
saved_city = save(counts_city,'hex_500_official')
saved_full = save(counts_full,'hex_500_full_official')
saved_routes = save(routes,'official_routes')
saved_routes_city = save(routes_city,'official_routes_city')
saved_pairs = save(pairs,'route_hex_segments')
saved_catalogue = save(catalogue_table,'route_catalogue')
saved_references = save(references,'reference_not_counted')

classes = [(0,0,'0','#F1F1F1'),(1,1,'1','#FEE8C8'),(2,3,'2–3','#FDBB84'),
           (4,7,'4–7','#FC8D59'),(8,15,'8–15','#E34A33'),(16,30,'16–30','#B30000')]
for layer in (saved_city,saved_full):
    ranges=[]
    for low,high,label,color in classes:
        symbol=QgsFillSymbol.createSimple({'color':color,'outline_color':'125,125,125,150','outline_width':'0.10','outline_width_unit':'MM'})
        ranges.append(QgsRendererRange(low,high,symbol,label))
    layer.setRenderer(QgsGraduatedSymbolRenderer('off_route_n',ranges))
    label_settings=QgsPalLayerSettings(); label_settings.fieldName='CASE WHEN "off_route_n" > 0 THEN "off_route_n" END'; label_settings.isExpression=True
    text_format=QgsTextFormat(); text_format.setFont(QFont('Arial',7)); text_format.setSize(7); text_format.setColor(QColor('#202020'))
    buffer=QgsTextBufferSettings(); buffer.setEnabled(True); buffer.setColor(QColor('#FFFFFF')); buffer.setSize(0.7); text_format.setBuffer(buffer)
    label_settings.setFormat(text_format); label_settings.scaleVisibility=False
    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings)); layer.setLabelsEnabled(True)
    configuration=layer.attributeTableConfig()
    columns=configuration.columns()
    priority={'hex_id':0,'off_route_n':1,'off_route_names':2,'off_route_ids':3}
    columns.sort(key=lambda column: priority.get(column.name,4))
    for column in columns:
        if column.name=='hex_id': column.width=250
        elif column.name=='off_route_n': column.width=180
        elif column.name=='off_route_names': column.width=600
        elif column.name=='off_route_ids': column.width=240
    configuration.setColumns(columns); layer.setAttributeTableConfig(configuration)
for layer in (saved_routes,saved_routes_city,saved_pairs):
    layer.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'31,75,118,220','line_width':'0.24','line_width_unit':'MM','capstyle':'round','joinstyle':'round'}))
saved_references.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'125,63,152,255','line_width':'0.35','line_style':'dash'}))
saved_boundary.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'255,255,255,0','outline_color':'49,67,72,255','outline_width':'0.3','outline_width_unit':'MM'}))
tree=project.layerTreeRoot(); main=tree.addGroup('01. Карта — число маршрутов по ячейкам')
technical=tree.addGroup('02. Проверка расчета и исходные линии')
reference=tree.addGroup('03. Версии вне расчета — не учитываются')
for layer,group,visible in [(saved_routes_city,main,True),(saved_boundary,main,True),(saved_city,main,True),
    (saved_full,technical,False),(saved_routes,technical,False),(saved_pairs,technical,False),
    (saved_catalogue,technical,False),(saved_references,reference,False)]:
    project.addMapLayer(layer,False); node=group.addLayer(layer); node.setItemVisibilityChecked(visible)
technical.setExpanded(False); reference.setExpanded(False)
online=tree.addGroup('04. OpenStreetMap — необязательная подложка')
osm=QgsRasterLayer('type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmin=0&zmax=19','OpenStreetMap','wms')
if osm.isValid(): project.addMapLayer(osm,False); online.addLayer(osm).setItemVisibilityChecked(False)
online.setExpanded(False)
all_extent=QgsRectangle(saved_boundary.extent()); all_extent.scale(1.05)
max_cells=[f for f in saved_city.getFeatures() if f['off_route_n']==maximum]
center=max_cells[0].geometry().centroid().asPoint()
central_extent=QgsRectangle(center.x()-5000,center.y()-4000,center.x()+5000,center.y()+4000)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(central_extent,crs))
project.setBackgroundColor(QColor('#FAFCFC'))

def make_layout(name, extent, filename):
    layout=QgsPrintLayout(project); layout.initializeDefaults(); layout.setName(name)
    layout.pageCollection().pages()[0].setPageSize('A4',QgsLayoutItemPage.Landscape)
    def label(text,x,y,w,h,size=9,bold=False):
        item=QgsLayoutItemLabel(layout); item.setText(text); item.setFont(QFont('Arial',size,75 if bold else 50)); item.setFontColor(QColor('#253C46'))
        layout.addLayoutItem(item); item.attemptMove(QgsLayoutPoint(x,y)); item.attemptResize(QgsLayoutSize(w,h)); return item
    label('КАЗАНЬ · ОФИЦИАЛЬНЫЕ МАРШРУТЫ ПО ГЕКСАГОНАМ',9,6,280,11,15,True)
    label('Размер ячейки 500 м · число разных маршрутов в доступной выборке из 30 схем',9,18,280,8,10)
    map_item=QgsLayoutItemMap(layout); layout.addLayoutItem(map_item); map_item.attemptMove(QgsLayoutPoint(9,30)); map_item.attemptResize(QgsLayoutSize(190,163))
    map_item.setCrs(crs); map_item.setLayers([saved_routes_city,saved_boundary,saved_city]); map_item.setKeepLayerSet(True); map_item.zoomToExtent(extent)
    map_item.setFrameEnabled(True); map_item.setFrameStrokeColor(QColor('#CCD4D8'))
    label('ЧИСЛО МАРШРУТОВ',207,30,80,9,11,True)
    for position,(low,high,value,color) in enumerate(classes):
        y=42+position*9
        shape_item=QgsLayoutItemShape(layout); shape_item.setShapeType(QgsLayoutItemShape.Rectangle)
        shape_item.setSymbol(QgsFillSymbol.createSimple({'color':color,'outline_color':'130,130,130,255','outline_width':'0.15'}))
        layout.addLayoutItem(shape_item); shape_item.attemptMove(QgsLayoutPoint(208,y)); shape_item.attemptResize(QgsLayoutSize(8,5))
        label(value,220,y-1,60,7,10)
    label(f'Всего ячеек: 3 018\nС маршрутами: {positive}\nМаксимум в ячейке: {maximum}\n\nСиние линии — схемы маршрутов.\nID и названия — в таблице слоя.\n\nКасание точкой не учитывается.\nОдин маршрут — один вклад\nв каждую ячейку.',207,100,81,61,9)
    label('ОГРАНИЧЕНИЯ ДАННЫХ',207,165,81,8,10,True)
    label('Линии преимущественно соединяют\nостановки прямыми отрезками.\nДве схемы из каталога отсутствуют.\nНоль относится к этой выборке.',207,174,81,20,8)
    scale=QgsLayoutItemScaleBar(layout); scale.setStyle('Single Box'); scale.setLinkedMap(map_item); scale.applyDefaultSize()
    scale.setUnits(QgsUnitTypes.DistanceKilometers); scale.setUnitsPerSegment(1); scale.setNumberOfSegments(2); scale.setNumberOfSegmentsLeft(0); scale.setUnitLabel('км'); scale.setFont(QFont('Arial',8))
    layout.addLayoutItem(scale); scale.attemptMove(QgsLayoutPoint(13,181))
    label('Источник: сохраненные маршрутные слои и каталог go.kzn.ru. EPSG:32639. Исходные файлы не изменялись.',9,198,280,6,8)
    project.layoutManager().addLayout(layout)
    settings=QgsLayoutExporter.ImageExportSettings(); settings.dpi=180
    result=QgsLayoutExporter(layout).exportToImage(str(OUTPUT/filename),settings)
    assert result==QgsLayoutExporter.Success,result

make_layout('Центральная часть — маршруты и число в ячейке', central_extent, 'Карта_центр.png')
make_layout('Вся территория — маршруты и число в ячейке', all_extent, 'Карта_город.png')
assert project.write(), project.error()
saved_city.saveNamedStyle(str(OUTPUT/'hex_500_official.qml'))

def csv_write(filename, rows, fields):
    with (OUTPUT/filename).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore'); writer.writeheader(); writer.writerows(rows)
csv_write('hex_route_counts.csv',[{field.name():f[field.name()] for field in saved_city.fields()} for f in saved_city.getFeatures()], saved_city.fields().names())
csv_write('hex_route_pairs.csv',pair_records,['hex_id','route_id','route_name','length_m'])
csv_write('route_statistics.csv',route_stats,['route_id','route_name','hex_count','length_full_m','length_in_city_m'])
csv_write('route_catalogue.csv',selection['routes'],['route_id','route_name','category','status','source_url','source_file','line_vertices','geometry_note'])
shutil.copy2(SELECTION,OUTPUT/'selection_provenance.json')
shutil.copy2(Path(__file__),OUTPUT/'count_official_routes_qgis.py')
unchanged = all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==snap['sha256'] and Path(path).stat().st_mtime_ns==snap['mtime_ns'] for path,snap in source_snapshots.items())
assert unchanged
stats={'prepared_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'qgis_version':Qgis.QGIS_VERSION,
       'crs':'EPSG:32639','count_field':'off_route_n','grid_hex_id_scheme':'existing QGIS IDs retained',
       'source_catalogue_routes':len(selection['routes']),'included_routes':len(included),
       'routes_intersecting_city':routes_city.featureCount(),'hex_count':len(counts),'positive_hex_count':positive,
       'zero_hex_count':len(counts)-positive,'max_routes_per_hex':maximum,'histogram':histogram,
       'route_hex_pairs':len(pair_records),'min_intersection_length_m':MIN_LENGTH,
       'point_only_touches_excluded':ignored_touches,'short_intersections_excluded':ignored_short,
       'missing_route_lines':[{'route_id':r['route_id'],'route_name':r['route_name']} for r in selection['routes'] if r['status']=='missing_line'],
       'additional_failed_raw_items':[{'title':r.get('title'),'url':r.get('url'),'status':r.get('status')} for r in selection.get('raw_items_not_in_parsed_catalogue',[])],
       'geometries_valid':all(f.geometry().isGeosValid() for f in saved_city.getFeatures()),
       'sources_unchanged':unchanged,'source_snapshots':source_snapshots,
       'limitations':['mostly straight-line schemes between stops, not verified street paths','counts apply only to selected 30 routes','zero does not prove absence of other official routes'],
       'gpkg':str(GPKG),'project':str(QGZ)}
(OUTPUT/'Результаты_расчета.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in stats.items() if k!='source_snapshots'},ensure_ascii=False,indent=2),flush=True)
