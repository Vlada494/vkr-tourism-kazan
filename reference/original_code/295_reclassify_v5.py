import sys,json,sqlite3,math,heapq,csv,re,itertools,shutil,hashlib,html
from pathlib import Path
from collections import defaultdict,Counter
from urllib.parse import urlsplit,urlunsplit
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
import shapely,numpy as np,networkx as nx
from shapely.geometry import shape,mapping,Point,LineString,Polygon
from shapely.ops import transform,unary_union
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];B=Path(r'C:\Users\Vlada\Documents\Codex');OLD=R/'outputs/Казань_пять_зон_2026-12-10';OUT=R/'outputs/Переклассификация_Казань_пять_зон';OUT.mkdir(exist_ok=True)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
oldbytes=(OLD/'data.js').read_bytes();D=json.loads(oldbytes.decode('utf-8')[len('window.HEX_DATA='):-1]);T=load(B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/data.json');L=load(B/'2026-12-08/files-mentioned-by-the-user-2026/outputs/Карта_локального_слоя_Казани_зоны_2026-12-08/data.json');E=load(B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/experience-data.json');S=load(B/'2026-12-08/ner-3/outputs/Пространственные_условия_Казани_2026-12-08/Карта/spatial-data.json')
to_m=Transformer.from_crs(4326,32639,always_xy=True).transform;to_ll=Transformer.from_crs(32639,4326,always_xy=True).transform
existing=D['hexes']['features'];oldby={f['properties']['hex_id']:f for f in existing+D['development']['candidates']['features']};existing_ids={f['properties']['hex_id'] for f in existing};frame=unary_union([transform(to_m,shape(f['geometry'])) for f in existing]);city=unary_union([transform(to_m,shape(f['geometry'])) for f in T['city']['features']]);geom_by_pid={f['properties']['pid']:transform(to_m,shape(f['geometry'])) for f in T['object_geometries']['features']}
aliases={'L1_868484cf08b8':'ekiyat','L1_b7332cc7a450':'library','L1_d395caa4c9f7':'chakchak','L1_e8bf93171e55':'tatderevnya','L1_67eded96fb41':'circus','L1_8004899949a1':'zoo'}
def canonical(pid):
 seen=set()
 while pid in aliases and pid not in seen:seen.add(pid);pid=aliases[pid]
 return pid
def norm(s):return re.sub(r'[^а-яa-z0-9]+','',s.lower().replace('ё','е'))
def cleanurl(s):
 u=urlsplit(s);return urlunsplit((u.scheme.lower(),u.netloc.lower(),u.path.rstrip('/'),'',''))
name_groups=defaultdict(list);object_merges=[];duplicate_names_for_review=[]
for pid,p in T['objects'].items():name_groups[norm(p['name'])].append(pid)
for name,pids in name_groups.items():
 if len(pids)<2:continue
 root=sorted(pids,key=lambda x:(x.startswith('KZN_'),len(x),x))[0];g0=geom_by_pid.get(root,Point(to_m(*T['objects'][root]['marker'])))
 for pid in pids:
  if pid==root:continue
  g=geom_by_pid.get(pid,Point(to_m(*T['objects'][pid]['marker'])));gap=g.distance(g0)
  if gap<=30:aliases[pid]=root;object_merges.append(dict(from_id=pid,to_id=root,reason='Совпадает нормализованное название и геометрии пересекаются либо находятся в пределах 30 м',gap_m=gap))
  else:duplicate_names_for_review.append(dict(ids=[root,pid],name=T['objects'][pid]['name'],gap_m=gap))
review_canon={};seen={}
for k,v in T['reviews'].items():review_canon[k]=seen.setdefault(cleanurl(v['url']),k)
program_canon={};seen={}
for k,v in T['programs'].items():program_canon[k]=seen.setdefault((v['source'],cleanurl(v['url'])),k)
objects={}
for pid,p in T['objects'].items():
 g=geom_by_pid.get(pid,Point(to_m(*p['marker'])))
 if not g.intersects(city):continue
 cid=canonical(pid)
 if cid in objects:
  target=objects[cid]
  for field in ['K','O','U']:target[field]=sorted(set(target[field])|{(review_canon if field=='U' else program_canon)[x] for x in p[field]})
  target['hexes']=sorted(set(target['hexes'])|set(p['hexes']));target['geometry']=mapping(transform(to_ll,unary_union([transform(to_m,shape(target['geometry'])),g])));target['source_object_ids'].append(pid)
 else:objects[cid]=dict(id=cid,name=T['objects'][cid]['name'],K=sorted({program_canon[x] for x in p['K']}),O=sorted({program_canon[x] for x in p['O']}),U=sorted({review_canon[x] for x in p['U']}),hexes=p['hexes'],precision=p['precision'],geometry_source=p.get('source'),geometry=mapping(transform(to_ll,g)),source_object_ids=[pid])
