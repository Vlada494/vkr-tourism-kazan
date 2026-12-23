from pathlib import Path
import json,shutil
from collections import Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase
W=Path(__file__).parent;ROOT=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';OUT=ROOT/'Карта';GPKG=OUT/'gis/Kazan_Tourism_Final.gpkg'
app=QgsApplication([],False);app.initQgis()
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
def load(key):
 l=QgsVectorLayer(str(GPKG)+'|layername='+key,key,'ogr');assert l.isValid();return l
metrics=load('hex_metrics');mem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','pct','memory');mem.dataProvider().addAttributes(list(metrics.fields())+[QgsField(n,QVariant.Double) for n in ['pct_K','pct_U','pct_O','index_pct']]);mem.updateFields();fs=[];scores=[]
for f in metrics.getFeatures():
 k,u,o=int(f['K']),int(f['U']),int(f['O']);pk,pu,po=100*k/26,100*u/570,100*o/33;score=(pk+pu+po)/3 if f['tourism'] else None;nf=QgsFeature(mem.fields());nf.setGeometry(f.geometry());nf.setAttributes(f.attributes()+[pk,pu,po,score]);fs.append(nf)
 if score is not None:scores.append(score)
assert mem.dataProvider().addFeatures(fs)[0]
op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName='hex_percent_metrics';op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer;r=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(GPKG),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
template=W.parent/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07/gis/Kazan_Tourism_Final.qgz';assert p.read(str(template))
for l in p.mapLayers().values():
 old=l.source();suffix=old[old.index('|'):];renderer=l.renderer().clone();labeling=l.labeling().clone() if l.labeling() else None;labels=l.labelsEnabled();subset=l.subsetString();opacity=l.opacity()
 l.setDataSource(str(GPKG)+suffix,l.name(),'ogr');assert l.isValid();l.setSubsetString(subset);l.setRenderer(renderer);l.setOpacity(opacity)
 if labeling:l.setLabeling(labeling);l.setLabelsEnabled(labels)
extra=QgsVectorLayer('Point?crs=EPSG:32639','Ориентиры полного туристского слоя','memory');extra.dataProvider().addAttributes([QgsField('name',QVariant.String)]);extra.updateFields();wanted={'millennium':'Мост Миллениум','kaban_bank':'Набережная озера Кабан','kremlin_bank':'Кремлёвская набережная','baumana':'Улица Баумана','gorky':'Парк Горького','victorypark':'Парк Победы'};features=[]
for key in ['all_places_points','all_places_lines','all_places_areas']:
 for f in load(key).getFeatures():
  if f['place_id'] not in wanted:continue
  g=f.geometry();point=g.interpolate(g.length()/2) if g.type()==QgsWkbTypes.LineGeometry else g.pointOnSurface()
  if point.isEmpty():continue
  nf=QgsFeature(extra.fields());nf.setGeometry(point);nf.setAttributes([wanted[f['place_id']]]);features.append(nf)
