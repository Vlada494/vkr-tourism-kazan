from pathlib import Path
from qgis.core import QgsApplication,QgsVectorLayer,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsProject

app=QgsApplication([],False)
app.initQgis()
root=Path('outputs/NIR3_LOCAL_STAGE2_2/01_QGIS').resolve()
for tab in ('local_point','local_line','local_area'):
    v=QgsVectorLayer(f'{root / "local_l22.gpkg"}|layername={tab}',tab,'ogr')
    v.setSubsetString('"panel"=\'BB\'')
    for f in v.getFeatures():
        g=f.geometry()
        parts=g.asGeometryCollection()
        print(f['name'],f['geo_id'],g.boundingBox().toString(0),f['geo_source'][:160])
        if len(parts)>1:
            print([(round(p.length()),p.boundingBox().toString(0)) for p in parts])
