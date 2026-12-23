from pathlib import Path
import shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase,QColor
root=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Tourism_Final.qgz'));layout=p.layoutManager().layouts()[0]
official=next(l for l in p.mapLayers().values() if l.source().endswith('layername=official_only_hex'))
official.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#d78d89','outline_color':'#b96b68','outline_width':'.18'}));official.setOpacity(.58)
updated=0
for item in layout.items():
 if isinstance(item,QgsLayoutItemShape):
  c=item.symbol().color()
  if c.name()=='#b6a1b7':
   item.setSymbol(QgsFillSymbol.createSimple({'color':'215,141,137,148','outline_color':'185,107,104,148','outline_width':'.18'}));updated+=1
 elif isinstance(item,QgsLayoutItemMap):item.setKeepLayerStyles(False);item.refresh()
assert updated==1,updated
layout.refresh();assert p.write(str(root/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(root/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert exporter.exportToPdf(str(root/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
readme=root/'00_ПРОЧИТАТЬ.txt';s=readme.read_text(encoding='utf-8').replace('лиловые','бледно-красные').replace('лиловый','бледно-красный');s+='\nОфициальное предложение вне каркаса выделено бледно-красным: заливка #d78d89, обводка #b96b68, непрозрачность 58%. Состав данных и граница не менялись.\n';readme.write_text(s,encoding='utf-8')
shutil.copy2(__file__,root/'code'/Path(__file__).name);print('OFFICIAL_OFFER_RECOLORED',flush=True)
