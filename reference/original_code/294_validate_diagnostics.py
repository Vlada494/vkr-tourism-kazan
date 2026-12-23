from pathlib import Path
import runpy,csv,json,math,hashlib,zipfile,shutil
from lxml import html
from shapely.geometry import shape,Point
from shapely.ops import transform
import networkx as nx

W=Path(__file__).resolve().parent
D=runpy.run_path(str(W/'complete_diagnostics.py'))
O=D['OUT'];G=D['G'];grid=D['grid'];hp=D['hp'];frame=D['frame'];TM=D['TM']
def rows(n):return list(csv.DictReader((O/'tables'/n).open(encoding='utf-8-sig',newline='')))
checks={}
checks['source_hashes_unchanged']=all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in D['before'].items())
checks['old_boundary_copy_exact']=(O/'gis/10_Исходный_каркас_без_изменений.geojson').read_bytes()==(D['V9']/'gis/current_boundary.geojson').read_bytes()
zz=json.loads((O/'gis/07_Гексагоны_диагностики.geojson').read_text(encoding='utf-8'))['features']
checks['all_871_grid_geometries_exact']=len(zz)==871 and all(shape(f['geometry']).equals(shape(old['geometry'])) for f,old in zip(zz,D['hf']))
checks['all_export_geometries_valid']=all(shape(f['geometry']).is_valid and not shape(f['geometry']).is_empty for p in (O/'gis').glob('*.geojson') for f in json.loads(p.read_text(encoding='utf-8'))['features'])
candidates=rows('11_Внешние_точки_потенциала.csv')
checks['external_candidates_meet_15min_and_snap_100m']=len(candidates)==14 and all(float(r['frame_min'])<=15 and float(r['snap_m'])<=100 and r['inside_framework']=='0' for r in candidates)
outside=[]
for r in candidates:
 rid=r['resource_id']
 if rid.startswith('OSM_node_'):g=Point(D['xy'][int(rid.split('_')[-1])])
 else:g=D['pg'][{'R07':'P04','R08':'P05','R09':'P07','R10_P09':'P09'}[rid]]
 outside.append(not g.intersects(frame))
checks['strict_external_full_resource_geometry']=all(outside)
checks['unfinished_bridge_not_in_graph']=all(d['way']!=82171791 for a,b,d in G.edges(data=True))
paths=json.loads((O/'gis/05_Короткие_расчётные_связи.geojson').read_text(encoding='utf-8'))['features']
checks['short_connections_length_consistent']=len(paths)==2 and all(abs(transform(TM,shape(f['geometry'])).length-75*float(f['properties']['walk_min']))<.01 and transform(TM,shape(f['geometry'])).length<=750 for f in paths)
checks['unique_respondent_union_in_cells']=all(int(r['M_respondents'])==len(set(filter(None,r['M_actors'].split(';'))))<=74 for r in rows('09_Диагностика_пяти_признаков_по_гексагонам.csv'))
checks['four_water_cells_match_rule']=sum(r['O_geometric']=='1' for r in rows('09_Диагностика_пяти_признаков_по_гексагонам.csv'))==4
# Independently check selected service results with forward shortest paths from the actual cell anchor.
sample=[]
for r in candidates[:3]:
 h=r['hex_ids'].split(';')[0];n=D['anchors'][h]
 for kind in ['food','wc','wc_unknown']:
  vals=[]
  for s in D['services']:
   if s['kind']!=kind or not s['snap_valid']:continue
   try:vals.append(nx.shortest_path_length(G,n,s['node'],weight='weight')+s['snap_m'])
   except nx.NetworkXNoPath:pass
  expected=min(vals) if vals else None;got=D['catch'][kind].get(n)
  sample.append((expected is None and got is None) or (expected is not None and got is not None and abs(expected-got[0])<.001))
checks['forward_service_paths_match_reverse_calculation']=all(sample)
doc=html.fromstring((O/'00_Проверка_алгоритма_и_результаты.html').read_text(encoding='utf-8'))
checks['report_links_valid']=all((O/u).exists() for u in doc.xpath('//a/@href') if not u.startswith(('http','#')))
checks['report_final_counts_consistent']='14 внешних ресурсных точек-кандидатов' in doc.text_content() and '15 внешних ресурсных точек-кандидатов' not in doc.text_content()
checks['csv_shapes_valid']=all(None not in r and all(v is not None for v in r.values()) for p in (O/'tables').glob('*.csv') for r in csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
assert all(checks.values()),checks
(O/'audit/Проверка_готового_комплекта.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,O/'code'/Path(__file__).name)
with zipfile.ZipFile(O/'Кингисепп_диагностика_и_точки_потенциала.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in O.rglob('*'):
  if p.is_file() and p.suffix!='.zip':z.write(p,p.relative_to(O))
print(json.dumps(checks,ensure_ascii=False,indent=2))
