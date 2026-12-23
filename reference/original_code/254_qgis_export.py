from pathlib import Path
import json,sys,shutil
from qgis.core import *
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor,QFont
C=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'));R=Path(C['root']);ED=Path(C['export'])/'05_Редактируемые_материалы';SRC=R/'Исходники сборки';DEST=SRC/'ГИС';DEST.mkdir(exist_ok=True)
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();crs=QgsCoordinateReferenceSystem('EPSG:32639');p.setCrs(crs)
for name in ['diagnosis_sectors','frame_boundary','sample','frame_cells','water','roads_context','overlap_cells','overlap_places']:
 for suffix in ['.geojson','.qml']:
  src=ED/(name+suffix)
  if src.exists():shutil.copy2(src,DEST/src.name)
def load(name,title):
 l=QgsVectorLayer(str(DEST/(name+'.geojson')),title,'ogr');assert l.isValid();p.addMapLayer(l);return l
water=load('water','Вода · OSM 03.11.2026');roads=load('roads_context','Улицы · OSM 03.11.2026');sample=load('sample','Пределы выборки · 925 ячеек');sectors=load('diagnosis_sectors','Пять пересекающихся признаков');frame=load('frame_boundary','Граница туристского каркаса')
water.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#cfe5ed','outline_style':'no'}));roads.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#bec7c1','line_width':'.09'}));sample.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#f1f1ef','outline_color':'#a5aaa7','outline_width':'.06'}));frame.renderer().setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#164e36','outline_width':'.45'}))
colors={'influence':'#397fbd','potential':'#56a783','local':'#c89736','conflict':'#a85640','restriction':'#85788f'};labels={'influence':'Туристское использование и восприятие','potential':'Зона потенциала','local':'Значимые места горожан','conflict':'Конфликты и помехи','restriction':'Зона ограничений'}
sectors.setRenderer(QgsCategorizedSymbolRenderer('zone',[QgsRendererCategory(k,QgsFillSymbol.createSimple({'color':v,'outline_color':'white','outline_width':'.025'}),labels[k]) for k,v in colors.items()]))
for name in ['frame_cells','overlap_cells','overlap_places']:l=load(name,name);p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(False)
layers=[frame,sectors,sample,roads,water];p.layerTreeRoot().setHasCustomLayerOrder(True);p.layerTreeRoot().setCustomLayerOrder(layers)
tr=QgsCoordinateTransform(sample.crs(),crs,p);extent=tr.transformBoundingBox(sample.extent());extent.scale(1.09)
settings=QgsMapSettings();settings.setLayers(layers);settings.setDestinationCrs(crs);settings.setExtent(extent);settings.setOutputSize(QSize(3840,2160));settings.setBackgroundColor(QColor('white'));settings.setOutputDpi(240)
job=QgsMapRendererParallelJob(settings);job.start();job.waitForFinished();assert job.renderedImage().save(str(R/'Проверка/09_QGIS_рендер_3840.png'))
p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,crs));p.setTitle('Казань · проверенная диагностика · защита 11.12.2026');assert p.write(str(DEST/'Казань_защита.qgz'))
assert p.read(str(DEST/'Казань_защита.qgz'));assert all(l.isValid()for l in p.mapLayers().values());(R/'Проверка/QGIS_проверка.json').write_text(json.dumps(dict(layers=len(p.mapLayers()),all_valid=True,output_size=[3840,2160],crs='EPSG:32639',relative_paths=True),ensure_ascii=False),encoding='utf-8');print('QGIS PASS')