for p in L['places']:
 pid=canonical(p['id'])
 if pid not in objects:objects[pid]=dict(id=pid,name=p['name'],K=None,O=None,U=None,hexes=p['hexes'],precision=p['precision'],geometry_source=p['geometry_source'],geometry=p['geometry'])
print('OBJECT REGISTRY',len(objects),flush=True)
# Questions supply a place-aware, respondent-paired denominator. An unlisted place is not an explicit denial.
Q={q['id']:q for q in L['survey_questions']};current={r['actor'] for r in Q['sample_groups']['records'] if r['group']=='Нынешние'};practice_q=['frequent_places','known_places','leisure_places'];recommend_q=['first_visit','repeat_visit'];use=defaultdict(set);recs=defaultdict(set);mentioned=defaultdict(set);answered=defaultdict(set);raw_by_actor={}
for q in L['survey_questions']:
 for r in q['records']:
  if r['actor']not in current:continue
  if r['answered'] and r['applicable']:answered[r['actor']].add(q['id'])
  raw_by_actor[(r['actor'],q['id'])]=r
  for pl in r['places']:
   pid=canonical(pl['id'])
   if pid not in objects:continue
   mentioned[pid].add(r['actor'])
   if q['id']in practice_q:use[pid].add(r['actor'])
   if q['id']in recommend_q:recs[pid].add(r['actor'])
paired={a for a in current if any(q in answered[a] for q in practice_q) and all(q in answered[a] for q in recommend_q)}
ev_by=defaultdict(list)
for e in L['evidence']:
 if e['source']=='map' or e.get('provisional') or e.get('contextual') or e.get('zoning_exclusion') or e.get('past'):continue
 if e['group']!='Нынешние':continue
 pid=canonical(e['place'])
 if pid in objects:ev_by[pid].append(e)
neg_by=defaultdict(list)
for e in E['evidence']:
 if e['polarity']=='negative' and (e['aspect']=='queue' or e['aspect']=='access' and any(x in e['quote'].lower() for x in ['разойтись','навстречу'])):neg_by[canonical(e['place_id'])].append(e)
for pid,p in objects.items():
 es=ev_by[pid];valued={e['actor'] for e in es if e['source']=='survey' and ('protect'in e['themes'] or any(x in e['quote'].lower() for x in ['любим','родн','значим','сохран']))};crowd={e['actor'] for e in es if e['source']=='survey' and 'crowding'in e['themes']};den=mentioned[pid]&paired;num=recs[pid]&den;neg=neg_by[pid]
 p.update(use_n=len(use[pid]),use_actors=sorted(use[pid]),recommend_n=len(recs[pid]),recommend_actors=sorted(recs[pid]),value_n=len(valued),value_actors=sorted(valued),recommend_num=len(num),recommend_den=len(den),recommend_share=len(num)/len(den) if den else None,perception_num=None,perception_den=None,perception_share=None,resident_conflict_num=len(crowd),resident_conflict_den=None,resident_conflict_share=None,review_conflict_num=len({review_canon[e['review_id']] for e in neg}),review_conflict_den=None,review_conflict_share=None,value_observed_n=len(valued),value_coding_complete=False,local_value_signal=bool(valued),resident_evidence=es,review_conflict_evidence=neg,missing=['Нет вопроса о туристской специализации конкретного места','Нет пригодного знаменателя локальных помех','Оценочная кодировка отзывов неполная; доля негатива неизвестна'])
review_pop=[p for p in objects.values() if p['U']is not None and len(p['U'])>0];use_pop=[p for p in objects.values() if p['use_n']>0]
percentiles={str(q):dict(reviews=float(np.percentile([len(p['U']) for p in review_pop],q,method='linear')),use=float(np.percentile([p['use_n'] for p in use_pop],q,method='linear'))) for q in [65,75,85]}
for q,v in percentiles.items():v.update(review_population=len(review_pop),use_population=len(use_pop),review_at_or_above=sum(len(p['U'])>=v['reviews'] for p in review_pop),use_at_or_above=sum(p['use_n']>=v['use'] for p in use_pop),review_ties=sum(len(p['U'])==v['reviews'] for p in review_pop),use_ties=sum(p['use_n']==v['use'] for p in use_pop))
print('PERCENTILES',percentiles,flush=True)
# Spatial metrics retain measured zeros. Unknowns stay null.
def gpkggeom(blob):
 env=(blob[3]>>1)&7;return shapely.from_wkb(blob[8+{0:0,1:32,2:48,3:48,4:64}[env]:])
grid={};gridpolys={}
for pattern,table in [('*heritage*.gpkg','heritage_hex_250'),('*service*.gpkg','service_hex_250'),('*transport*.gpkg','transport_hex_250'),('*barriers*.gpkg','barrier_hex_250'),('*walk*.gpkg','walk_hex_250')]:
 c=sqlite3.connect(next((B/'2026-12-08/ner-3/work').glob(pattern)));c.row_factory=sqlite3.Row
 for r in c.execute('select * from '+table):
  hid=r['hex_id'];grid.setdefault(hid,{}).update({k:r[k] for k in r.keys() if k not in ['fid','geom','hex_id']})
  if hid not in gridpolys:gridpolys[hid]=gpkggeom(r['geom'])
 c.close()
