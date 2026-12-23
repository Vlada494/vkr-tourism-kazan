import os,sys
from pathlib import Path
from zipfile import ZipFile
from inspect_data import *
from qgis.core import QgsApplication,QgsProject,QgsVectorLayer
app=QgsApplication([],False); app.initQgis()
p=ROOT/'2026-11-12/3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
with ZipFile(p) as z:
    project_path=Path('work/geo_inputs.qgz').resolve()
    project_path.write_bytes(z.read(z.namelist()[0]))
project=QgsProject.instance()
assert project.read(str(project_path))
for layer in project.mapLayers().values():
    print(layer.name(),layer.featureCount(),layer.crs().authid(),layer.source())
    if any(x in layer.source() for x in ('_rest','_park','_green','_network','_heritage')):
        print('   ',layer.fields().names())
        for f in list(layer.getFeatures())[:2]:
            print('   ',f.attributes()[:18])
project.clear()
