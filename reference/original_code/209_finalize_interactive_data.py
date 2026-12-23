import json
from pathlib import Path
from qgis.core import QgsGeometry
from shapely.geometry import shape
p=Path('sites/kazan-tourism/dist');d=json.loads((p/'data.json').read_text(encoding='utf-8'))
for f in d['object_geometries']['features']:
 pid=f['properties']['pid'];g=f['geometry']
 if g['type']=='MultiPoint':d['objects'][pid]['markers']=g['coordinates']
 elif pid in {'alan_ash','guse'}:
  q=QgsGeometry();q.fromWkb(shape(g).wkb)
  parts=q.asGeometryCollection() if q.isMultipart() else [q]
  d['objects'][pid]['markers']=[json.loads(x.pointOnSurface().asJson(6))['coordinates'] for x in parts]
s=json.dumps(d,ensure_ascii=False,separators=(',',':'));(p/'data.json').write_text(s,encoding='utf-8');(p/'data.js').write_text('window.KAZAN_DATA='+s+';',encoding='utf-8');print('Markers',sum(len(x.get('markers',[x['marker']])) for x in d['objects'].values()))