for f in existing:gridpolys[f['properties']['hex_id']]=transform(to_m,shape(f['geometry']))
gids=list(gridpolys);gtree=shapely.STRtree([gridpolys[h] for h in gids]);existingtree=shapely.STRtree([gridpolys[h] for h in sorted(existing_ids)]);sortedexisting=sorted(existing_ids)
# Exact source network. No new geometric intersections are introduced.
src=(R/'work/connectivity.py').read_text(encoding='utf-8');exec(src[src.index('def gpkg_geom('):src.index('nodes_by_comp=')]);rev=G.reverse(copy=False);node_ids=list(G);points=[Point(xy[n]) for n in node_ids];ntree=shapely.STRtree(points)
def dijk(initial,reverse=False):
 graph=rev if reverse else G;dist={n:v[0] for n,v in initial.items()};owner={n:v[1] for n,v in initial.items()};heap=[(v[0],n) for n,v in initial.items()];heapq.heapify(heap)
 while heap:
  cost,u=heapq.heappop(heap)
  if cost!=dist[u]:continue
  for v,e in graph[u].items():
   trial=cost+e['weight']
   if trial<dist.get(v,float('inf')):dist[v]=trial;owner[v]=owner[u];heapq.heappush(heap,(trial,v))
 return dist,owner
anchors={}
def anchor(h):
 if h in anchors:return anchors[h]
 g=gridpolys[h];ins=[int(i) for i in ntree.query(g) if g.covers(points[int(i)])];idx=min(ins,key=lambda i:points[i].distance(g.centroid)) if ins else None;anchors[h]=node_ids[idx] if idx is not None else None;return anchors[h]
frame_nodes={node_ids[int(i)]:(0.,'frame') for i in ntree.query(frame) if frame.covers(points[int(i)])};frame_dist,_=dijk(frame_nodes,True)
service_db=sqlite3.connect(next((B/'2026-12-08/ner-3/work').glob('*service*.gpkg')));service_db.row_factory=sqlite3.Row;sources={k:{} for k in ['food','wc','rest','wc_unknown']};services={}
for row in service_db.execute("select * from service_points where category in ('food','rest') or (category='wc' and access_group in ('open','unknown'))"):
 row=dict(row);row['category']='wc_unknown' if row['category']=='wc' and row['access_group']=='unknown' else row['category'];pt=gpkggeom(row.pop('geom'));idx=int(ntree.nearest(pt));gap=pt.distance(points[idx]);sid=row['category']+':'+row['osm_id'];row.update(snap_m=round(gap,1));services[sid]=row
 if gap>100:continue
 n=node_ids[idx];old=sources[row['category']].get(n)
 if old is None or gap<old[0]:sources[row['category']][n]=(gap,sid)
service_dist={k:dijk(v,True) for k,v in sources.items()}
# All documented resource locations in the fixed city, no new buffer added to the framework.
resources={};resources_by_hex=defaultdict(list)
for kind in ['okn','forming','culture']:
 for f in S['layers'][kind]['features']:
  g=transform(to_m,shape(f['geometry']));rp=f['properties']
  if g.intersects(frame) or not g.intersects(city):continue
  rid=kind+':'+str(rp['source_fid']);pt=g.representative_point();idx=int(ntree.nearest(pt));gap=pt.distance(points[idx]);n=node_ids[idx];minutes=frame_dist.get(n)/75+gap/75 if gap<=100 and n in frame_dist else None
  res=dict(id=rid,type=kind,name=rp.get('name') or 'Объект реестра',source=rp.get('source'),record=rp.get('record'),address=rp.get('address'),frame_min=minutes,source_layer=rp['source_layer'],source_fid=rp['source_fid'],content='Осмотр документированного объекта наследия' if kind=='okn' else 'Изучение градоформирующей среды; содержание посещения требует обоснования' if kind=='forming' else 'Культурное посещение; вход и программа требуют проверки')
  resources[rid]=res
  for i in gtree.query(g):
   h=gids[int(i)]
   if h not in existing_ids and gridpolys[h].intersects(g):resources_by_hex[h].append(rid)
for pid,p in objects.items():
 if p['recommend_n']<3:continue
 g=transform(to_m,shape(p['geometry']))
 if g.intersects(frame):continue
 rid='resident:'+pid;pt=g.representative_point();idx=int(ntree.nearest(pt));gap=pt.distance(points[idx]);n=node_ids[idx];resources[rid]=dict(id=rid,type='resident',name=p['name'],recommend_n=p['recommend_n'],frame_min=frame_dist.get(n)/75+gap/75 if gap<=100 and n in frame_dist else None,content='Место рекомендовано гостям жителями; конкретное содержание посещения требует уточнения',source='Опрос нынешних жителей')
 for h in p['hexes']:
  if h in gridpolys and h not in existing_ids:resources_by_hex[h].append(rid)
