import sys,json,sqlite3,math,heapq,shutil,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
import shapely
from shapely.geometry import shape,Point
from shapely.ops import transform
from pyproj import Transformer
import networkx as nx
R=Path(__file__).resolve().parents[1];B=Path(r'C:\Users\Vlada\Documents\Codex');OLD=R/'outputs/Связность_и_развитие_каркаса_версия_3';OUT=R/'outputs/Казань_пять_зон_2026-12-10';OUT.mkdir(exist_ok=True)
for name in ['map.html','map.js','style.css','Правила_пяти_зон.txt','Обособленные_фрагменты.csv','Граница_существующего_каркаса.geojson','Варианты_связей.geojson','Равные_секторы_пяти_зон.geojson']:shutil.copy2(OLD/name,OUT/name)
shutil.copytree(OLD/'vendor',OUT/'vendor',dirs_exist_ok=True)
D=json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.HEX_DATA='):-1]);V=D['development'];candidates=V['candidates']['features']
# Reuse the reviewed network-construction block, without rerunning the map export.
source=(R/'work/connectivity.py').read_text(encoding='utf-8');block=source[source.index('def gpkg_geom('):source.index('nodes_by_comp=')];exec(block)
node_ids=list(G);points=[Point(xy[n]) for n in node_ids];node_tree=shapely.STRtree(points);rev=G.reverse(copy=False)
service_db=sqlite3.connect(next((B/'2026-12-08/ner-3/work').glob('*service*.gpkg')));service_db.row_factory=sqlite3.Row
services={};sources={'food':{},'wc':{}};unattached=[]
for row in service_db.execute("select * from service_points where category='food' or (category='wc' and access_group='open')"):
 row=dict(row);pt=gpkg_geom(row.pop('geom'));idx=int(node_tree.nearest(pt));gap=pt.distance(points[idx]);sid=row['category']+':'+row['osm_id'];row.update(snap_m=round(gap,1),node=node_ids[idx]);services[sid]=row
 if gap>100:unattached.append(sid);continue
 node=node_ids[idx];cost=gap
 if node not in sources[row['category']] or cost<sources[row['category']][node][0]:sources[row['category']][node]=(cost,sid)
def nearest_services(initial):
 dist={u:v[0] for u,v in initial.items()};owner={u:v[1] for u,v in initial.items()};heap=[(v[0],u) for u,v in initial.items()];heapq.heapify(heap)
 while heap:
  cost,u=heapq.heappop(heap)
  if cost!=dist[u]:continue
  for v,edge in rev[u].items():
   trial=cost+edge['weight']
   if trial<dist.get(v,float('inf')):dist[v]=trial;owner[v]=owner[u];heapq.heappush(heap,(trial,v))
 return dist,owner
results={k:nearest_services(v) for k,v in sources.items()};to_m=Transformer.from_crs(4326,32639,always_xy=True).transform
for f in candidates:
 p=f['properties'];poly=transform(to_m,shape(f['geometry']));inside=[int(i) for i in node_tree.query(poly) if poly.covers(points[int(i)])];anchor=min(inside,key=lambda i:points[i].distance(poly.centroid)) if inside else None
 catch={}
 for kind,(dist,owner) in results.items():
  if anchor is None or node_ids[anchor] not in dist:catch[kind]=None;continue
  n=node_ids[anchor];sid=owner[n];service=services[sid];minutes=dist[n]/75
  catch[kind]=dict(service_id=sid,name=service['name'] or service['kind'],walk_min=round(minutes,1),within_10=minutes<=10,snap_m=service['snap_m'],url=service['osm_url'],opening_hours=service['opening_hours'],access_group=service['access_group'])
 p['service_catchment']=catch;p['service_anchor']=None if anchor is None else dict(node_id=node_ids[anchor],center_offset_m=round(points[anchor].distance(poly.centroid),1));walk=p.get('walk_stop_min');stop_ok=isinstance(walk,(int,float)) and 0<=walk<=10
 p['service_ready']=bool(catch['food'] and catch['food']['within_10'] and catch['wc'] and catch['wc']['within_10'] and stop_ok)
 conditions=[]
 for kind,label in [('food','питанию'),('wc','туалету с открытым доступом по реестру')]:
  v=catch[kind]
  if not v:conditions.append('Проверить доступ к '+label+': нет рассчитанной сетевой связи')
  elif not v['within_10']:conditions.append('Обеспечить доступ к '+label+' в пределах рабочего бюджета 10 минут; ближайший рассчитанный вариант — '+str(v['walk_min'])+' мин')
 if not stop_ok:conditions.append('Проверить или улучшить подход к общественному транспорту: рабочая проверка до 10 минут не пройдена')
 conditions+=['Подтвердить фактический доступ к сервисам, часы работы и финальные подходы к входам','Обследовать непрерывность и безопасность пешеходного пути','Определить сценарий посещения и вместимость участка','Проверить совместимость посещения с местными практиками','Установить допустимые действия по режиму конкретной территории']
 p['development_conditions']=conditions;p['potential_stage']='Кандидат для обследования'
 p['inclusion_checks']=[dict(name='Ресурс или роль в связи',state='Основание выявлено',verified=False),dict(name='Сетевая доступность и сервисы',state='Предварительная проверка пройдена' if p['service_ready'] else 'Нужны проверки / улучшения',verified=False),dict(name='Фактические проходы и входы',state='Требуется обследование',verified=False),dict(name='Совместимость с местными практиками',state='Не подтверждена',verified=False),dict(name='Допустимость преобразований',state='Режим требует проверки',verified=False),dict(name='Содержание посещения и вместимость',state='Требуется обоснование',verified=False)]
