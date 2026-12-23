import collections,json,os,shutil,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
os.environ['QT_QPA_PLATFORM']='offscreen'
from qgis.core import QgsApplication,QgsProject,QgsVectorLayer
sys.stdout.reconfigure(encoding='utf-8');W=Path(__file__).resolve().parents[1]/'work/local_field_20261027';O=W/'deliverables';R=W/'relocated_project_check';R.mkdir(exist_ok=True)
Q=R/'Казань_проверка_переноса.qgz';shutil.copy2(W/'Казань_НИР3_все_результаты.qgz',Q)
a=QgsApplication([],False);a.initQgis();p=QgsProject.instance();assert p.read(str(Q));counts={}
for l in p.mapLayers().values():
 assert l.isValid(),l.name()
 if isinstance(l,QgsVectorLayer):
  assert l.providerType()=='ogr',l.name();n=l.featureCount();assert n>=0,(l.name(),n);assert n==sum(1 for f in l.getFeatures()),l.name();counts[l.name()]=n
assert len(p.layoutManager().layouts())==13
assert len([n for n in p.mapThemeCollection().mapThemes() if n.startswith('Локальное поле')])==3
copy=R/'Проверка_повторного_сохранения.qgz';p.setFileName(str(copy));assert p.write()
with zipfile.ZipFile(copy) as z:
 assert len([n for n in z.namelist() if n.endswith('.gpkg')])==2
 x=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.qgs'))))
 assert all(l.findtext('datasource').startswith('attachment:') for l in x.findall('.//projectlayers/maplayer') if l.attrib.get('type')=='vector')
result={'passed':True,'relocated_open_valid':True,'native_save_keeps_attachments':True,'layers':len(p.mapLayers()),'layouts':13,'memory_layers':0,'vector_feature_counts':counts}
(O/'Проверка_повторного_открытия_QGIS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='vector_feature_counts'},ensure_ascii=False))
p.clear();a.exitQgis()
