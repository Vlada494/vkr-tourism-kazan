from pathlib import Path
import shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase
W=Path(__file__).parent;ROOT=W.parent/'outputs/Туристский_каркас_Казани_полный_учёт_2026-12-07';OUT=ROOT/'Карта';app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(OUT/'gis/Kazan_Tourism_Final.qgz'));layout=p.layoutManager().layouts()[0]
for item in layout.items():
 if isinstance(item,QgsLayoutItemLabel) and item.text().startswith('Учёт исходных упоминаний:'):item.setText(item.text().replace('Все записи сохранены в реестре.','27 позиций программ — без точной привязки.\nВсе записи сохранены в реестре.'))
layout.refresh();assert p.write(str(OUT/'gis/Kazan_Tourism_Final.qgz'));e=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert e.exportToImage(str(OUT/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert e.exportToPdf(str(OUT/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name);print('FINAL_NOTE_ADDED')
