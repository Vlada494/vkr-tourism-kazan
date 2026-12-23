from pathlib import Path
import json,shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase
ROOT=Path(__file__).resolve().parents[1]/'outputs/Границы_туристского_каркаса_2026-12-07/Пешеходный_вариант_15_мин'
GPKG=ROOT/'gis/Kazan_Walk15.gpkg';app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(ROOT/'gis/Kazan_Walk15.qgz'))
original='C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205/gis/osm_full_context.gpkg'
layers={l.name():l for l in p.mapLayers().values()};city=next(l for l in layers.values() if l.source().endswith('layername=kazan_boundary'))
extent=city.extent();extent.scale(1.05)
bg={}
for key,typ in [('settlement','MultiPolygon'),('green','MultiPolygon'),('buildings','MultiPolygon'),('streets','MultiLineString'),('waterways','MultiLineString')]:
 name='osm_'+key
 existing=QgsVectorLayer(str(GPKG)+'|layername='+name,name,'ogr')
 if not existing.isValid():
  source=QgsVectorLayer(original+'|layername='+key,key,'ogr');assert source.isValid()
  mem=QgsVectorLayer(typ+'?crs=EPSG:32639',name,'memory');mem.dataProvider().addAttributes(list(source.fields()));mem.updateFields();features=[]
  for f in source.getFeatures(QgsFeatureRequest().setFilterRect(extent)):
   nf=QgsFeature(mem.fields());geom=f.geometry();geom.convertToMultiType();nf.setGeometry(geom);nf.setAttributes(f.attributes());features.append(nf)
  assert mem.dataProvider().addFeatures(features)[0]
  op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=name;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
  r=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(GPKG),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
  existing=QgsVectorLayer(str(GPKG)+'|layername='+name,name,'ogr')
 existing.setName({'settlement':'OSM · кварталы','green':'OSM · озеленённые территории, серый','buildings':'OSM · здания','streets':'OSM · все улицы и дорожки','waterways':'OSM · реки и каналы'}[key]);bg[key]=existing;p.addMapLayer(existing);print('BACKGROUND',key,existing.featureCount(),flush=True)
def fill(l,c,o='transparent',w='.08'):l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':c,'outline_color':o,'outline_width':w}))
fill(bg['settlement'],'#f7f7f7');fill(bg['green'],'#eeeeee');fill(bg['buildings'],'#dddddd','#cecece','.06')
cats=[]
for kind,color,width,style in [('arterial','#999999','.26','solid'),('street','#b3b3b3','.13','solid'),('walk','#b7b7b7','.10','dot')]:cats.append(QgsRendererCategory(kind,QgsLineSymbol.createSimple({'line_color':color,'line_width':width,'line_style':style}),kind))
bg['streets'].setRenderer(QgsCategorizedSymbolRenderer('kind',cats));bg['waterways'].renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#91b9cc','line_width':'.2'}))
water=next(l for l in layers.values() if l.source().endswith('layername=water'));fill(water,'#c3dce7','#9fc2d3','.12')
palette={0:'#bcbcbc',1:'#c6b99c',2:'#9db6aa',3:'#7c9ba3'}
for l in layers.values():
 key=l.source().split('layername=')[-1]
 if key=='tourism_hex':fill(l,'#71998b','#637b70','.10');l.setOpacity(.55)
 elif key=='connector_hex':
  if isinstance(l.renderer(),QgsCategorizedSymbolRenderer):
   cats=[QgsRendererCategory(i,QgsFillSymbol.createSimple({'color':palette[i],'outline_color':'#6c7974','outline_width':'.08'}),str(i)+' категории сервисов') for i in range(4)];l.setRenderer(QgsCategorizedSymbolRenderer('n_categories',cats));l.setOpacity(.58)
  else:fill(l,'#c1ad89','#9c8c73','.10');l.setOpacity(.55)
 elif key=='walk15_paths':l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'135,111,80,185','line_width':'.23'}))
 elif key=='official_only_hex':fill(l,'transparent','163,147,124,160','.16')
 elif key=='kazan_boundary':fill(l,'transparent','#b2b2b2','.15')
# Street names as a separate line layer, so labels can be read above transparent hexagons.
names=QgsVectorLayer(str(GPKG)+'|layername=osm_streets','OSM · названия основных улиц','ogr');names.setSubsetString("kind='arterial' AND name IS NOT NULL");names.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'0,0,0,0','line_width':'.01'}))
pal=QgsPalLayerSettings();pal.fieldName='name';pal.placement=QgsPalLayerSettings.Line;t=QgsTextFormat();t.setFont(QFont('Arial',7));t.setSize(7);t.setColor(QColor('#686868'));b=QgsTextBufferSettings();b.setEnabled(True);b.setSize(.5);b.setColor(QColor(255,255,255,200));t.setBuffer(b);pal.setFormat(t);names.setLabeling(QgsVectorLayerSimpleLabeling(pal));names.setLabelsEnabled(True);p.addMapLayer(names)
base=[city,bg['streets'],bg['buildings'],bg['green'],bg['waterways'],water,bg['settlement']]
replacement={'#31765d':'113,153,139,140','#e2ab54':'193,173,137,140','#d5d5d5':'188,188,188,148','#efc477':'198,185,156,148','#79b5a0':'157,182,170,148','#286f77':'124,155,163,148'}
for layout in p.layoutManager().layouts():
 for item in layout.items():
  if isinstance(item,QgsLayoutItemMap):
   top=[l for l in item.layers() if l.source().split('layername=')[-1] not in {'water','streets','kazan_boundary'} and not l.name().startswith('OSM ·')]
   item.setKeepLayerStyles(False);item.setLayers([names]+top+base);item.setKeepLayerSet(True);item.refresh()
  elif isinstance(item,QgsLayoutItemShape):
   c=item.symbol().color().name()
   if c in replacement:item.setSymbol(QgsFillSymbol.createSimple({'color':replacement[c],'outline_color':'#9caaa4','outline_width':'.12'}))
  elif isinstance(item,QgsLayoutItemLabel) and item.text().startswith('Туристские данные:'):
   item.setText('Подложка: локальные векторные данные OSM, серые тона; вода голубая. Снимок OSM 03.11.2026. © OpenStreetMap contributors, ODbL.')
 layout.refresh()
 settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=220
 name='01_Весь выявленный охват.png' if layout.name().startswith('01') else '02_Центральный фрагмент.png'
 assert QgsLayoutExporter(layout).exportToImage(str(ROOT/name),settings)==QgsLayoutExporter.Success
for node in p.layerTreeRoot().findLayers():
 l=node.layer();key=l.source().split('layername=')[-1]
 node.setItemVisibilityChecked(key in {'tourism_hex','connector_hex','official_only_hex','walk15_paths','landmarks','kazan_boundary','water','osm_streets','osm_buildings','osm_green','osm_settlement','osm_waterways'} and not isinstance(l.renderer(),QgsCategorizedSymbolRenderer) or l in [bg['streets'],names])
p.setFilePathStorage(Qgis.FilePathType.Relative);assert p.write(str(ROOT/'gis/Kazan_Walk15.qgz'))
notes='\nОформление для оценки: приглушённые гексагоны с непрозрачностью 55–58%; подложка — локальные векторные данные OSM: здания, кварталы, озеленение, улицы и дорожки в серых тонах, вода — голубая. Это локальная векторная OSM-подложка, а не онлайн-тайлы. Сетевые расчёты и состав ячеек не менялись.\n'
with open(ROOT/'00_ПРОЧИТАТЬ.txt','a',encoding='utf-8') as f:f.write(notes)
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
print('STYLES_UPDATED',flush=True)