# Side-neighbour candidates and actual paths through their representative node.
neighbours=defaultdict(set)
for eid in existing_ids:
 g=gridpolys[eid]
 for j in gtree.query(g.buffer(.3)):
  h=gids[int(j)]
  if h not in existing_ids and g.boundary.intersection(gridpolys[h].buffer(.3)).length>20:neighbours[h].add(eid)
bridge={};bridge_paths=[];cache={};component={f['properties']['hex_id']:f['properties']['component_id'] for f in existing}
for h,ns in neighbours.items():
 if len(ns)<2:continue
 node=anchor(h);best=None
 if node is not None:
  for a,b in itertools.combinations(sorted(ns),2):
   aa,bb=anchor(a),anchor(b)
   if aa is None or bb is None:continue
   for n,reverse in [(aa,False),(bb,True)]:
    key=(n,reverse)
    if key not in cache:cache[key]=nx.single_source_dijkstra(G.reverse(copy=False) if reverse else G,n,cutoff=750,weight='weight')
   da,pa=cache[(aa,False)];db,pb=cache[(bb,True)]
   if node in da and node in db:
    length=da[node]+db[node]
    chain=pa[node]+list(reversed(pb[node]))[1:]
    if length<=750 and len(chain)==len(set(chain)) and LineString([xy[n] for n in chain]).intersection(gridpolys[h]).length>10 and (best is None or length<best[0]):best=(length,a,b,chain)
 bridge[h]=dict(neighbours=sorted(ns),neighbour_n=len(ns),path_min=best[0]/75 if best else None,valid=best is not None,role='different_components' if best and component[best[1]]!=component[best[2]] else 'same_component_passage' if best else None)
 if best:
  geom=LineString([xy[n] for n in best[3]]);bridge_paths.append(dict(type='Feature',geometry=mapping(transform(to_ll,geom.simplify(1))),properties=dict(id='BRIDGE_'+h,hex_id=h,walk_min=round(best[0]/75,2),role=bridge[h]['role'],neighbours=[best[1],best[2]])))
print('RESOURCE CELLS',len(resources_by_hex),'BRIDGE CANDIDATES',len(bridge),'VALID',len(bridge_paths),flush=True)
chain_by=defaultdict(list)
for route in D['development']['routes']['features']:
 g=transform(to_m,shape(route['geometry']));rp=route['properties']
 for j in gtree.query(g):
  h=gids[int(j)]
  if h not in existing_ids and gridpolys[h].intersection(g).length>10:chain_by[h].append(dict(id=rp['id'],walk_min=rp['walk_min'],length_m=rp['length_m']))
target_ids=sorted(existing_ids|set(resources_by_hex)|set(bridge)|set(chain_by)|set(oldby))
basefeatures={f['properties']['hex_id']:f for f in existing}
for h in target_ids:
 if h not in basefeatures:basefeatures[h]=dict(type='Feature',geometry=mapping(transform(to_ll,gridpolys[h])),properties=dict(hex_id=h,status='candidate_outside',in_framework=False))
 for k,v in grid[h].items():basefeatures[h]['properties'][k]=v
 for stale in ['zone_parts','zone_types','zone_signals','primary_zone']:basefeatures[h]['properties'].pop(stale,None)
 node=anchor(h);p=basefeatures[h]['properties'];p['in_framework']=h in existing_ids;p['object_ids']=[pid for pid,o in objects.items() if h in o['hexes']];p['resource_ids']=resources_by_hex.get(h,[]);p['bridge']=bridge.get(h);p['chains']=chain_by.get(h,[]);p['service_catchment']={}
 for kind,(dist,owner) in service_dist.items():
  val=None
  if node is not None and node in dist:
   sid=owner[node];ser=services[sid];val=dict(walk_min=dist[node]/75,available=dist[node]<=750,name=ser['name']or ser['kind'],url=ser['osm_url'],service_id=sid,snap_m=ser['snap_m'])
  p['service_catchment'][kind]=val
 stop=p.get('walk_stop_min');p['service_availability']={k:p['service_catchment'][k]['available'] if p['service_catchment'][k] else None for k in ['food','wc','rest']};p['service_availability']['stop']=0<=stop<=10 if isinstance(stop,(float,int)) and stop>=0 else None;p['frame_min']=frame_dist[node]/75 if node is not None and node in frame_dist else None;p['approach_difficulty']=None if node is None else bool((p.get('steps_m')or 0)>0 or ((p.get('major_m')or 0)>0 and (p.get('cross_n')or 0)==0));p['readiness']='кандидат с дефицитами' if any(v is False for v in p['service_availability'].values()) else 'недостаточно данных' if any(v is None for v in p['service_availability'].values()) else 'доступный кандидат';p['wc_access_unknown_nearby']=bool(p['service_catchment'].get('wc_unknown') and p['service_catchment']['wc_unknown']['available']);p['service_availability']['wc']=True if p['service_availability']['wc']is True else None if p['wc_access_unknown_nearby'] else p['service_availability']['wc'];p['network_readiness']=p['readiness'];p['readiness']='кандидат с дефицитами' if any(v is False for v in p['service_availability'].values()) else 'недостаточно данных';p['entry_confirmed']=None;p['opening_hours_confirmed']=None;p['local_compatibility']=None;p['missing_data']=['Нет оценки туристской специализации конкретного места жителями','Нет знаменателя конфликтных наблюдений по месту','Неполная оценочная кодировка отзывов','Нет полной кодировки прямой локальной ценности','Вход и режим посещения не проверены','Вместимость и совместимость с местными практиками не проверены'];p['network_break']=None if node is None else node not in frame_dist;p['component_separation']=component[h]!=1 if h in component else None;p['data_scope']='Территориальный контекст объекта; не независимые наблюдения в каждой ячейке'
