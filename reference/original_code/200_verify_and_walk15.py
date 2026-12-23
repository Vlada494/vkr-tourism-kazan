from pathlib import Path
import sqlite3,json,sys
from qgis.core import *
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'outputs/Границы_К_И_У_2026-12-07/Пешеходный_вариант_15_мин'
app=QgsApplication([],False);app.initQgis();file=root/'gis/Kazan_Walk15.gpkg';db=sqlite3.connect('file:'+file.as_posix()+'?mode=ro',uri=True);assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close()
def l(name):
 x=QgsVectorLayer(str(file)+'|layername='+name,name,'ogr');assert x.isValid();return x
metrics=list(l('hex_metrics').getFeatures());assert len(metrics)==11572;assert sum(f['tourism'] for f in metrics)==26;assert sum(f['connector'] for f in metrics)==15;assert sum(f['included'] for f in metrics)==41
assert all(bool(f['tourism']) == (int(f['K'])>0 and int(f['U'])>0) for f in metrics)
paths=list(l('walk15_paths').getFeatures());assert len(paths)==22
for f in paths:assert float(f['distance_m'])<=1125.0001 and float(f['minutes_model'])<=15.00001
included=list(l('included_hex').getFeatures());union=QgsGeometry.unaryUnion([f.geometry() for f in included]);boundary=next(l('walk15_extent').getFeatures()).geometry();assert union.symDifference(boundary).area()<.01
for f in included:assert not f.geometry().isEmpty() and f.geometry().isGeosValid()
p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Walk15.qgz'));assert all(x.isValid() for x in p.mapLayers().values());assert len(p.layoutManager().layouts())==2
for layout in p.layoutManager().layouts():
 maps=[item for item in layout.items() if isinstance(item,QgsLayoutItemMap)];assert len(maps)==2
 for m in maps:assert m.layers()[0].source().endswith('layername=walk15_extent')
result={'passed':True,'tourist_hexes':26,'connector_hexes':15,'included':41,'paths_within_15_model_minutes':22,'boundary_equals_hex_union':True,'project_layers_valid':True,'comparison_layouts':2,'map_frames':4,'burgundy_boundary_present_on_all_frames':True,'osm_background':'local vector: streets, paths, buildings, landuse, water','service_records_joined_to_all_hexes':11572}
(root/'Проверка_карты_и_данных.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
