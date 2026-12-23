from pathlib import Path
import shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase
ROOT=Path(__file__).resolve().parents[1]/'outputs/Границы_К_И_У_2026-12-07/Пешеходный_вариант_15_мин'
app=QgsApplication([],False);app.initQgis()
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
p=QgsProject.instance();assert p.read(str(ROOT/'gis/Kazan_Walk15.qgz'))
extent=next(l for l in p.mapLayers().values() if l.source().endswith('layername=walk15_extent'));extent.setName('Граница пешеходного каркаса · вариант 15 минут')
extent.renderer().setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#79384b','outline_width':'.55','joinstyle':'round'}));extent.setOpacity(1)
official=next(l for l in p.mapLayers().values() if l.source().endswith('layername=official_only_hex'))
official.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#b6a1b7','outline_color':'#958197','outline_width':'.13'}));official.setOpacity(.38)
p.layerTreeRoot().findLayer(extent.id()).setItemVisibilityChecked(True)
p.layerTreeRoot().insertChildNode(0,p.layerTreeRoot().findLayer(extent.id()).clone());p.layerTreeRoot().removeChildNode(p.layerTreeRoot().findLayers()[-1]) if False else None
# Move the existing layer node to the top without leaving a duplicate.
nodes=[n for n in p.layerTreeRoot().findLayers() if n.layerId()==extent.id()]
for n in nodes[1:]:n.parent().removeChildNode(n)
for layout in p.layoutManager().layouts():
 for item in list(layout.items()):
  if isinstance(item,QgsLayoutItemMap):
   old=[l for l in item.layers() if l.id()!=extent.id()];item.setKeepLayerStyles(False);item.setLayers([extent]+old);item.setKeepLayerSet(True);item.refresh()
  elif isinstance(item,QgsLayoutItemShape):
   if item.symbol().color().alpha()==0:
    item.setSymbol(QgsFillSymbol.createSimple({'color':'182,161,183,97','outline_color':'149,129,151,140','outline_width':'.13'}))
 label=QgsLayoutItemLabel(layout);layout.addLayoutItem(label);label.setText('Граница пешеходного каркаса · вариант 15 минут');label.setFont(QFont('Arial',9));label.setFontColor(QColor('#263d43'));label.attemptMove(QgsLayoutPoint(18,262));label.attemptResize(QgsLayoutSize(188,7))
 line=QgsLayoutItemPolyline([QgsPointXY(0,0),QgsPointXY(6,0)],layout) if False else None
 box=QgsLayoutItemShape(layout);box.setShapeType(QgsLayoutItemShape.Rectangle);box.setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#79384b','outline_width':'.55'}));layout.addLayoutItem(box);box.attemptMove(QgsLayoutPoint(10,263));box.attemptResize(QgsLayoutSize(6,4))
 layout.refresh();settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=220
 filename='01_Весь выявленный охват.png' if layout.name().startswith('01') else '02_Центральный фрагмент.png'
 assert QgsLayoutExporter(layout).exportToImage(str(ROOT/filename),settings)==QgsLayoutExporter.Success
p.setFilePathStorage(Qgis.FilePathType.Relative);assert p.write(str(ROOT/'gis/Kazan_Walk15.qgz'))
with open(ROOT/'00_ПРОЧИТАТЬ.txt','a',encoding='utf-8') as f:f.write('\nБордовая линия — граница объединения выбранных ячеек текущего пешеходного варианта К > 0 И У > 0 с пешеходными связями до 15 минут. Сохранены отдельные фрагменты и внутренние пустоты. Лиловый полупрозрачный тон — ячейки только официального предложения вне выбранного поля. Это расчётный вариант границы, а не установленная фактическими потоками граница.\n')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name);print('OUTLINE_ADDED',flush=True)