def classify_obj(p,q=75,perception=.5,recommend=.2,min_review=5,min_rec_den=5,min_perception=5):
 t=percentiles[str(q)];A=(len(p['O'])>=1 or len(p['K'])>=2) if p['K']is not None else None;Bv=(len(p['U'])>=max(5,t['reviews'])) if p['U']is not None else None;C=None
 Bv=(len(p['U'])>=max(min_review,t['reviews'])) if p['U']is not None else None
 influence='preliminary' if A is True and Bv is True else 'none'
 local_frequency=p['use_n']>=max(3,t['use']);local_value=p['value_n']>=2;local_recommend=p['recommend_share']<=recommend if p['recommend_den']>=min_rec_den else None
 local='confirmed' if local_frequency and local_value and local_recommend is True else 'preliminary' if local_frequency and local_value and local_recommend is None else 'none'
 n=max(p['resident_conflict_num'],p['review_conflict_num']);conflict='repeated_signal' if n>=3 else 'check_signal' if n else 'none'
 return dict(influence=influence,local=local,conflict=conflict,A=A,B=Bv,C=C,local_frequency=local_frequency,local_value=local_value,local_recommend=local_recommend)
for p in objects.values():p['classification']=classify_obj(p)
def classify_hex(f,q=75,perception=.5,conflict_share=.2,recommend=.2,access=15,min_rec_den=5,min_conflict_den=10,min_perception=5,min_negative=2,min_review=5):
 p=f['properties'];obs=[classify_obj(objects[pid],q,perception,recommend,min_review=min_review,min_rec_den=min_rec_den,min_perception=min_perception) for pid in p['object_ids']];result={k:'none' for k in ['influence','potential','local','conflict','restriction']}
 for k in ['influence','local']:
  if any(o[k]=='confirmed' for o in obs):result[k]='confirmed'
  elif any(o[k]=='preliminary' for o in obs):result[k]='preliminary'
 if any(o['conflict']=='repeated_signal' for o in obs):result['conflict']='repeated_signal'
 elif any(o['conflict']=='check_signal' for o in obs):result['conflict']='check_signal'
 resource_pass=any((resources[rid]['frame_min']is not None and resources[rid]['frame_min']<=access) or (p['service_availability']['stop']is True and (p.get('routes_10_n')or 0)>0) for rid in p['resource_ids']);bridge_pass=bool(p['bridge']and p['bridge']['valid']);reserve=bool(p['resource_ids']);chain=bool(p['chains'])
 if resource_pass or bridge_pass:result['potential']='confirmed'
 elif chain:result['potential']='preliminary_chain'
 elif reserve:result['potential']='reserve'
 if (p.get('zones_pct')or 0)>0 or (p.get('territories_pct')or 0)>0 or (p.get('water_pct')or 0)>=50 or (p.get('rail_m')or 0)>0:result['restriction']='confirmed'
 return result
features=[basefeatures[h] for h in target_ids]
for f in features:
 p=f['properties'];p['zone_status']=classify_hex(f);p['zone_types']=[k for k,v in p['zone_status'].items() if v in ['confirmed','preliminary','repeated_signal','preliminary_chain']];p['confirmed_types']=[k for k,v in p['zone_status'].items() if v=='confirmed'];p['preliminary_types']=[k for k,v in p['zone_status'].items() if v in ['preliminary','repeated_signal','preliminary_chain']];p['signal_types']=[k for k,v in p['zone_status'].items() if v in ['reserve','check_signal']];p['thresholds']=dict(percentile=75,review_cut=max(5,percentiles['75']['reviews']),use_cut=max(3,percentiles['75']['use']),perception_min_den=5,perception_share=.5,local_value_min=2,recommend_max=.2,recommend_min_den=5,conflict_min_den=10,conflict_min_num=2,conflict_share=.2,resource_access_min=15,bridge_access_min=10)
 print('',end='')
