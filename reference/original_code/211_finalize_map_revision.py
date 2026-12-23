from pathlib import Path
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase
root=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
app=QgsApplication([],False);app.initQgis()
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Tourism_Final.qgz'));layout=p.layoutManager().layouts()[0];detail=layout.itemById('detail');detail.setLayers([l for l in detail.layers() if not l.source().endswith('layername=kazan_boundary')]);detail.setKeepLayerSet(True);detail.refresh();layout.refresh();assert p.write(str(root/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(root/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;assert exporter.exportToPdf(str(root/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
assert not any(l.source().endswith('layername=kazan_boundary') for l in detail.layers());assert not any(l.source().endswith('layername=walk15_extent') for l in layout.itemById('overview').layers())
print('MAP_REVISION_FINALIZED')
