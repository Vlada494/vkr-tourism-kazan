from pathlib import Path
import shutil,json
from qgis.core import *
from qgis.PyQt.QtGui import QColor,QFontDatabase
ROOT=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07';GPKG=ROOT/'gis/Kazan_Tourism_Final.gpkg'
app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(ROOT/'gis/Kazan_Tourism_Final.qgz'));layout=p.layoutManager().layouts()[0];detail=layout.itemById('detail');overview=layout.itemById('overview')
bykey={}
for l in p.mapLayers().values():bykey.setdefault(l.source().split('layername=')[-1],l)
city=bykey['kazan_boundary'];boundary=bykey['walk15_extent'];boundary.setName('Граница туристского каркаса');bykey['connector_hex'].setName('Связующие ячейки')
detail.attemptMove(QgsLayoutPoint(113,25));detail.attemptResize(QgsLayoutSize(298,253));box=QgsRectangle(boundary.extent());box.scale(1.045);detail.zoomToExtent(box)
overview.attemptResize(QgsLayoutSize(94,105));box=QgsRectangle(city.extent());box.scale(1.025);overview.zoomToExtent(box)
basekeys=['kazan_boundary','osm_streets','osm_buildings','osm_green','osm_waterways','water','osm_settlement']
city.renderer().setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#616b70','outline_width':'.27'}))
mask=QgsVectorLayer(str(GPKG)+'|layername=overview_outside_city','За границей Казани · маска обзора','ogr')
if not mask.isValid():
 citygeom=QgsGeometry.unaryUnion([f.geometry() for f in city.getFeatures()]);outside=QgsRectangle(city.extent());outside.scale(4);g=QgsGeometry.fromRect(outside).difference(citygeom);g.convertToMultiType()
 mem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','mask','memory');f=QgsFeature();f.setGeometry(g);assert mem.dataProvider().addFeatures([f])[0]
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName='overview_outside_city';op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
 result=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(GPKG),p.transformContext(),op);assert result[0]==QgsVectorFileWriter.NoError,result
 mask=QgsVectorLayer(str(GPKG)+'|layername=overview_outside_city','За границей Казани · маска обзора','ogr')
mask.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'white','outline_style':'no'}));p.addMapLayer(mask);p.layerTreeRoot().findLayer(mask.id()).setItemVisibilityChecked(False)
overview.setKeepLayerStyles(False);overview.setLayers([city,mask]+[bykey[k] for k in basekeys if k!='kazan_boundary']);overview.setKeepLayerSet(True)
for item in layout.items():
 if isinstance(item,QgsLayoutItemLabel):
  old=item.text();x=item.pos().x();y=item.pos().y()
  if x<112 and 188<=y<=275:item.attemptMove(QgsLayoutPoint(x,y-44))
  if old=='Казань · рамка показывает область справа':item.attemptMove(QgsLayoutPoint(9,131))
  changes={'Средняя представленность, баллы':'Средняя представленность, %','Связующие ячейки · до 15 минут':'Связующие ячейки','Граница расчётного каркаса':'Граница туристского каркаса','До 1':'До 1%','Более 1–5':'Более 1–5%','Более 5–10':'Более 5–10%','Более 10–20':'Более 10–20%','Более 20':'Более 20%'}
  if old in changes:item.setText(changes[old])
  if old.startswith('I = '):item.setText('I = (100К/26 + 100У/570 + 100О/33) / 3 — средняя представленность по трём источникам, %. Это не доля туристов. Связующие ячейки выделены отдельно.')
  if old.startswith('Связи: модель'):item.setText('Туристский каркас: ячейки с К > 0 или У > 0 и связующие ячейки по пешеходной сети. Официальное предложение само по себе не включает ячейку в каркас.')
 elif isinstance(item,QgsLayoutItemShape):
  x=item.pos().x();y=item.pos().y()
  if x<112 and 188<=y<=275:item.attemptMove(QgsLayoutPoint(x,y-44))
 elif isinstance(item,QgsLayoutItemScaleBar):
  if item.linkedMap().id()=='overview':item.attemptMove(QgsLayoutPoint(12,121));item.setUnitsPerSegment(2);item.setNumberOfSegments(2)
  else:item.attemptMove(QgsLayoutPoint(117,268))
detail.setKeepLayerStyles(False);detail.setLayers([l for l in detail.layers() if l.id()!=city.id()]);detail.setKeepLayerSet(True);detail.refresh();overview.refresh();layout.refresh()
assert detail.extent().contains(boundary.extent()) and overview.extent().contains(city.extent())
p.setFilePathStorage(Qgis.FilePathType.Relative);assert p.write(str(ROOT/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(ROOT/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert exporter.exportToPdf(str(ROOT/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
meta=json.loads((ROOT/'Параметры_и_проверка.json').read_text(encoding='utf-8'));meta.update(legend_unit='percent, mean of three source shares',overview_extent=overview.extent().toString(),detail_extent=detail.extent().toString(),overview='city boundary and linked detail frame only; analytical hexes and framework outline omitted; outside-city masked white',boundary_label='Граница туристского каркаса');(ROOT/'Параметры_и_проверка.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
readme=ROOT/'00_ПРОЧИТАТЬ.txt';text=readme.read_text(encoding='utf-8').replace('баллов','%').replace('граница расчётного каркаса','граница туристского каркаса');text+='\nУточнение оформления: слева компактный обзор только Казани, с границей города и рамкой увеличения, без аналитических гексагонов и их обводок. Всё вне городской границы закрыто белой маской. Справа бордовая граница туристского каркаса по правилу К > 0 или У > 0 плюс связующие ячейки. Представленность подписана в процентах. Подпись связующих ячеек в легенде без указания 15 минут; расчётный порог в данных не изменён.\n';readme.write_text(text,encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name);print('REVISED_MAP_READY',flush=True)