print('BASE COUNTS',{k:dict(Counter(f['properties']['zone_status'][k] for f in features)) for k in ['influence','potential','local','conflict','restriction']},flush=True)
# Equal-area sectors, with a second layout for confirmed-only display.
def sectors(f,types):
 if not types:return []
 g=transform(to_m,shape(f['geometry']));x,y=g.centroid.x,g.centroid.y
 def wedge(a,b):
  if b-a>359.999999:return g
  steps=max(1,math.ceil((b-a)/5));angles=[a+(b-a)*i/steps for i in range(steps+1)];return g.intersection(Polygon([(x,y)]+[(x+1000*math.cos(math.radians(t)),y+1000*math.sin(math.radians(t))) for t in angles]+[(x,y)]))
 cuts=[0.]
 for n in range(1,len(types)):
  low,high=cuts[-1],360.
  for _ in range(30):
   mid=(low+high)/2
   if wedge(0,mid).area<g.area*n/len(types):low=mid
   else:high=mid
  cuts.append((low+high)/2)
 cuts.append(360.);parts=[]
 for i,k in enumerate(types):
  gg=wedge(cuts[i],cuts[i+1]);xx,yy=to_ll(gg.centroid.x,gg.centroid.y);parts.append(dict(zone=k,geometry=mapping(transform(to_ll,gg)),center=[yy,xx],area_pct=gg.area/g.area*100))
 return parts
for f in features:
 p=f['properties'];p['zone_parts']=sectors(f,p['zone_types']);p['confirmed_parts']=sectors(f,p['confirmed_types'])
# One-factor sensitivity plus coordinated soft/strict settings. Unknown percentages remain unknown under every threshold.
base={h:basefeatures[h]['properties']['zone_types'] for h in target_ids};sens=[]
cases=[('Основной',{})]
for field,vals in [('q',[65,75,85]),('perception',[.4,.5,.6]),('conflict_share',[.1,.2,.3]),('recommend',[.1,.2,.3]),('access',[10,15,20]),('min_rec_den',[3,5,10]),('min_conflict_den',[5,10,15]),('min_perception',[3,5,10]),('min_negative',[1,2,3]),('min_review',[3,5,10])]:
 for val in vals:cases.append((field+'='+str(val),{field:val}))
cases += [('Мягкий',{ 'q':65,'perception':.4,'conflict_share':.1,'recommend':.3,'access':20}),('Строгий',{'q':85,'perception':.6,'conflict_share':.3,'recommend':.1,'access':10})]
for name,opts in cases:
 statuses={h:classify_hex(basefeatures[h],**opts) for h in target_ids};members={h:[k for k,v in s.items() if v in ['confirmed','preliminary','repeated_signal','preliminary_chain']] for h,s in statuses.items()}
 for kind in ['influence','potential','local','conflict','restriction']:
  base_set={h for h in target_ids if kind in base[h]};new_set={h for h in target_ids if kind in members[h]};sens.append(dict(case=name,type=kind,confirmed=sum(s[kind]=='confirmed' for s in statuses.values()),preliminary=sum(s[kind]in ['preliminary','repeated_signal','preliminary_chain'] for s in statuses.values()),retained=len(base_set&new_set),gained=len(new_set-base_set),lost=len(base_set-new_set),changed=len(base_set^new_set),unchanged=len(target_ids)-len(base_set^new_set),changed_ids=sorted(base_set^new_set),settings=opts,note='Порог доли не применим: знаменатель неизвестен' if any(k in opts for k in ['perception','conflict_share','min_conflict_den','min_perception','min_negative']) else ''))
