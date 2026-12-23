from pathlib import Path
import os
from qgis.core import QgsApplication,QgsProject,QgsLayoutItemMap
app=QgsApplication([],False,str(Path('work/p1_qgis_reopen/profile').resolve()))
app.initQgis()
p=QgsProject()
f=Path('work/p1_qgis_reopen/Казань_НИР3_П1–П4.qgz').resolve()
assert p.read(str(f))
assert all(l.isValid() for l in p.mapLayers().values())
assert len(p.layoutManager().printLayouts())==7
for lay in p.layoutManager().printLayouts():
    maps=[item for item in lay.items() if isinstance(item,QgsLayoutItemMap)]
    for m in maps:
        assert m.layers() and all(l.isValid() for l in m.layers())
    print(lay.name(),len(maps),flush=True)
print('layers',len(p.mapLayers()),flush=True)
p.clear()
os._exit(0)
