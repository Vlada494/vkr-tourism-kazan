from pathlib import Path
import json,csv,sqlite3,sys
from collections import defaultdict,Counter
from qgis.core import *
W=Path(__file__).parent;ROOT=Path(sys.argv[1]) if len(sys.argv)>1 else W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';OUT=ROOT/'Карта';GPKG=OUT/'gis/Kazan_Tourism_Final.gpkg'
app=QgsApplication([],False);app.initQgis();db=sqlite3.connect('file:'+GPKG.as_posix()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
reviewledger=[dict(r) for r in db.execute('select * from review_source_ledger')];programledger=[dict(r) for r in db.execute('select * from program_source_ledger')]
with open(ROOT/'sources/07_Пары_отзыв_место.csv',encoding='utf-8-sig',newline='') as f:raw=list(csv.DictReader(f))
assert len(raw)==len(reviewledger)==5169;assert {(r['place_id'],r['review_id']) for r in raw}=={(r['place_id'],r['source_id']) for r in reviewledger}
with open(ROOT/'sources/Реестр_570.csv',encoding='utf-8-sig',newline='') as f:reviews=list(csv.DictReader(f))
assert len(reviews)==570;ids={r['id'] for r in reviews};assert all(r['source_id'] in ids for r in reviewledger)
u=defaultdict(set);k=defaultdict(set);o=defaultdict(set)
for r in reviewledger:
 if r['state']=='mapped':
  hits=json.loads(r['hex_ids']);assert hits
  for h in hits:u[h].add(r['source_id'])
for r in programledger:
 if r['state'] in {'mapped','mapped_after_geometry_recovery'}:
  for h in json.loads(r['hex_ids']):(k if r['source']=='К' else o)[h].add(r['source_id'])
def load(key):
 l=QgsVectorLayer(str(GPKG)+'|layername='+key,key,'ogr');assert l.isValid();return l
metrics=list(load('hex_percent_metrics').getFeatures());assert len(metrics)==11572
for f in metrics:
 h=f['hex_id'];K,U,O=len(k[h]),len(u[h]),len(o[h]);assert (K,U,O)==(int(f['K']),int(f['U']),int(f['O'])),h
 assert bool(f['tourism'])==(K>0 or U>0);assert bool(f['included'])==(bool(f['tourism']) or bool(f['connector']))
 for key,num,denom in [('pct_K',K,26),('pct_U',U,570),('pct_O',O,33)]:assert abs(float(f[key])-100*num/denom)<1e-9
 if f['tourism']:assert abs(float(f['index_pct'])-(100*K/26+100*U/570+100*O/33)/3)<1e-9
 else:assert QgsVariantUtils.isNull(f['index_pct'])
for key in ['tourism_hex','connector_hex','walk15_extent','walk15_paths','all_places_points','all_places_lines','all_places_areas']:
 for f in load(key).getFeatures():assert not f.geometry().isEmpty() and f.geometry().isGeosValid(),(key,f.id())
for f in load('walk15_paths').getFeatures():assert float(f['distance_m'])<=1125.001 and abs(f.geometry().length()-float(f['distance_m']))<.02
expected=QgsGeometry.unaryUnion([f.geometry() for f in metrics if f['included']]);boundary=load('walk15_extent');actual=next(boundary.getFeatures()).geometry();assert expected.symDifference(actual).area()<.01
# Named waterfronts and landmarks remain represented; unqualified mentions need not be mapped.
checked={}
for pid in ['kaban_bank','millennium','kremlin_bank','kremlin','baumana','gorky','park_millennium']:
 rows=[r for r in reviewledger if r['place_id']==pid];assert rows and any(r['state']=='mapped' for r in rows),pid;hits=set(h for r in rows for h in json.loads(r['hex_ids']));assert hits.issubset({f['hex_id'] for f in metrics if f['tourism']});checked[pid]={'localized_reviews':len({r['source_id'] for r in rows if r['state']=='mapped'}),'source_reviews':len({r['source_id'] for r in rows}),'hexes':len(hits)}
# Long streets and water references must no longer reproduce their whole geometry.
for pid in ['kazanka','volga','prospect_street','osm_1dcfc24a918033','sredniy_kaban','upper_kaban']:
 hits=set(h for r in reviewledger if r['place_id']==pid for h in json.loads(r['hex_ids']))
 assert len(hits)<25,(pid,len(hits))
assert not any(json.loads(r['hex_ids']) for r in reviewledger if r['place_id'] in {'sredniy_kaban','upper_kaban','osm_1dcfc24a918033'})
assert any(r['state']=='unresolved_section' for r in reviewledger)
p=QgsProject.instance();assert p.read(str(OUT/'gis/Kazan_Tourism_Final.qgz'));assert all(l.isValid() for l in p.mapLayers().values());layout=p.layoutManager().layouts()[0];detail=layout.itemById('detail');overview=layout.itemById('overview');assert detail.extent().contains(boundary.extent());assert overview.extent().contains(load('kazan_boundary').extent());assert overview.overviews().asList()[0].linkedMap().id()=='detail'
result={'passed':True,'source_pair_ledger_complete':5169,'source_reviews':570,'all_hex_frequency_rows_recomputed_from_unique_source_ids':11572,'all_percentages_recomputed':True,'tourism_hexes':sum(f['tourism'] for f in metrics),'connector_hexes':sum(f['connector'] for f in metrics),'included':sum(f['included'] for f in metrics),'geometry_checks':'valid','boundary_equals_union':True,'all_framework_within_right_map':True,'all_city_in_left_map':True,'previously_omitted_features_checked':checked,'unlocated_records_preserved_and_not_invented':True,'review_pair_status':dict(Counter(r['state'] for r in reviewledger)),'program_position_status':dict(Counter(r['state'] for r in programledger))}
(ROOT/'Проверка_итоговой_карты.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