stats=[];findings=[]
metrics=['food','wc','rest','stop','approach','network_break','component_separation','restriction']
for kind in ['influence','potential','local','conflict','restriction']:
 for level in ['confirmed','mapped']:
  selected={f['properties']['hex_id'] for f in features if f['properties']['zone_status'][kind]=='confirmed' or level=='mapped' and f['properties']['zone_status'][kind]in ['preliminary','repeated_signal','preliminary_chain']};others={h for h in target_ids if h not in selected and basefeatures[h]['properties']['zone_types']}
  for metric in metrics:
   def val(h):
    p=basefeatures[h]['properties'];return p['service_availability'][metric] if metric in ['food','wc','rest','stop'] else p['approach_difficulty'] if metric=='approach' else p['network_break'] if metric=='network_break' else p['component_separation'] if metric=='component_separation' else p['zone_status']['restriction']=='confirmed'
   known=[h for h in selected if val(h)is not None];n=sum(val(h)is True for h in known);N=len(known);missing=len(selected)-N;ok=[h for h in others if val(h)is not None];othern=sum(val(h)is True for h in ok);otherN=len(ok);pct=n/N if N else None;opct=othern/otherN if otherN else None;context_objects={pid for h in selected for pid in basefeatures[h]['properties']['object_ids']};unique={pid for pid in context_objects if (kind in ['influence','local','conflict'] and objects[pid]['classification'].get(kind) in ['confirmed','preliminary','repeated_signal'])};resource_n=len({rid for h in selected for rid in basefeatures[h]['properties']['resource_ids']});definition=metric=='restriction'and kind=='restriction' or metric=='stop'and kind=='potential'
   row=dict(type=kind,level=level,metric=metric,n=n,N=N,M=missing,total=len(selected),share=pct,other_n=othern,other_N=otherN,other_M=len(others)-otherN,other_share=opct,difference_pp=(pct-opct)*100 if pct is not None and opct is not None else None,unique_objects=len(unique) if kind in ['influence','local','conflict'] else None,context_objects=len(context_objects),unique_resources=resource_n,definition_component=definition,coverage='Реестровая сетевая проверка; фактическое наличие вне реестра неизвестно');stats.append(row)
   if level=='mapped' and metric in ['food','wc','rest'] and N>=10:
    deficit=N-n
    if deficit>=3:
     specificity='Частота сопоставима с остальными ячейками' if abs((row['difference_pp']or 0))<10 else 'Отличие от остальных показано в процентных пунктах; причинность не установлена'
     findings.append(dict(type=kind,metric=metric,need_n=deficit,N=N,M=missing,need_share=deficit/N,other_need_share=1-opct if opct is not None else None,difference_pp=-(row['difference_pp']or 0),unique_objects=len(unique) if kind in ['influence','local','conflict'] else None,context_objects=len(context_objects),statement=f'В {deficit} из {N} ячеек типа не найден сервис в пределах 10 минут по используемой сети; ещё для {missing} ячеек расчёт неизвестен.',specificity=specificity,recommendation={'food':'Проверить фактическое питание и часы работы; обеспечить остановки у существующих сервисных узлов при подтверждённой потребности','wc':'Проверить фактический доступ к туалетам; согласовать публичный доступ к существующим объектам либо предусмотреть сервисные узлы','rest':'Проверить места отдыха; при подтверждении дефицита предусмотреть остановки и места для сидения'}[metric],conditions='Учесть режим территории, местные практики и фактическую проходимость; отсутствие записи не доказывает физического отсутствия сервиса'))
