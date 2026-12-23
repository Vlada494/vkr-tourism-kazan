from pathlib import Path
import json,csv,math,shutil,hashlib,html,zipfile
from collections import defaultdict,Counter
from itertools import combinations
import networkx as nx
from shapely.geometry import shape,mapping,Point,LineString
from shapely.ops import transform,unary_union
from pyproj import Transformer

BASE=Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name=='code' else Path(__file__).resolve().parents[2]
OUT=BASE/'outputs/Кингисепп_проверка_методики_Казани_v7'
V3=BASE/'outputs/Кингисепп_туристские_данные_2026-12-10_v3'
V4=BASE/'outputs/Кингисепп_геопривязка_и_маршруты_2026-12-10_v4'
V5=BASE/'outputs/Кингисепп_три_карты_гексагоны_250м_v5'
KAZ=Path('C:/Users/Vlada/Documents/Codex/2026-12-05/new-chat-3/outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07')
KCODE=Path('C:/Users/Vlada/Documents/Codex/2026-12-05/new-chat-3/work')
for d in ['gis','tables','audit','code','reference']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def outcsv(name,rows,fields=None):
 with (OUT/'tables'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
def feat(g,**p):return dict(type='Feature',geometry=mapping(g),properties=p)
def gj(name,features):save(OUT/'gis'/name,dict(type='FeatureCollection',features=features))
refs=[KAZ/'00_ПРОЧИТАТЬ.txt',KAZ/'Параметры_цвета_и_охвата.json',KCODE/'qualified_real_paths.py',KCODE/'rebuild_qualified_base.py',KCODE/'build_transport.py',KCODE/'final_tourism_map.py']
sourcefiles=refs+[p for root in [V3,V4,V5] for p in root.rglob('*') if p.is_file()]
before={str(p):sha(p) for p in sourcefiles}
for f in refs:shutil.copy2(f,OUT/'reference'/f.name)
T=Transformer.from_crs(4326,32635,always_xy=True).transform
R=Transformer.from_crs(32635,4326,always_xy=True).transform
data=json.load(open(V5/'gis/01_Гексагоны_250м_показатели.geojson',encoding='utf8'))['features']
grid={f['properties']['hex_id']:transform(T,shape(f['geometry'])) for f in data}
geoms={f['properties']['place_id']:transform(T,shape(f['geometry'])) for f in json.load(open(V4/'gis/01_Геопривязанные_места.geojson',encoding='utf8'))['features']}
places={p['place_id']:p for p in read(V4/'tables/01_Места_геопривязка_v4.csv')}
programs=read(V3/'tables/01_Программы_и_территориальный_отбор.csv');positions=read(V4/'tables/03_Позиции_с_геометрией_v4.csv');pairs=read(V3/'tables/07_Пары_отзыв_место_основной_корпус.csv')
O=defaultdict(set);K=defaultdict(set);U=defaultdict(set)
for r in positions:
 if r['included_program']=='1' and r['role']=='основная позиция':(O if r['source']=='О' else K)[r['place_id']].add(r['program_id'])
for r in pairs:U[r['place_id']].add(r['review_id'])
den={'O':sum(p['source']=='О' and p['included']=='1' for p in programs),'K':sum(p['source']=='К' and p['included']=='1' for p in programs),'U':len({r['review_id'] for r in pairs})}
hits={};geo=[]
for pid,g in geoms.items():
 if not(O[pid] or K[pid] or U[pid]):continue
 hs=[]
 for h,z in grid.items():
  if not g.intersects(z):continue
  part=g.intersection(z)
  if (g.geom_type in ['Point','MultiPoint'] and not part.is_empty) or (g.geom_type in ['Polygon','MultiPolygon'] and part.area>.01) or (g.geom_type in ['LineString','MultiLineString'] and part.length>.01):hs.append(h)
 if g.geom_type=='Point' and len(hs)>1:hs=[min(hs,key=lambda h:g.distance(grid[h].centroid))]
 hits[pid]=hs
 geo.append(dict(place_id=pid,place=places[pid]['place'],cells=len(hs),hex_ids=';'.join(hs),basis='Именованный объект: точка/контур OSM; правила геометрического пересечения Казани 07.12',limitation='Общая точка городища/парка: точное положение внутри территории неизвестно; весь Летний сад не подставлялся' if pid=='P02' else 'Наличие именованного парка не доказывает посещения всех его частей' if pid=='P15' else places[pid]['note']))
sets={key:defaultdict(set) for key in ['O','K','U']};ledger=[]
for key,d in [('O',O),('K',K),('U',U)]:
 for pid,ids in d.items():
  for h in hits.get(pid,[]):
   sets[key][h].update(ids)
   for sid in sorted(ids):ledger.append(dict(hex_id=h,source=key,source_id=sid,place_id=pid))
seeds={h for h in grid if sets['K'][h] or sets['U'][h]}
# Reconstruct the Kazan network rule, using Kingisepp's independent OSM snapshot.
osm=json.load(open(V4/'sources/OSM_сеть_2026-12-10.json',encoding='utf8'))['elements'];nodes={e['id']:e for e in osm if e['type']=='node'}
xy={i:T(n['lon'],n['lat']) for i,n in nodes.items()};bad=set();no={'no','private','permit'};yes={'yes','designated','permissive'}
for i,n in nodes.items():
 t=n.get('tags',{});foot=t.get('foot');access=t.get('access')
 if foot in no or (access in no and foot not in yes) or (t.get('barrier') in {'wall','fence','hedge','retaining_wall'} and foot not in yes):bad.add(i)
walk={'footway','pedestrian','path','steps','living_street','residential','unclassified','service','track','tertiary','tertiary_link','corridor'}
segments=[];rejected=[]
for w in osm:
 if w['type']!='way':continue
 t=w.get('tags',{});high=t.get('highway');explicit=t.get('foot') in {'yes','designated','permissive','official'}
 if not high:continue
 admitted=t.get('foot',t.get('access','yes')) not in (no|{'military'}) and t.get('motorroad')!='yes' and (explicit or high in walk or (high in {'primary','secondary','trunk','primary_link','secondary_link','trunk_link'} and t.get('sidewalk') in {'yes','both','left','right'}))
 if 'недостроен' in t.get('description','').lower() or 'заброшен' in t.get('description','').lower():
  admitted=False;rejected.append(dict(osm_way=w['id'],reason=t['description']))
 if not admitted:continue
 one=t.get('oneway:foot','no');direction=-1 if one in {'-1','reverse'} else 1 if one in {'yes','1','true'} else 0
 if t.get('conveying') in {'forward','backward'}:direction=1 if t['conveying']=='forward' else -1
 for u,v in zip(w['nodes'],w['nodes'][1:]):
  if u==v or u in bad or v in bad:continue
  g=LineString([xy[u],xy[v]])
  if g.length>.001:segments.append((u,v,g,direction,w['id']))
# Nearest point on a segment INSIDE each seed cell, with graph splitting at anchors.
splits=defaultdict(list);anchors={};anchorrows=[];failed=[]
for i,h in enumerate(sorted(seeds)):
 z=grid[h];center=z.centroid;best=None
 for sid,(u,v,g,d,w) in enumerate(segments):
  if not g.intersects(z):continue
  part=g.intersection(z)
  if part.length<=.01:continue
  from shapely.ops import nearest_points
  q=nearest_points(part,center)[0];gap=q.distance(center)
  if best is None or (gap,sid)<best[:2]:best=(gap,sid,q)
 if best is None:failed.append(h);continue
 gap,sid,q=best;u,v,g,d,w=segments[sid];pos=g.project(q)
 if pos<.001:n=u
 elif g.length-pos<.001:n=v
 else:n=-(i+1);xy[n]=(q.x,q.y);splits[sid].append((pos,n))
 anchors[h]=n;anchorrows.append(dict(hex_id=h,osm_way=w,node_id=n,center_offset_m=round(gap,2),basis='Ближайшая к центру позиция сети внутри ячейки; не фактический вход'))
G=nx.DiGraph()
for sid,(u,v,g,d,w) in enumerate(segments):
 points=[(0,u),*sorted(splits[sid]),(g.length,v)]
 for (p1,a),(p2,b) in zip(points,points[1:]):
  if a==b:continue
  length=max(p2-p1,.0001)
  for x,y in ([(a,b),(b,a)] if d==0 else [(a,b)] if d==1 else [(b,a)]):
   if not G.has_edge(x,y) or length<G[x][y]['length']:G.add_edge(x,y,length=length,way=w)
short={h:nx.single_source_dijkstra(G,n,cutoff=1125.0001,weight='length') for h,n in anchors.items()}
H=nx.Graph();H.add_nodes_from(anchors)
pairrows=[]
for a,b in combinations(sorted(anchors),2):
 ab=short[a][0].get(anchors[b],math.inf);ba=short[b][0].get(anchors[a],math.inf);dist=min(ab,ba)
 pairrows.append(dict(from_hex=a,to_hex=b,distance_m=round(dist,3) if math.isfinite(dist) else '',within_1125=int(math.isfinite(dist))))
 if math.isfinite(dist):H.add_edge(a,b,weight=max(dist,.0001),start=a if ab<=ba else b,end=b if ab<=ba else a)
tree=nx.minimum_spanning_tree(H,weight='weight');routes=[];routeaudit=[];connector=set();usededges=set()
for idx,(a,b,d) in enumerate(tree.edges(data=True),1):
 start,end=d['start'],d['end'];ns=short[start][1][anchors[end]]
 if len(ns)<2:continue
 g=LineString([xy[n] for n in ns]);length=g.length
 assert length<=1125.001
 touched=[h for h,z in grid.items() if z.intersects(g) and z.intersection(g).length>.01]
 connector.update(set(touched)-seeds)
 r=dict(link_id=idx,from_hex=start,to_hex=end,distance_m=round(length,3),status='Расчётное пешеходное соединение; не наблюдаемый маршрут');routeaudit.append(r);routes.append(feat(transform(R,g),**r))
framework=seeds|connector;union=unary_union([grid[h] for h in framework]);components=list(union.geoms) if hasattr(union,'geoms') else [union]
rows=[];features=[]
for h,g in grid.items():
 c={k:len(sets[k][h]) for k in ['O','K','U']};pct={k:100*c[k]/den[k] for k in c};score=sum(pct.values())/3
 r=dict(hex_id=h,**c,pct_O=round(pct['O'],6),pct_K=round(pct['K'],6),pct_U=round(pct['U'],6),index_pct=round(score,6) if h in seeds else None,tourism=int(h in seeds),connector=int(h in connector),included=int(h in framework),official_only=int(c['O']>0 and not(c['K'] or c['U'])),O_ids=';'.join(sorted(sets['O'][h])),K_ids=';'.join(sorted(sets['K'][h])),U_ids=';'.join(sorted(sets['U'][h])))
 rows.append(r);features.append(feat(transform(R,g),**r))
outcsv('01_Частоты_доли_и_отбор_все_ячейки.csv',rows);outcsv('02_Связи_источник_место_ячейка.csv',ledger);outcsv('03_Геопривязка_по_правилам_версии_07_12.csv',geo)
outcsv('04_Якоря_внутри_ячеек.csv',anchorrows);outcsv('05_Расчётные_связи_1125м.csv',routeaudit,['link_id','from_hex','to_hex','distance_m','status']);outcsv('06_Попарная_достижимость.csv',pairrows);outcsv('07_Исключённые_непостроенные_пути.csv',rejected)
gj('01_Все_ячейки_доли_и_отбор.geojson',features);gj('02_Граница_по_казанскому_правилу.geojson',[feat(transform(R,union),rule='K>0 OR U>0 + network MST links <=1125m',cells=len(framework),area_ha=round(union.area/10000,3))]);gj('03_Расчётные_связи.geojson',routes)
# Compare percentage filtering only as a diagnostic, never silently make it a new rule.
thresholds=[]
for t in [0,1,5,10,20]:
 selected={r['hex_id'] for r in rows if r['tourism'] and r['index_pct']>t}
 thresholds.append(dict(test=f'I > {t}%',seed_cells=len(selected),is_kazan_membership_rule=0,coincides_with_baseline_seed_set=int(selected==seeds),note='Порог цвета, не основание отбрасывать ячейки' if t else 'У исходных К/У ячеек положительный индекс; нулевой отсев ничего не меняет'))
outcsv('08_Проверка_процентных_порогов.csv',thresholds)
# Leave one record out: evidence stability at the seed stage; do not pretend links were recalculated.
loo=[]
for source in ['U','K']:
 allids=sorted(set().union(*sets[source].values()))
 for sid in allids:
  remaining={h for h in grid if (sets['K'][h]-({sid} if source=='K' else set())) or (sets['U'][h]-({sid} if source=='U' else set()))}
  loo.append(dict(removed_source=source,removed_id=sid,seed_cells=len(remaining),lost_cells=len(seeds-remaining),lost_hexes=';'.join(sorted(seeds-remaining)),connectors_recalculated=0))
outcsv('09_Чувствительность_исключение_одной_записи.csv',loo)
summary=dict(reference_kazan=str(KAZ),denominators=den,seed_cells=len(seeds),connector_cells=len(connector),total_cells=len(framework),area_ha=round(union.area/10000,3),polygon_parts=len(components),official_only_cells=sum(r['official_only'] for r in rows),network_anchor_failures=failed,network_links=len(routes),network_threshold_m=1125,percentages_are_color_not_membership=True,minimum_percentage_for_membership=None,index_formula='(100*K/2+100*U/5+100*O/4)/3',geometry_rule_version='qualified Kazan 07.12, intersections of verified named places; no full river/street expansion',v6_is_same_method=False,unfinished_bridge_excluded=True)
save(OUT/'audit/Итоги.json',summary)
assert union.is_valid and before=={str(p):sha(p) for p in sourcefiles}
save(OUT/'audit/Источники_не_изменены.json',dict(checked=len(before),unchanged=True,sha256=before))
print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
