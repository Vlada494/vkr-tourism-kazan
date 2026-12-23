from pathlib import Path
import shutil
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase,QFont
root=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Tourism_Final.qgz'));layout=p.layoutManager().layouts()[0];changed=0
for item in layout.items():
 if not isinstance(item,QgsLayoutItemLabel):continue
 if item.text()=='Средняя представленность, %':
  item.setText('Средняя доля упоминаний\nв источниках, %');item.attemptMove(QgsLayoutPoint(9,149));item.attemptResize(QgsLayoutSize(103,10));changed+=1
 elif item.text().startswith('I = '):item.setText('I = (100К/26 + 100У/570 + 100О/33) / 3 — средняя доля упоминаний в источниках, %. Это не доля туристов. Связующие ячейки выделены отдельно.')
assert changed==1,changed
layout.refresh();assert p.write(str(root/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(root/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert exporter.exportToPdf(str(root/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
readme=root/'00_ПРОЧИТАТЬ.txt';s=readme.read_text(encoding='utf-8');s+='\nНазвание показателя в легенде: «Средняя доля упоминаний в источниках, %». Под упоминаниями в программах понимается представленность локализованного места в программе, в отзывах — наличие упоминания места в уникальном отзыве. Формула и данные не изменены.\n';readme.write_text(s,encoding='utf-8');shutil.copy2(__file__,root/'code'/Path(__file__).name);print('LEGEND_RENAMED',flush=True)
