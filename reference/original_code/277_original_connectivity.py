import sys,json,sqlite3,math,csv,shutil,heapq
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
import shapely
from shapely.geometry import shape,mapping,Point,LineString
from shapely.ops import transform,unary_union
from pyproj import Transformer
import networkx as nx

ROOT=Path(__file__).resolve().parents[1];B=Path(r'C:\Users\Vlada\Documents\Codex')
OLD=ROOT/'outputs/Гексагональное_зонирование_Казани_версия_2';OUT=ROOT/'outputs/Связность_и_развитие_каркаса_версия_3';OUT.mkdir(exist_ok=True)
T=json.loads((B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/data.json').read_text(encoding='utf-8'))
S=json.loads((B/'2026-12-08/ner-3/outputs/Пространственные_условия_Казани_2026-12-08/Карта/spatial-data.json').read_text(encoding='utf-8'))
raw=(OLD/'data.js').read_text(encoding='utf-8');D=json.loads(raw[len('window.HEX_DATA='):-1]);fs=D['hexes']['features']
to_m=Transformer.from_crs(4326,32639,always_xy=True).transform;to_ll=Transformer.from_crs(32639,4326,always_xy=True).transform
polys=[transform(to_m,shape(f['geometry'])) for f in fs];tree=shapely.STRtree(polys);frame=unary_union(polys)
def components(indices):
 remaining=set(indices);groups=[]
 while remaining:
  stack=[remaining.pop()];c=[]
  while stack:
   i=stack.pop();c.append(i)
   for jj in tree.query(polys[i].buffer(.3)):
    j=int(jj)
    if j in remaining and polys[i].boundary.intersection(polys[j].buffer(.3)).length>20:
     remaining.remove(j);stack.append(j)
  groups.append(c)
 return sorted(groups,key=lambda g:(-len(g),min(fs[i]['properties']['hex_id'] for i in g)))
groups=components(range(len(fs)));source_groups=components(i for i,f in enumerate(fs) if f['properties']['status']=='tourism')
print('COMPONENTS',len(groups),[len(g) for g in groups],flush=True)
geoms=[unary_union([polys[i] for i in g]) for g in groups];comp_tree=shapely.STRtree(geoms)
objects=T['objects']
def group_names(g):
 ids={p for i in g for p in fs[i]['properties']['places']};items=[(len(set(objects[p]['U'])),objects[p]['name']) for p in ids if p in objects]
 return [name for n,name in sorted(items,reverse=True)[:3]]
reports=[]
for n,g in enumerate(groups,1):
 for i in g:fs[i]['properties'].update(component_id=n,development_code='main' if n==1 else 'fragment')
 reports.append(dict(id=n,cells=len(g),names=group_names(g),is_main=n==1,gap_m=round(geoms[0].distance(geoms[n-1])),route_id=None))

def gpkg_geom(blob):
 env=(blob[3]>>1)&7;return shapely.from_wkb(blob[8+{0:0,1:32,2:48,3:48,4:64}[env]:])
netpath=Path(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
conn=sqlite3.connect(netpath);conn.row_factory=sqlite3.Row
blocked=set()
def no_walk(t):return t.get('foot') in {'no','private','permit'} or (t.get('access') in {'no','private','permit'} and t.get('foot') not in {'yes','designated','permissive'})
for r in conn.execute('select osm_type,osm_id,tags_json from barriers'):
 tags=json.loads(r['tags_json'])
 if r['osm_type']=='node' and (no_walk(tags) or (tags.get('barrier') in {'wall','fence','hedge','retaining_wall'} and tags.get('foot') not in {'yes','designated','permissive'})):blocked.add(int(r['osm_id']))
G=nx.DiGraph();xy={};skipped=0
for r in conn.execute('select geom,node_ids,tags_json from walk_candidates'):
 tags=json.loads(r['tags_json']);ids=json.loads(r['node_ids']);g=gpkg_geom(r['geom']);coords=list(g.coords)
 if no_walk(tags) or len(ids)!=len(coords):skipped+=1;continue
 direction=tags.get('oneway:foot','no')
 if tags.get('conveying') in {'forward','backward'}:direction='yes' if tags['conveying']=='forward' else '-1'
 for u,v,a,b in zip(ids,ids[1:],coords,coords[1:]):
  u=int(u);v=int(v)
  if u==v or u in blocked or v in blocked:continue
  length=math.dist(a[:2],b[:2])
  if length<.001:continue
  xy[u]=a[:2];xy[v]=b[:2]
  arcs=[(v,u)] if direction in {'-1','reverse'} else [(u,v)] if direction in {'yes','true','1'} else [(u,v),(v,u)]
  for a1,b1 in arcs:
   if not G.has_edge(a1,b1) or G[a1][b1]['weight']>length:G.add_edge(a1,b1,weight=length)
print('NETWORK',len(G),G.number_of_edges(),'blocked',len(blocked),flush=True)
nodes_by_comp=[[] for g in groups]
for node,coord in xy.items():
 pt=Point(coord)
 for j in comp_tree.query(pt):
  if geoms[j].covers(pt):nodes_by_comp[int(j)].append(node)
sources=nodes_by_comp[0];dist={n:0. for n in sources};prev={};heap=[(0.,n) for n in sources];heapq.heapify(heap)
while heap:
 cost,u=heapq.heappop(heap)
 if cost!=dist[u]:continue
 for v,edge in G[u].items():
  trial=cost+edge['weight']
  if trial<dist.get(v,float('inf')):dist[v]=trial;prev[v]=u;heapq.heappush(heap,(trial,v))
routes=[]
for n,report in enumerate(reports[1:],1):
 options=[u for u in nodes_by_comp[n] if u in dist]
 if not options:report.update(route_state='Нет рассчитанной связи по этой сети');continue
 target=min(options,key=lambda u:dist[u]);length=dist[target];chain=[target]
 while chain[-1] in prev:chain.append(prev[chain[-1]])
 chain.reverse()
 if len(chain)<2:continue
 geom=LineString([xy[u] for u in chain]);rid='LINK_%02d'%(n+1);minutes=length/75.
 prop=dict(id=rid,component_id=n+1,names=report['names'],length_m=round(length),walk_min=round(minutes,1),scenario='short' if minutes<=15 else 'long',rule='Shortest directed path from a network node inside the main component to a node inside the detached component; representative boundary-to-boundary connection, not a tourist itinerary',outside_m=round(geom.difference(frame).length))
 routes.append(dict(type='Feature',geometry=mapping(transform(to_ll,geom.simplify(1))),properties=prop));report.update(route_id=rid,walk_min=round(minutes,1),route_m=round(length),outside_m=prop['outside_m'],route_state='Короткая связь для проверки' if minutes<=15 else 'Дальняя связь: отдельный транспортный сценарий')
print('ROUTES',[(r['properties']['names'],r['properties']['walk_min']) for r in routes],flush=True)
# Candidate cells use the existing complete grid, not a geometric buffer as a development zone.
walkdb=sqlite3.connect(next((B/'2026-12-08/ner-3/work').glob('*walk*.gpkg')));walkdb.row_factory=sqlite3.Row
existing={f['properties']['hex_id'] for f in fs};routegeoms=[transform(to_m,shape(f['geometry'])) for f in routes];route_tree=shapely.STRtree(routegeoms)
resource_fs=[]
for key in ['okn','forming','culture']:
 for f in S['layers'][key]['features']:
  g=transform(to_m,shape(f['geometry']));gap=g.distance(frame)
  if not g.intersects(frame) and gap<=1000:
   resource_fs.append((g,key,f))
res_tree=shapely.STRtree([g for g,k,f in resource_fs]);candidates=[]
for row in walkdb.execute('select geom,hex_id from walk_hex_250'):
 hid=row['hex_id']
 if hid in existing:continue
 g=gpkg_geom(row['geom']);links=[]
 for j in route_tree.query(g):
  if g.intersection(routegeoms[j]).length>10:links.append(routes[int(j)]['properties']['id'])
 resources=[]
 for j in res_tree.query(g):
  rg,key,rf=resource_fs[int(j)]
  if g.intersects(rg):
   rp=rf['properties'];resources.append(dict(type=key,name=rp.get('name') or rp.get('name_ru') or rp.get('object_name') or 'Объект реестра',source=rp.get('source_layer',''),source_id=rp.get('source_fid'),distance_m=round(rg.distance(frame))))
 if not links and not resources:continue
 prop=dict(hex_id=hid,development_code='link_resource' if links and resources else 'link_candidate' if links else 'resource_candidate',route_ids=links,resources=resources,distance_to_frame_m=round(g.distance(frame)),min_resource_distance_m=min([r['distance_m'] for r in resources],default=None),status='candidate_outside',basis='Calculated network route and/or a recorded resource outside the fixed framework. Not included in the existing boundary.')
 candidates.append(dict(type='Feature',geometry=mapping(transform(to_ll,g)),properties=prop))
print('CANDIDATES',len(candidates),Counter if False else '',flush=True)
for p in D['places'].values():
 for ty in p['types']:
  ty['label']={1:'Сигнал туристской перегруженности',2:'Прямая оценка спокойствия',3:'Повседневное использование жителями',4:'Рекомендация жителя гостям'}[ty['code']]
D['meta']['code_labels']={0:'Нет локального основания',1:'Туристская перегруженность: сигнал',2:'Спокойствие: прямая оценка',3:'Повседневное использование',4:'Рекомендации жителей'}
D['development']=dict(boundary=T['boundary'],existing_paths=T['paths'],components=reports,routes=dict(type='FeatureCollection',features=routes),candidates=dict(type='FeatureCollection',features=candidates),meta=dict(search_radius_m=500,generated_radius_m=1000,short_walk_min=15,walking_speed_m_min=75,component_count=len(groups),source_component_count=len(source_groups),main_cells=len(groups[0]),network_nodes=len(G),network_arcs=G.number_of_edges(),blocked_nodes=len(blocked),network_source=str(netpath),network_date='03.11.2026',graph_topology='OSM node IDs; geometric crossings without a shared node are not connected',core_definition='Largest group of the existing 352 hexes connected by shared sides, not an intensity-defined tourism core'))
for name in ['index.html','app.js','style.css']:shutil.copy2(OLD/name,OUT/name)
shutil.copytree(OLD/'vendor',OUT/'vendor',dirs_exist_ok=True)
(OUT/'data.js').write_text('window.HEX_DATA='+json.dumps(D,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
for name,fc in [('Граница_существующего_каркаса',T['boundary']),('Варианты_связей',D['development']['routes']),('Кандидатные_ячейки_вне_границы',D['development']['candidates']),('Существующие_352_ячейки',D['hexes'])]:(OUT/(name+'.geojson')).write_text(json.dumps(fc,ensure_ascii=False),encoding='utf-8')
with (OUT/'Обособленные_фрагменты.csv').open('w',encoding='utf-8-sig',newline='') as stream:
 keys=['id','cells','names','is_main','gap_m','route_id','walk_min','route_m','outside_m','route_state'];w=csv.DictWriter(stream,fieldnames=keys,delimiter=';',extrasaction='ignore');w.writeheader();w.writerows([{**r,'names':'; '.join(r['names'])} for r in reports])
report=dict(existing_cells=len(fs),existing_connector_cells=sum(f['properties']['status']=='connector_candidate' for f in fs),components=len(groups),main_cells=len(groups[0]),source_components=len(source_groups),routes=len(routes),short_routes=sum(f['properties']['scenario']=='short' for f in routes),candidate_cells=len(candidates),boundary_preserved=True)
(OUT/'Проверка.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
