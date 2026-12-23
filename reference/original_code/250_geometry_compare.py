from pathlib import Path
import json,sys,sqlite3
C=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));sys.path.insert(0,C['runtime']);import shapely
from shapely.geometry import shape
from shapely.ops import unary_union,transform
from pyproj import Transformer
R=Path(C['root']);D=json.loads((Path(C['export'])/'05_Редактируемые_материалы/sources/diagnosis_20261210.js').read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'));ids={f['properties']['hex_id']for f in D['hexes']['features']if f['properties']['in_framework']};tr=Transformer.from_crs(4326,32639,always_xy=True).transform;gg={f['properties']['hex_id']:transform(tr,shape(f['geometry']))for f in D['hexes']['features']if f['properties']['hex_id']in ids}
def geom(b):return shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])
db=sqlite3.connect('file:'+str(Path(C['qualified'])/'gis/Kazan_Tourism_Boundary.gpkg')+'?mode=ro',uri=True);base={h:geom(b)for h,b in db.execute('select hex_id,geom from hex_all')if h in ids};assert set(base)==ids;a=unary_union(list(base.values()));b=unary_union(list(gg.values()));out=dict(original_grid_area_m2=a.area,diagnostic_geojson_area_m2=b.area,difference_area_m2=b.area-a.area,symmetric_difference_m2=a.symmetric_difference(b).area,max_cell_hausdorff_m=max(base[h].hausdorff_distance(gg[h])for h in ids),ids_equal=True,note='Расчёт сети использует метрическую сетку GPKG. Показ использует сохранённую геометрию диагностики 10.12; расхождение координат приведено отдельно, геометрии не подгонялись.');(R/'Проверка/Сверка_метрической_сетки_и_GeoJSON.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(out)
