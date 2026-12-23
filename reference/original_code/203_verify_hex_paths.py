from pathlib import Path
import sqlite3,json,sys
from qgis.core import *
app=QgsApplication([],False);app.initQgis()
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'outputs/Границы_туристского_каркаса_2026-12-07'
base=root/'gis/Kazan_Tourism_Boundary.gpkg';paths=root/'gis/Kazan_Real_Path_Scenarios.gpkg';report={}
for file in [base,paths]:
 db=sqlite3.connect('file:'+file.as_posix()+'?mode=ro',uri=True);assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
 for (name,) in db.execute("select table_name from gpkg_contents where data_type='features'"):
  l=QgsVectorLayer(str(file)+'|layername='+name,name,'ogr');assert l.isValid()
  for f in l.getFeatures():assert not f.geometry().isEmpty() and f.geometry().isGeosValid(),(file.name,name,f.id())
  report[name]=l.featureCount()
 db.close()
def layer(file,name):return QgsVectorLayer(str(file)+'|layername='+name,name,'ogr')
allhex={f['hex_id']:f for f in layer(base,'hex_all').getFeatures()};selected={k:f for k,f in allhex.items() if int(f['K'])>0 or int(f['U'])>0}
assert len(selected)==95 and report['official_only_hex']==42 and report['strict_ku_hex']==26
union=QgsGeometry.unaryUnion([f.geometry() for f in selected.values()]);actual=next(layer(base,'tourism_extent').getFeatures()).geometry();assert union.symDifference(actual).area()<.01
assert sum(int(f['hex_count']) for f in layer(base,'tourism_components').getFeatures())==95
for mode in ['walk','drive']:
 for f in layer(paths,mode+'_paths').getFeatures():
  g=f.geometry();assert abs(g.length()-float(f['distance_m']))<.01,(mode,f.id(),'distance')
  pts=g.asMultiPolyline()[0];assert selected[f['from_hex']].geometry().distance(QgsGeometry.fromPointXY(pts[0]))<.01
  assert selected[f['to_hex']].geometry().distance(QgsGeometry.fromPointXY(pts[-1]))<.01
 chosen={f['hex_id']:f for f in layer(paths,mode+'_scenario_hex').getFeatures()};connectors={f['hex_id']:f for f in layer(paths,mode+'_connector_hex').getFeatures()}
 assert set(selected).issubset(chosen);assert set(connectors)==set(chosen)-set(selected)
 expected=QgsGeometry.unaryUnion([f.geometry() for f in chosen.values()]);actual=next(layer(paths,mode+'_scenario_extent').getFeatures()).geometry();assert expected.symDifference(actual).area()<.01
metrics=list(layer(paths,'hex_scenario_metrics').getFeatures());assert len(metrics)==11572
for f in metrics:
 for mode in ['walk','drive']:assert bool(f[mode+'_included'])==(bool(f['tourism']) or float(f[mode+'_m'])>.01)
for projectfile in ['Kazan_Tourism_Boundary.qgz','Kazan_Real_Path_Scenarios.qgz']:
 p=QgsProject();assert p.read(str(root/'gis'/projectfile));assert all(l.isValid() for l in p.mapLayers().values())
result={'passed':True,'checks':['GeoPackage integrity, all feature geometries','selection recomputed from K and U','initial and scenario boundaries equal unions of their hexes','all path distances match geometries; endpoints inside declared tourist hexes','connector and full-grid indicators consistent','both QGIS projects reopen with valid layers'],'counts':report}
(root/'Проверка_расчётов.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
