import json
import sys
from pathlib import Path
from qgis.core import QgsApplication,QgsCoordinateTransform,QgsGeometry,QgsProject,QgsVectorLayer

root=Path('outputs/NIR3_LOCAL_STAGE2_2').resolve()
sys.path.insert(0,str(root/'04_Код'))
from spatial import CRS,DISTRICTS,layer

app=QgsApplication([],False)
app.initQgis()
data=json.loads((root/'04_Код/Источники/qa_selected.json').read_text('utf-8'))
city=QgsGeometry.unaryUnion([f.geometry() for f in layer(Path(data['gpkg']),'kazan_boundary').getFeatures()])
v=QgsVectorLayer(str(root/'04_Код/Источники/geometry_l22.geojson'),'geometry','ogr')
transform=QgsCoordinateTransform(v.crs(),CRS,QgsProject.instance())
districts=[]
for f in v.getFeatures():
    g=f.geometry()
    g.transform(transform)
    print(f['name'],round(g.area()/1e6,4),round(g.intersection(city).area()/g.area(),4),g.boundingBox().toString(0))
    if f['place_id'] in DISTRICTS:
        districts.append(g)
union=QgsGeometry.unaryUnion(districts)
print('union, city, overlap (km2)',union.area()/1e6,city.area()/1e6,union.intersection(city).area()/1e6)