for place in D['places'].values():
 dg=place['diagnostic']
 for key in ['valued','practice','resident_conflict','recommendations','negative']:
  rows=dg[key];survey={r['actor'] for r in rows if r['source']=='survey'};interview={r['actor'] for r in rows if r['source']=='interview'}
  dg[key+'_counts']=dict(survey=len(survey),interview=len(interview),level='Повторяющийся сигнал в опросе' if len(survey)>=2 else 'Повторяющийся сигнал в интервью' if len(interview)>=2 else 'Единичный сигнал' if rows else 'Нет свидетельства',cross_method=bool(survey and interview))
  if key=='valued':dg['contradictory_values']=bool(rows and dg['negative'])
allfeatures=D['hexes']['features']+candidates
for f in allfeatures:
 p=f['properties'];linked=[pl for pl in D['places'].values() if p['hex_id']in pl['hexes']];p['evidence_scope']='Территориальный контекст / смешанное покрытие' if any(not pl['hex_eligible'] for pl in linked if pl['diagnostic']['resident_conflict'] or pl['diagnostic']['local_value']) else 'Локализованные объекты либо пространственные показатели'
 p['conflict_level']='Сигнал напряжения; конфликт интересов требует подтверждения' if p['zone_signals']['conflict'] else None
 p['inclusion_decision']='Не включён: кандидат для обследования' if p.get('status')=='candidate_outside' else 'В существующей границе'
D['five_zone_meta']['service_rule']='Рабочая предварительная проверка: питание и туалет с открытым доступом по реестру в пределах 10 минут по направленной пешеходной сети; подход к остановке ≤10 минут. Отсутствие сервиса внутри гексагона само по себе не является дефицитом. Финальные подходы, доступ и часы работы требуют проверки.'
D['build_meta']=dict(date='10.12.2026',source_date='08.12.2026',network_date='03.11.2026',service_search='Reverse directed multi-source shortest paths; speed 75 m/min; source snap ≤100 m, terminal snap added as straight-line distance; origins are network nodes inside cells nearest their centroids',service_budget_min=10,not_a_verified_entry_route=True)
(OUT/'data.js').write_text('window.HEX_DATA='+json.dumps(D,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
for name,fc in [('Кандидатные_ячейки_вне_границы',V['candidates']),('Существующие_352_ячейки',D['hexes'])]:(OUT/(name+'.geojson')).write_text(json.dumps(fc,ensure_ascii=False),encoding='utf-8')
checks=dict(existing_cells=len(D['hexes']['features']),candidates=len(candidates),default_candidates=sum(f['properties']['default_visible'] for f in candidates),service_check_passed=sum(f['properties']['service_ready'] for f in candidates),ready_for_inclusion=0,boundary_unchanged=V['boundary']==json.loads((OLD/'Граница_существующего_каркаса.geojson').read_text(encoding='utf-8')),services_attached={k:len(v) for k,v in sources.items()},services_without_snap=len(unattached),same_zone_memberships=all(f['properties']['zone_types']==o['properties']['zone_types'] for f,o in zip(allfeatures,json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.HEX_DATA='):-1])['hexes']['features']+json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.HEX_DATA='):-1])['development']['candidates']['features'])))
assert checks['existing_cells']==352 and checks['boundary_unchanged'] and checks['same_zone_memberships']
(OUT/'Проверка.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'Основания_и_условия_гексагонов.csv').open('w',encoding='utf-8-sig',newline='') as stream:
 keys=['hex_id','zone_types','status','default_visible','evidence_scope','conflict_level','potential_stage','food_name','food_min','wc_name','wc_min','walk_stop_min','service_ready','inclusion_decision','development_conditions'];w=csv.DictWriter(stream,fieldnames=keys,delimiter=';',extrasaction='ignore');w.writeheader()
 for f in allfeatures:
  p=dict(f['properties']);p['zone_types']=' | '.join(p['zone_types']);p['development_conditions']=' | '.join(p.get('development_conditions',[]))
  for kind in ['food','wc']:
   v=p.get('service_catchment',{}).get(kind) or {};p[kind+'_name']=v.get('name');p[kind+'_min']=v.get('walk_min')
  w.writerow(p)
print(json.dumps(checks,ensure_ascii=False),flush=True)