assert extra.dataProvider().addFeatures(features)[0];op.layerName='map_landmarks_full';r=QgsVectorFileWriter.writeAsVectorFormatV3(extra,str(GPKG),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError
extra=load('map_landmarks_full');extra.setName('Дополнительные ориентиры');extra.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#425457','outline_color':'white','outline_width':'.2','size':'1.2'}));pal=QgsPalLayerSettings();pal.fieldName='name';t=QgsTextFormat();t.setFont(QFont('Arial',7));t.setSize(7);t.setColor(QColor('#52595b'));b=QgsTextBufferSettings();b.setEnabled(True);b.setColor(QColor('white'));b.setSize(.5);t.setBuffer(b);pal.setFormat(t);pal.dist=1;extra.setLabeling(QgsVectorLayerSimpleLabeling(pal));extra.setLabelsEnabled(True);p.addMapLayer(extra)
for key in ['all_places_points','all_places_lines','all_places_areas','review_source_ledger','program_source_ledger','geometry_recovery']:
 l=load(key);p.addMapLayer(l);p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(False)
layout=p.layoutManager().layouts()[0];detail=layout.itemById('detail');overview=layout.itemById('overview');boundary=next(l for l in p.mapLayers().values() if l.source().endswith('layername=walk15_extent'));city=next(l for l in p.mapLayers().values() if l.source().endswith('layername=kazan_boundary'))
detail.setKeepLayerStyles(False);detail.setLayers([extra]+detail.layers());box=QgsRectangle(boundary.extent());box.scale(1.04);detail.zoomToExtent(box)
box=QgsRectangle(city.extent());box.combineExtentWith(detail.extent());box.scale(1.02);overview.zoomToExtent(box)
stats=json.loads((ROOT/'Показатели_итогового_каркаса.json').read_text(encoding='utf-8'));account=json.loads((ROOT/'Итоги_полного_учёта.json').read_text(encoding='utf-8'));states=account['review_pair_status']
for item in layout.items():
 if isinstance(item,QgsLayoutItemLabel):
  text=item.text()
  if text.startswith('К > 0 или У > 0 — исходный отбор.'):
   item.setText(f"К > 0 или У > 0 — исходный отбор.\n{stats['tourist_hexes']} исходных + {stats['connector_hexes']} связующих\n= {stats['total_hexes']} ячеек. Сетка: 250 м.");item.attemptResize(QgsLayoutSize(103,21))
  elif text.startswith('Туристский каркас:'):
   item.setText('Реки и озёра целиком не включаются. Улицы учитываются по конкретным адресам, названным местам и выделенным прогулочным участкам.')
  elif text.startswith('Туристские данные:'):
   item.setText('Источники: 570 отзывов, 26 коммерческих и 33 официальные программы; OSM 03.11.2026. © OpenStreetMap contributors, ODbL. Уточнение участков: 07.12.2026.')
  elif text.startswith('I = '):
   item.setText('I = (100К/26 + 100У/570 + 100О/33) / 3. В каждой ячейке считаются уникальные ID; повтор объекта или отзыва внутри ячейки частоту не увеличивает.')
 # Display a concise completeness statement in the available left-column space, below the legend.
note=QgsLayoutItemLabel(layout);layout.addLayoutItem(note)
note.setText(f"Привязка исходных упоминаний:\n{states.get('mapped',0)} из 5169 пар «отзыв — место»\nотнесены к конкретным местам.\n{states.get('unresolved_section',0)} — участок не установлен;\n{states.get('unresolved_location',0)} — нет точного адреса / филиала;\n{states.get('broad_context',0)} — общие названия районов;\n{states.get('outside_city',0)} — вне границы Казани;\n{states.get('excluded_false_match',0)} — ложные совпадения.\nВсе записи и решения сохранены.")
note.setFont(QFont('Arial',7));note.setFontColor(QColor('#52595b'));note.attemptMove(QgsLayoutPoint(9,239));note.attemptResize(QgsLayoutSize(103,39))
for item in layout.items():
 if isinstance(item,QgsLayoutItemMap):item.setKeepLayerStyles(False);item.refresh()
layout.refresh();p.setFilePathStorage(Qgis.FilePathType.Relative);p.setTitle('Туристский каркас Казани · уточнённые участки');p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(detail.extent(),p.crs()));assert p.write(str(OUT/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(OUT/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert exporter.exportToPdf(str(OUT/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
assert detail.extent().contains(boundary.extent());assert overview.extent().contains(city.extent())
(ROOT/'Параметры_цвета_и_охвата.json').write_text(json.dumps({'index':'(100*K/26+100*U/570+100*O/33)/3','min':min(scores),'max':max(scores),'fixed_class_counts':[sum(lo<s<=hi for s in scores) for lo,hi in [(0,1),(1,5),(5,10),(10,20),(20,100)]],'all_framework_in_detail':True,'city_in_overview':True,'formula_unchanged':True,'service_fields_retained':True,'services_not_given_unagreed_weight':True},ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name);print('COMPLETE_MAP_RENDERED',json.dumps(stats,ensure_ascii=False),flush=True)