audit=dict(unique_reviews=len(set(review_canon.values())),review_registry_rows=len(T['reviews']),unique_commercial=len({program_canon[k] for k,v in T['programs'].items() if v['source']=='K'}),unique_official=len({program_canon[k] for k,v in T['programs'].items() if v['source']=='O'}),survey_respondents=len({r['actor'] for r in Q['sample_groups']['records']}),current_residents=len(current),paired_respondents=len(paired),interview_cases=L['totals']['interview'],independence_of_interviews_unknown=True,review_coding_units=len(E['evidence']),coded_unique_reviews=len({e['review_id'] for e in E['evidence']}),review_full_coding=False,perception_question_available=False,conflict_resident_denominator_available=False,source_missingness_not_zero=True,object_registry_count=len(objects),source_service_points=dict(service_db.execute('select category,count(*) from service_points group by category').fetchall()),toilet_access_groups=dict(service_db.execute("select access_group,count(*) from service_points where category='wc' group by access_group").fetchall()),review_percentile_population=[p['id'] for p in review_pop],use_percentile_population=[p['id'] for p in use_pop],percentile_method='NumPy percentile(method=linear), Hyndman-Fan type 7; ≥ cut, ties retained',territory='Документированные объекты в границе Казани исходного слоя; текущая граница каркаса не является границей популяции перцентилей',paired_rule='Нынешние жители; ответ хотя бы на один вопрос frequent_places/known_places/leisure_places и на оба first_visit/repeat_visit. Знаменатель объекта — упомянувшие его в любом пригодном вопросе среди этой группы. Отсутствие названия в открытом списке не является прямым отрицанием рекомендации.',strong_value_rule='Прямые survey-высказывания с protect либо буквальной формулировкой любим/родн/значим/сохран; общие качества списка и спокойствие сами по себе не засчитываются. Консервативная кодировка требует авторской проверки.',program_dedup='Уникальный источник и нормализованный URL; различия содержания программ требуют авторской проверки',object_merges=object_merges,duplicate_names_for_review=duplicate_names_for_review,object_join_aliases=aliases,unmapped_place_records=L['totals']['place_records']-len(L['places']),research_settings=True)
questionrows=[dict(id=q['id'],title=q['title'],use='Повседневное использование' if q['id']in practice_q else 'Рекомендации гостям' if q['id']in recommend_q else 'Локализация сигнала перегруженности, без знаменателя по месту' if q['id']=='tourism_locations' else 'Гипотетические общегородские помехи, не отрицательные ответы по каждому месту' if q['id']=='tourism_effects' else 'Дополнительный контекст') for q in Q.values()]
summary={kind:dict(Counter(f['properties']['zone_status'][kind] for f in features)) for kind in ['influence','potential','local','conflict','restriction']}
comparison=[dict(hex_id=h,in_framework=h in existing_ids,old_types=oldby.get(h,{}).get('properties',{}).get('zone_types',[]),new_types=base[h],confirmed=basefeatures[h]['properties']['confirmed_types'],preliminary=basefeatures[h]['properties']['preliminary_types'],gained=sorted(set(base[h])-set(oldby.get(h,{}).get('properties',{}).get('zone_types',[]))),lost=sorted(set(oldby.get(h,{}).get('properties',{}).get('zone_types',[]))-set(base[h]))) for h in target_ids]
V5=dict(meta=dict(date='10.12.2026',source_date='08.12.2026',network_date='03.11.2026',existing_cells=352,total_cells=len(features),labels=dict(influence='Выраженное туристское влияние',potential='Потенциал',local='Локальная ценность',conflict='Конфликты / напряжения',restriction='Ограничения'),statuses=dict(confirmed='Подтверждённый тип по заданным условиям',preliminary='Предварительно: туристская специализация / локальная ценность',repeated_signal='Повторяющийся сигнал, доля неизвестна',preliminary_chain='Цепочка связи: предварительный подтип',reserve='Ресурсный резерв с неподтверждённой доступностью',check_signal='Один-два сигнала для проверки',none='Тип не назначен')),hexes=dict(type='FeatureCollection',features=features),objects=objects,resources=resources,boundary=D['development']['boundary'],chains=D['development']['routes'],bridge_paths=dict(type='FeatureCollection',features=bridge_paths),water=D['water'],percentiles=percentiles,audit=audit,questions=questionrows,summary=summary,sensitivity=sens,statistics=stats,findings=findings,comparison=comparison)
(OUT/'data.js').write_text('window.RECLASS_DATA='+json.dumps(V5,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8');(OUT/'Расчёты.json').write_text(json.dumps({k:v for k,v in V5.items() if k not in ['water','hexes','objects']},ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'Объектные_показатели.json').write_text(json.dumps(objects,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'Все_гексагоны.geojson').write_text(json.dumps(V5['hexes'],ensure_ascii=False),encoding='utf-8');(OUT/'Граница_туристского_каркаса.geojson').write_text(json.dumps(V5['boundary'],ensure_ascii=False),encoding='utf-8')
def writecsv(name,rows,keys=None):
 if not rows:return
 keys=keys or list(rows[0]);
 with (OUT/name).open('w',encoding='utf-8-sig',newline='') as stream:
  w=csv.DictWriter(stream,fieldnames=keys,delimiter=';',extrasaction='ignore');w.writeheader()
  for r in rows:w.writerow({k:json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(dict,list)) else r.get(k) for k in keys})
writecsv('Сопоставление_дубликатов_объектов.csv',object_merges);writecsv('Вся_исходная_сетка_11572.csv',[dict(hex_id=h,**grid[h],zone_types=base.get(h,[]),in_framework=h in existing_ids,analysis_subset=h in base) for h in gids],['hex_id','in_framework','analysis_subset','zone_types','n_okn','n_forming','n_culture','n_food','n_wc_open','n_rest_pts','walk_stop_min','zones_pct','territories_pct','water_pct','rail_m']);writecsv('Сравнение_старой_и_новой_принадлежности.csv',comparison);writecsv('Чувствительность.csv',sens);writecsv('Количественные_особенности.csv',stats);writecsv('Потребности_ремоделирования.csv',findings);writecsv('Вопросы_и_пригодность.csv',questionrows);writecsv('Показатели_объектов.csv',list(objects.values()),['id','name','K','O','U','use_n','value_n','recommend_n','recommend_num','recommend_den','recommend_share','perception_num','perception_den','resident_conflict_num','resident_conflict_den','review_conflict_num','review_conflict_den','classification','precision','geometry_source']);writecsv('Показатели_всех_гексагонов.csv',[f['properties'] for f in features],['hex_id','in_framework','zone_types','confirmed_types','preliminary_types','signal_types','zone_status','object_ids','resource_ids','bridge','chains','service_availability','service_catchment','readiness','frame_min','zones_pct','territories_pct','water_pct','rail_m','cross_n','steps_m','major_m','approach_difficulty','thresholds','missing_data'])
checks=dict(old_source_unchanged=hashlib.sha256((OLD/'data.js').read_bytes()).digest()==hashlib.sha256(oldbytes).digest(),boundary_preserved=V5['boundary']==D['development']['boundary'],existing_id_set_preserved=existing_ids=={f['properties']['hex_id'] for f in features if f['properties']['in_framework']},no_confirmed_influence=summary['influence'].get('confirmed',0)==0,percentiles_unique_object_ids=len({p['id'] for p in review_pop})==len(review_pop),unknown_review_shares=all(p['review_conflict_share']is None for p in objects.values()),sectors_match_memberships=all(len(f['properties']['zone_parts'])==len(f['properties']['zone_types']) for f in features),sector_equal_area=all(all(abs(part['area_pct']-100/len(f['properties']['zone_parts']))<1e-5 for part in f['properties']['zone_parts']) for f in features));assert all(checks.values());(OUT/'Проверка.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(output=str(OUT),audit={k:v for k,v in audit.items() if not isinstance(v,(list,dict))},percentiles=percentiles,summary=summary,checks=checks),ensure_ascii=False,indent=2),flush=True)
