from pathlib import Path
from qgis.core import QgsApplication, QgsProject, QgsLayoutItemMap
import os, sys

app=QgsApplication([],False,str(Path('work/qgis-profile').resolve()))
app.initQgis()
for file in sys.argv[1:]:
    p=QgsProject()
    print('project',file,flush=True)
    print('open',p.read(file),flush=True)
    for l in p.mapLayers().values():
        if any(k in l.source() for k in ('kazan_barriers_250m','kazan_walk_250m','kazan_service_250m','kazan_heritage_250m','kazan_transport_250m')):
            print('layer',l.isValid(),l.featureCount() if l.isValid() else None,l.name(),flush=True)
    for lay in p.layoutManager().layouts():
        if not lay.name().startswith('Пространственная оценка'): continue
        items=[m.layers() for m in lay.items() if isinstance(m,QgsLayoutItemMap)]
        print('layout',lay.name(),[(len(it),sum(not v.isValid() for v in it)) for it in items],flush=True)
    p.clear()
os._exit(0)
