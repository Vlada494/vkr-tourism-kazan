from pathlib import Path
import json,csv,math,hashlib,shutil,itertools,heapq
from collections import defaultdict,Counter
import networkx as nx
from shapely.geometry import shape,mapping,Point,LineString
from shapely.ops import transform,unary_union
from shapely.strtree import STRtree
from pyproj import Transformer

B=Path(__file__).resolve().parents[2]
OUT=B/'outputs/Кингисепп_этапы_алгоритма_2026-12-11'
for n in ['tables','gis','audit','reference','code']:(OUT/n).mkdir(parents=True,exist_ok=True)
V3=B/'outputs/Кингисепп_туристские_данные_2026-12-10_v3'
V4=B/'outputs/Кингисепп_геопривязка_и_маршруты_2026-12-10_v4'
V7=B/'outputs/Кингисепп_проверка_методики_Казани_v7'
V8=B/'outputs/Кингисепп_карты_единый_стиль_v8'
V9=B/'outputs/Кингисепп_четыре_карты_картографическая_подложка_v9'
RES=B/'outputs/Кингисепп_ресурсный_потенциал_и_Романовка'
KAZ=Path(r'C:\Users\Vlada\AppData\Local\Temp')
SUP=Path(r'C:\Users\Vlada\Documents\Codex\2026-12-10\new-chat\outputs\Дополнение_анкета_и_пешеходная_сеть')
ALG=Path(r'C:\Users\Vlada\Desktop\вкр\Актуальные материалы ВКР — 02.12.2026\10_Материалы_из_чатов\Схема алгоритма__6af4dc0a\Вложения\03_Вставленный Markdown.md')
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def cs(p):return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(name,d):
 (OUT/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def wc(name,rs,fields=None):
 rs=list(rs)
 with (OUT/'tables'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields or list(rs[0]));w.writeheader();w.writerows(rs)
def ft(g,p):return dict(type='Feature',geometry=mapping(transform(LL,g)),properties=p)
def gj(name,fs):js('gis/'+name,dict(type='FeatureCollection',features=fs))
inputs=[ALG,KAZ/'Методика.html',KAZ/'Расчёт_и_публикация.py',SUP/'07_Параметры_пешеходного_расчёта.json',SUP/'code/reclassify_v5.py']
for r in [V3,V4,V7,RES]:inputs.extend(p for p in r.rglob('*') if p.is_file())
inputs.extend([V9/'gis/current_metrics.geojson',V9/'gis/current_boundary.geojson',V8/'gis/osm_water.geojson',V8/'gis/luga_background.geojson'])
before={str(p):sha(p) for p in inputs}
for p in inputs[:5]:shutil.copy2(p,OUT/'reference'/p.name)
TM=Transformer.from_crs(4326,32635,always_xy=True).transform
LL=Transformer.from_crs(32635,4326,always_xy=True).transform
hf=load(V9/'gis/current_metrics.geojson')['features']
grid={f['properties']['hex_id']:transform(TM,shape(f['geometry'])) for f in hf};hp={f['properties']['hex_id']:f['properties'] for f in hf}
frame=unary_union([grid[h] for h in grid if hp[h]['included']])
city_geom=unary_union(list(grid.values()))
gids=list(grid);gtree=STRtree([grid[h] for h in gids])
def hit(g):
 hs=[]
 for k in gtree.query(g,predicate='intersects'):
  h=gids[int(k)];part=grid[h].intersection(g)
  if ('Polygon' in g.geom_type and part.area>.01) or ('Line' in g.geom_type and part.length>.01) or ('Point' in g.geom_type and not part.is_empty):hs.append(h)
 if g.geom_type=='Point' and len(hs)>1:hs=[min(hs,key=lambda h:(g.distance(grid[h].centroid),h))]
 return sorted(hs)
placefs=load(V4/'gis/01_Геопривязанные_места.geojson')['features']
places={f['properties']['place_id']:f['properties'] for f in placefs}
pg={f['properties']['place_id']:transform(TM,shape(f['geometry'])) for f in placefs}
osm=load(V4/'sources/OSM_сеть_2026-12-10.json')['elements'];nodes={e['id']:e for e in osm if e['type']=='node'}
xy={i:TM(e['lon'],e['lat']) for i,e in nodes.items()}
def osmgeom(e):
 if e['type']=='node':return Point(xy[e['id']])
 if e['type']!='way' or not all(n in xy for n in e['nodes']):return None
 pts=[xy[n] for n in e['nodes']]
 return LineString(pts) if len(pts)>1 else None
no={'no','private','permit'};yes={'yes','designated','permissive'}
blocked={i for i,n in nodes.items() if n.get('tags',{}).get('foot') in no or (n.get('tags',{}).get('access') in no and n.get('tags',{}).get('foot') not in yes) or (n.get('tags',{}).get('barrier') in {'wall','fence','hedge','retaining_wall'} and n.get('tags',{}).get('foot') not in yes)}
walk={'footway','pedestrian','path','steps','living_street','residential','unclassified','service','track','tertiary','tertiary_link','corridor'}
G=nx.DiGraph();excluded=[];barriers=[];bridges=[]
for e in osm:
 t=e.get('tags',{});g=osmgeom(e)
 if g is None:continue
 url=f'https://www.openstreetmap.org/{e["type"]}/{e["id"]}'
 if t.get('barrier') or t.get('highway')=='steps' or t.get('foot') in no or t.get('access') in no:
  if g.intersects(city_geom):barriers.append(ft(g,dict(osm_type=e['type'],osm_id=e['id'],tags=json.dumps(t,ensure_ascii=False),source=url,interpretation='Физическое/картографическое условие; не автоматический запрет посещения ячейки')))
 if e['type']!='way' or not t.get('highway'):continue
 high=t['highway'];explicit=t.get('foot') in yes|{'official'}
 admitted=t.get('foot',t.get('access','yes')) not in no|{'military'} and t.get('motorroad')!='yes' and (explicit or high in walk or (high in {'primary','secondary','trunk','primary_link','secondary_link','trunk_link'} and t.get('sidewalk') in {'yes','both','left','right'}))
 incomplete=any(s in t.get('description','').lower() for s in ['недостроен','заброшен'])
 if incomplete:admitted=False;excluded.append(dict(osm_way=e['id'],reason=t['description'],source=url))
 if not admitted:continue
 if t.get('bridge') not in [None,'no']:bridges.append(g)
 one=t.get('oneway:foot','no');direction=-1 if one in {'-1','reverse'} else 1 if one in {'yes','1','true'} else 0
 if t.get('conveying') in {'forward','backward'}:direction=1 if t['conveying']=='forward' else -1
 for u,v in zip(e['nodes'],e['nodes'][1:]):
  if u==v or u in blocked or v in blocked:continue
  length=math.dist(xy[u],xy[v])
  if length<.001:continue
  for a,b in ([(u,v),(v,u)] if direction==0 else [(u,v)] if direction==1 else [(v,u)]):
   if not G.has_edge(a,b) or length<G[a][b]['weight']:G.add_edge(a,b,weight=length,way=e['id'],steps=int(high=='steps'))
print('GRAPH',G.number_of_nodes(),G.number_of_edges(),flush=True)
wc('01_Исключённые_недостроенные_пути.csv',excluded,['osm_way','reason','source'])
gj('01_Барьеры_и_условия.geojson',barriers)
nids=list(G);points=[Point(xy[n]) for n in nids];ntree=STRtree(points)
anchors={}
for h,g in grid.items():
 choices=[nids[int(k)] for k in ntree.query(g,predicate='intersects')]
 if choices:anchors[h]=min(choices,key=lambda n:(Point(xy[n]).distance(g.centroid),n))
frame_nodes=[n for n in G if frame.covers(Point(xy[n]))]
fd,fp=nx.multi_source_dijkstra(G.reverse(copy=False),frame_nodes,weight='weight')
def snap(g):
 p=g if g.geom_type=='Point' else g.representative_point();j=int(ntree.nearest(p));n=nids[j];gap=p.distance(points[j]);return p,n,gap
def pathgeom(ns):return LineString([xy[n] for n in ns]) if len(ns)>1 else Point(xy[ns[0]])
resources=[];resfs=[];respaths=[];resource_byhex=defaultdict(set)
res_lookup={r['resource_id']:r for r in cs(RES/'02_Реестр_ресурсов.csv')}
resrefs={r['id']:r['url'] for r in cs(RES/'01_Источники.csv')}
def addresource(rid,name,g,source,typ,status,old_id='',parent=''):
 source='; '.join(resrefs.get(k.strip(),k.strip()) for k in source.split(';'))
 p,n,gap=snap(g);minutes=(fd[n]+gap)/75 if gap<=100 and n in fd else None
 hs=hit(g);inside=g.intersects(frame)
 eligible=typ!='conditional' and minutes is not None and minutes<=15
 r=dict(resource_id=rid,parent_id=parent,place_id=old_id,name=name,type=typ,evidence_status=status,source=source,longitude=transform(LL,p).x,latitude=transform(LL,p).y,point_precision='Представительная точка геометрии, не обследованный вход' if g.geom_type!='Point' else 'Именованная точка; не обследованный вход',snap_node=n,snap_m=round(gap,3),frame_min=round(minutes,4) if minutes is not None else None,inside_framework=int(inside),eligible_by_network=int(eligible),external_candidate=int(eligible and not inside),hex_ids=';'.join(hs),limitation='Время по графу 10.12.2026 при 75 м/мин; вход, часы и фактический подход не проверены. OSM-кандидат не означает подтверждённый ОКН.')
 resources.append(r);resfs.append(ft(p,r))
 if eligible and not inside:
  for h in hs:resource_byhex[h].add(rid)
 if minutes is not None and not inside and gap<=100:
  ns=list(reversed(fp[n]));line=pathgeom(ns)
  if gap>.01 and line.geom_type=='LineString':line=LineString([p.coords[0],*line.coords])
  respaths.append(ft(line,dict(resource_id=rid,name=name,walk_min=round(minutes,4),snap_m=round(gap,3),candidate=int(eligible),role='Расчётный подход к ресурсу; не существующая экскурсия и не студенческий маршрут')))
for f in load(RES/'04_Геопривязанные_ресурсы.geojson')['features']:
 r=f['properties'];rid=r['resource_id'];g=transform(TM,shape(f['geometry']))
 if rid=='R10':
  for pid in ['P09','P11']:addresource(rid+'_'+pid,places[pid]['name'],pg[pid],places[pid]['source'],'memorial','Названный мемориал; категория охраны требует проверки',pid,rid)
 else:addresource(rid,r['name'],g,r['sources'],'conditional' if rid=='R12' else 'landscape' if rid=='R01' else 'cultural',r['heritage_evidence'],r['place_ids'],rid)
# Supplement with named cultural POIs from the existing locality snapshot, without claiming legal heritage rank.
used={1871363848,2453970205,2453970777,1928802677} # the last is a museum exhibit, not a separate destination
for e in osm:
 t=e.get('tags',{});name=t.get('name','');g=osmgeom(e)
 if g is None or not name or (e['type']=='node' and e['id'] in used):continue
 is_resource=e['type']=='node' and t.get('historic') in {'memorial','monument','ruins'} or t.get('amenity') in {'library','community_centre','arts_centre'}
 if not is_resource or not hit(g):continue
 addresource('OSM_'+e['type']+'_'+str(e['id']),name,g,f'https://www.openstreetmap.org/{e["type"]}/{e["id"]}','mapped_cultural','Названная картографическая ресурсная запись; существование, содержание и доступ требуют проверки')
wc('02_Ресурсные_точки_и_связь_с_каркасом.csv',resources)
gj('02_Ресурсные_точки.geojson',resfs);gj('03_Расчётные_подходы_к_ресурсам.geojson',respaths)
print('RESOURCES',len(resources),'EXTERNAL',sum(r['external_candidate'] for r in resources),flush=True)
# Service register: access is explicit for open WC. Unknown access is kept as a separate category.
services=[]
for e in osm:
 t=e.get('tags',{});g=osmgeom(e)
 if g is None:continue
 kind=None
 if t.get('amenity') in {'cafe','restaurant','fast_food','food_court'}:kind='food'
 elif t.get('amenity')=='toilets':kind='wc' if t.get('access') in yes|{'public'} or t.get('toilets:access') in yes|{'public'} else 'wc_unknown' if t.get('access') not in no else None
 elif t.get('amenity') in {'bench','shelter'}:kind='rest'
 elif t.get('highway')=='bus_stop' or t.get('amenity')=='bus_station' or (t.get('public_transport')=='platform' and t.get('bus')=='yes'):kind='stop'
 if not kind or (t.get('access') in no and t.get('foot') not in yes):continue
 p,n,gap=snap(g)
 services.append(dict(service_id=f"{e['type']}/{e['id']}",kind=kind,name=t.get('name',''),source=f"https://www.openstreetmap.org/{e['type']}/{e['id']}",node=n,snap_m=round(gap,3),snap_valid=int(gap<=100),longitude=transform(LL,p).x,latitude=transform(LL,p).y,opening_hours=t.get('opening_hours',''),access=t.get('access','не указан'),fee=t.get('fee','не указана'),verification='По тегам OSM, не натурная проверка'))
wc('03_Сервисы_и_режимы_доступа.csv',services)
gj('04_Сервисы.geojson',[ft(Point(TM(r['longitude'],r['latitude'])),r) for r in services])
catch={}
for kind in ['food','wc','wc_unknown','rest','stop']:
 rr=[s for s in services if s['kind']==kind and s['snap_valid']]
 if not rr:catch[kind]={};continue
 H=G.reverse(copy=True);supernode='SERVICE_SOURCE';H.add_node(supernode)
 lookup={}
 for i,s in enumerate(rr):
  sn='S_'+s['service_id'];lookup[sn]=s;H.add_edge(supernode,sn,weight=0);H.add_edge(sn,s['node'],weight=s['snap_m'])
 dist,paths=nx.single_source_dijkstra(H,supernode,weight='weight');catch[kind]={n:(dist[n],lookup[paths[n][1]]) for n in G if n in dist}
servicehex=[]
for h in grid:
 n=anchors.get(h);r=dict(hex_id=h,anchor_node=n,anchor_type='Ближайший к центроиду узел сети внутри ячейки' if n else 'Не найден в снимке; не доказательство отсутствия пути')
 for k in catch:
  val=catch[k].get(n);r[k+'_min']=round(val[0]/75,4) if val else None;r[k+'_id']=val[1]['service_id'] if val else '';r[k+'_within10']=int(val[0]<=750) if val else None
 r['wc_readiness']='по реестру есть открытый WC до 10 минут' if r['wc_within10']==1 else 'доступ ближайшего WC неизвестен' if r['wc_unknown_within10']==1 else 'в реестре не найден открытый WC до 10 минут' if n is not None else 'нет расчёта'
 r['readiness']='Кандидат; реальные входы и режимы не проверены';servicehex.append(r)
wc('04_Сервисы_по_ячейкам_10мин.csv',servicehex)
serv_by={r['hex_id']:r for r in servicehex}
print('SERVICES',dict(Counter(s['kind']for s in services)),flush=True)
# Same short-connection test as Kazan. No imagined bridge or straight water crossing.
inside={h for h in grid if hp[h]['included']};neighbours=defaultdict(set)
for a in inside:
 g=grid[a]
 for k in gtree.query(g.buffer(.3)):
  h=gids[int(k)]
  if h not in inside and g.boundary.intersection(grid[h].buffer(.3)).length>20:neighbours[h].add(a)
br=[];brfs=[];bhex=set();cache={}
for h,ns in neighbours.items():
 if len(ns)<2:continue
 n=anchors.get(h);best=None
 if n is not None:
  for a,b in itertools.combinations(sorted(ns),2):
   aa=anchors.get(a);bb=anchors.get(b)
   if aa is None or bb is None:continue
   for nn,rev in [(aa,False),(bb,True)]:
    if (nn,rev) not in cache:cache[(nn,rev)]=nx.single_source_dijkstra(G.reverse(copy=False) if rev else G,nn,cutoff=750,weight='weight')
   da,pa=cache[(aa,False)];db,pb=cache[(bb,True)]
   if n not in da or n not in db:continue
   length=da[n]+db[n];chain=pa[n]+list(reversed(pb[n]))[1:]
   if length<=750 and len(chain)==len(set(chain)) and pathgeom(chain).intersection(grid[h]).length>10 and (best is None or length<best[0]):best=(length,a,b,chain)
 r=dict(hex_id=h,neighbours=';'.join(sorted(ns)),valid=int(best is not None),walk_min=round(best[0]/75,4) if best else None,role='Проход между ячейками одного исходного контура; не новый мост' if best else 'Путь по критерию не найден')
 br.append(r)
 if best:bhex.add(h);brfs.append(ft(pathgeom(best[3]),r))
wc('05_Короткие_связи_между_участками_10мин.csv',br,['hex_id','neighbours','valid','walk_min','role']);gj('05_Короткие_расчётные_связи.geojson',brfs)
# All current cells are one polygon component: the inter-component chain branch has no pair to connect.
parts=list(frame.geoms) if hasattr(frame,'geoms') else [frame];assert len(parts)==1
water=unary_union([transform(TM,shape(f['geometry'])) for name in ['osm_water.geojson','luga_background.geojson'] for f in load(V8/'gis'/name)['features']])
water=water.intersection(unary_union(list(grid.values())))
gj('06_Известная_акватория.geojson',[ft(water,dict(source='Сохранённые водные слои местности v8/исходный river.geojson',interpretation='Физический водный слой, не охранный контур и не правовой запрет'))])
# Local layer: score 5 alone is explicitly labelled frequent. No invented 4/5 inclusion cutoff.
idx={int(r['csv_row']):r['response_id'] for r in cs(V3/'local/01_Индекс_анкет.csv')}
s=(V3/'inputs/Опрос жителей г. Кингисепп.csv').read_text(encoding='utf-8-sig');dial=csv.Sniffer().sniff(s[:10000]);survey=list(csv.reader(s.splitlines(),dial))
localactors=defaultdict(set);localobjs=[];localledger=[]
for col,pid,name in [(46,'P25','Летний сад'),(47,'P18','Смотровая площадка'),(48,'P30','Октябрьский бульвар'),(49,'P08','Роща Пятисот'),(50,'P15','Романовка')]:
 actors={idx[i] for i,r in enumerate(survey[1:],2) if r[col]=='5'};hs=hit(pg[pid]) if pid in pg else []
 for h in hs:localactors[h].update(actors)
 localobjs.append(dict(place_id=pid,name=name,N=74,score1=sum(r[col]=='1'for r in survey[1:]),score5=len(actors),score5_pct=round(100*len(actors)/74,3),actors=';'.join(sorted(actors)),hex_ids=';'.join(hs),location_status='Контекст территории; не отдельное свидетельство в каждой ячейке' if hs else 'Не установлено; не геопривязано предположительно'))
 for actor in sorted(actors):localledger.append(dict(actor=actor,place_id=pid,column=col+1,basis='Ответ 5: часто посещаю',hex_ids=';'.join(hs)))
wc('06_Локальные_практики_по_местам.csv',localobjs);wc('07_Связь_анкета_место_практика.csv',localledger)
wc('08_Негеопривязанные_локальные_свидетельства.csv',cs(V3/'local/06_Именованные_места_в_открытых_ответах.csv'))
zonefs=[];zonerows=[];pfs=[];potentialcells=set();orestrict=set()
station=next(e for e in osm if e.get('tags',{}).get('amenity')=='bus_station')
station_geometry=osmgeom(station)
station_hexes=set(hit(station_geometry))
gj('09_Датированный_случай_помехи.geojson',[ft(station_geometry,dict(case_id='MEDIA01',place='Автостанция Кингисепп',publication_date='2026-08-27',event_date='2026-08-20',source='https://www.vostbereg.ru/sfera-otvetstvennosti/',basis='В сообщении о встрече жителей указано отсутствие крыши над посадочной площадкой; вопрос обустройства автостанции в работе',precision='Общая точка автостанции; положение конкретной посадочной площадки не установлено',tourism_cause='Не установлена',current_status='Состояние на 11.12.2026 не подтверждено'))])
for f in hf:
 h=f['properties']['hex_id'];g=grid[h];old=f['properties'];resource_ids=sorted(resource_byhex.get(h,[]));potential_roles=[]
 if old['included'] and old['connector']:potential_roles.append('Связующая ячейка исходного каркаса')
 if not old['included'] and resource_ids:potential_roles.append('Культурный ресурс с расчётной связью до 15 минут')
 if h in bhex:potential_roles.append('Короткая расчётная связь через внешнюю ячейку до 10 минут')
 waterpct=100*g.intersection(water).area/g.area;bn=sum(bridge.intersects(g) for bridge in bridges);oreason=[]
 if waterpct>=99.999 and bn==0:oreason.append('Полностью известная акватория без зарегистрированного допустимого пешеходного моста')
 zones=[]
 if old['O'] or old['K'] or old['U']:zones.append('T')
 if localactors[h]:zones.append('M')
 if h in station_hexes:zones.append('K')
 if potential_roles:zones.append('P');potentialcells.add(h)
 geometric_restriction=bool(oreason)
 dated_action_context=g.intersection(water).area>.01
 if dated_action_context:oreason.append('Опубликованный условный сезонный режим выхода на лёд: постановление 11.12.2025 №4220, сообщение 02.02.2026. Только водная часть ячейки и только названное действие; актуальная применимость на 11.12.2026 не установлена')
 if oreason:zones.append('O')
 if geometric_restriction:orestrict.add(h)
 r=dict(hex_id=h,in_framework=old['included'],T=int('T'in zones),M=int('M'in zones),K=int('K'in zones),P=int('P'in zones),O=int('O'in zones),O_geometric=int(geometric_restriction),O_dated_action=int(dated_action_context),O_current_action_applicable=None,zones=';'.join(zones),O_programs=old['O'],K_programs=old['K'],U_reviews=old['U'],M_respondents=len(localactors[h]),M_N=74,M_actors=';'.join(sorted(localactors[h])),potential_roles='; '.join(potential_roles),resource_ids=';'.join(resource_ids),water_pct=round(waterpct,6),pedestrian_bridge_n=bn,restriction_basis='; '.join(oreason),dated_water_action_context='Опубликован условный режим выхода на лёд; применимость на расчётную дату не установлена' if dated_action_context else '',K_status='MEDIA01: сообщение августа 2026 об отсутствии крыши над посадочной площадкой; общая точка автостанции, текущее состояние не проверено; туристская причина не установлена' if h in station_hexes else 'Не зарегистрировано адресное свидетельство в этом наборе; не отсутствие всех помех',coverage='Сетка всего поселения; сеть и POI ограничены исходным снимком центра',values_status='Нет сопоставимого прямого вопроса о ценностях конкретных мест',recommendations_status='Вопроса о рекомендации места туристам нет')
 zonerows.append(r);zonefs.append(dict(type='Feature',geometry=f['geometry'],properties=r))
 if potential_roles:pfs.append(dict(type='Feature',geometry=f['geometry'],properties=r))
wc('09_Диагностика_пяти_признаков_по_гексагонам.csv',zonerows);gj('07_Гексагоны_диагностики.geojson',zonefs);gj('08_Ячейки_потенциала_кандидаты.geojson',pfs)
wc('10_Ограничения_акватория_по_казанскому_правилу.csv',[dict(hex_id=r['hex_id'],water_pct=r['water_pct'],pedestrian_bridge_n=r['pedestrian_bridge_n'],restriction_basis=r['restriction_basis'])for r in zonerows if r['O_geometric']],['hex_id','water_pct','pedestrian_bridge_n','restriction_basis'])
pcandidates=[r for r in resources if r['external_candidate']]
for r in pcandidates:
 hs=r['hex_ids'].split(';');ss=serv_by[hs[0]] if hs else None
 for k in ['food','wc','wc_unknown','rest','stop']:r[k+'_from_hex_min']=ss.get(k+'_min') if ss else None
 r['action_regime']='Режим внешнего осмотра/прохода и входа не установлен полностью; не готовый маршрут'
wc('11_Внешние_точки_потенциала.csv',pcandidates,list(resources[0]) if not pcandidates else None)
pairrows=[]
for a,b in itertools.combinations(['T','M','K','P','O'],2):
 matches=[r for r in zonerows if r[a] and r[b]];pairrows.append(dict(first=a,second=b,cells=len(matches),in_framework=sum(r['in_framework']for r in matches),hex_ids=';'.join(r['hex_id']for r in matches),interpretation='Совпадение геометрий/признаков, не доказательство причинной связи'))
wc('12_Пересечения_признаков.csv',pairrows)
sensitivity=[]
for cut in [10,15,20]:
 ids={r['resource_id']for r in resources if r['type']!='conditional' and not r['inside_framework'] and r['frame_min'] is not None and r['frame_min']<=cut}
 sensitivity.append(dict(resource_time_min=cut,external_resources=len(ids),resource_ids=';'.join(sorted(ids)),baseline=int(cut==15),interpretation='Проверка рабочего временного критерия, не пересмотр Казани и не прогноз спроса'))
wc('13_Чувствительность_доступности_ресурсов.csv',sensitivity)
wc('14_Якоря_и_охват_сети.csv',[dict(hex_id=h,node=anchors.get(h),anchor_in_hex=int(h in anchors),in_framework=hp[h]['included'])for h in grid])
checks=dict(date='2026-12-11',hexes=len(grid),frame_cells=len(inside),frame_polygon_parts=len(parts),network_nodes=len(G),network_edges=G.number_of_edges(),network_hex_anchors=len(anchors),resource_points=len(resources),external_resource_candidates=len(pcandidates),short_connection_candidates=len(br),short_connections_valid=len(bhex),chain_between_polygon_parts_applicable=False,service_counts=dict(Counter(s['kind']for s in services)),zone_counts={k:sum(r[k]for r in zonerows)for k in ['T','M','K','P','O']},potential_inside=sum(h in inside for h in potentialcells),potential_outside=sum(h not in inside for h in potentialcells),full_water_restriction_cells=len(orestrict),dated_water_action_context_cells=sum(r['water_pct']>0 for r in zonerows),survey_records=len(survey)-1,local_geocoded_places=sum(bool(r['hex_ids'])for r in localobjs),local_unlocated_places=sum(not bool(r['hex_ids'])for r in localobjs),speed_m_min=75,snap_limit_m=100,service_limit_min=10,resource_limit_min=15,student_project_used=False,frame_changed=False)
js('audit/Результаты_расчёта.json',checks)
assert before=={str(p):sha(p)for p in inputs}
js('audit/Сохранность_источников.json',dict(checked=len(before),unchanged=True,sha256=before))
shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
print(json.dumps(checks,ensure_ascii=False,indent=2),flush=True)
