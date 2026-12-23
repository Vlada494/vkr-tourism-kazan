from pathlib import Path
import json,shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor
from qgis.PyQt.QtXml import QDomDocument
ROOT=Path(__file__).resolve().parents[1];ED=ROOT/'05_Редактируемые_материалы';QA=ROOT/'06_Проверка'
app=QgsApplication([],False);app.initQgis()
original=Path(r'C:\Users\Vlada\Documents\Codex\2026-12-05\new-chat-3\outputs\Границы_К_И_У_2026-12-07\Пешеходный_вариант_15_мин\gis\Kazan_Walk15.qgz')
old=QgsProject();ok=old.read(str(original))
oldcheck=dict(read=ok,layers=[dict(name=l.name(),valid=l.isValid())for l in old.mapLayers().values()])
(QA/'Исходный_QGIS_проверка.json').write_text(json.dumps(oldcheck,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(original,ED/'sources/Исходный_Kazan_Walk15.qgz')
cfg=json.loads((ED/'palette_extents.json').read_text(encoding='utf-8'))
p=QgsProject();crs=QgsCoordinateReferenceSystem('EPSG:32639');p.setCrs(crs);p.setTitle('НИР-3: проверенный экспорт Казани, 11.12.2026')
layers={}
def layer(file,name):
 l=QgsVectorLayer(str(ED/file),name,'ogr');assert l.isValid(),file;p.addMapLayer(l);layers[file]=l;return l
water=layer('water.geojson','Вода');water.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#E6EFF3','outline_style':'no'}))
roads=layer('roads_context.geojson','Улицы и дороги');roads.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#AABFC9','line_width':'.14'}))
sample=layer('sample.geojson','Охват расчёта');sample.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#F4F4F4','outline_color':'#D6DADB','outline_width':'.08'}));sample.renderer().symbol().setOpacity(.15)
frame=layer('frame_cells.geojson','Исходные ячейки')
cats=[]
for val,label,col in [('tourism','Туристские ячейки','#83BBD0'),('connector','Связующие ячейки','#BDE4D9')]:
 symbol=QgsFillSymbol.createSimple({'color':col,'outline_color':'white','outline_width':'.06'});symbol.setOpacity(.62);cats.append(QgsRendererCategory(val,symbol,label))
frame.setRenderer(QgsCategorizedSymbolRenderer('role',cats))
sectors=layer('diagnosis_sectors.geojson','Признаки диагностики')
cats=[]
for z,c in cfg['colors'].items():
 symbol=QgsFillSymbol.createSimple({'color':c,'outline_color':'white','outline_width':'.04'});symbol.setOpacity(.62);cats.append(QgsRendererCategory(z,symbol,cfg['labels'][z]))
sectors.setRenderer(QgsCategorizedSymbolRenderer('zone',cats))
boundary=layer('frame_boundary.geojson','Граница исходного каркаса');boundary.renderer().setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#4D9C8C','outline_width':'.35'}))
over=layer('overlap_cells.geojson','Совпадение в ячейке');over.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#E6B75C','outline_color':'white','outline_width':'.06'}));over.renderer().symbol().setOpacity(.62)
places=layer('overlap_places.geojson','Совпадение по именованному месту')
for code,title,ls in [('R02','Структура исходного туристского каркаса',[boundary,frame,roads,water]),('R05','Пространственная диагностика: строгий критерий помех',[boundary,sectors,sample,roads,water]),('R06','Совпадение туристских и местных оснований',[boundary,over,roads,water])]:
 layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName(code);layout.pageCollection().pages()[0].setPageSize('A4',QgsLayoutItemPage.Portrait)
 titleitem=QgsLayoutItemLabel(layout);titleitem.setText(title);titleitem.setFont(QFont('Arial',12));layout.addLayoutItem(titleitem);titleitem.attemptMove(QgsLayoutPoint(15,10));titleitem.attemptResize(QgsLayoutSize(180,18))
 m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(15,30));m.attemptResize(QgsLayoutSize(180,150));m.setCrs(crs);m.setLayers(ls);m.setKeepLayerSet(True);m.zoomToExtent(QgsRectangle(*cfg['overview']));m.setMapRotation(0)
 legend=QgsLayoutItemLegend(layout);legend.setTitle('');legend.setLinkedMap(m);legend.setAutoUpdateModel(False);root=legend.model().rootGroup();root.clear()
 for l in ls:
  if l in [boundary,frame,sectors,sample,over]:root.addLayer(l)
 layout.addLayoutItem(legend);legend.attemptMove(QgsLayoutPoint(15,192))
 north=QgsLayoutItemLabel(layout);north.setText('С\n↑');north.setFont(QFont('Arial',12));layout.addLayoutItem(north);north.attemptMove(QgsLayoutPoint(183,33));north.attemptResize(QgsLayoutSize(12,18))
 scale=QgsLayoutItemScaleBar(layout);scale.setStyle('Single Box');scale.setLinkedMap(m);scale.setUnits(Qgis.DistanceUnit.Kilometers);scale.setUnitsPerSegment(2);scale.setNumberOfSegments(2);scale.setNumberOfSegmentsLeft(0);scale.setUnitLabel('км');layout.addLayoutItem(scale);scale.attemptMove(QgsLayoutPoint(20,170))
 attr=QgsLayoutItemLabel(layout);attr.setText('Данные: 07–10.12.2026; OSM 03.11.2026. Авторская обработка: 11.12.2026.\n© OpenStreetMap contributors · https://www.openstreetmap.org/copyright');attr.setFont(QFont('Arial',8));layout.addLayoutItem(attr);attr.attemptMove(QgsLayoutPoint(15,276));attr.attemptResize(QgsLayoutSize(185,15))
 p.layoutManager().addLayout(layout)
 dom=QDomDocument();layout.saveAsTemplate(str(ED/(code+'.qpt')),QgsReadWriteContext())
for file,l in layers.items():l.saveNamedStyle(str(ED/(Path(file).stem+'.qml')))
for l in p.mapLayers().values():p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(l in [boundary,sectors,sample,roads,water])
p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(*cfg['overview']),crs));target=ED/'Казань_НИР3_экспорт.qgz';assert p.write(str(target))
check=QgsProject();assert check.read(str(target));assert all(l.isValid()for l in check.mapLayers().values())
(QA/'Повторное_открытие_QGIS.json').write_text(json.dumps(dict(valid=True,layers=len(check.mapLayers()),layouts=[l.name()for l in check.layoutManager().layouts()],source_project_opened=ok),ensure_ascii=False,indent=2),encoding='utf-8')
print('QGIS project verified',len(check.mapLayers()),flush=True)
