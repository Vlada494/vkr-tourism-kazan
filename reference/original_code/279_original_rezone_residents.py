import json,csv,math,sqlite3,sys,shutil,html,hashlib,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
import numpy as np
from shapely.geometry import shape,mapping,Polygon
from shapely.ops import transform
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];B=Path(r'C:\Users\Vlada\Documents\Codex');OLD=R/'outputs/Переклассификация_Казань_пять_зон';OUT=R/'outputs/Казань_практики_горожан';OUT.mkdir(exist_ok=True)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
D=json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.RECLASS_DATA='):-1]);objects=D['objects']
L=load(B/'2026-12-08/files-mentioned-by-the-user-2026/outputs/Карта_локального_слоя_Казани_зоны_2026-12-08/data.json');E=load(B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/experience-data.json')
aliases={sid:pid for pid,o in objects.items() for sid in o.get('source_object_ids',[pid])}
aliases.update({'L1_868484cf08b8':'ekiyat','L1_b7332cc7a450':'library','L1_d395caa4c9f7':'chakchak','L1_e8bf93171e55':'tatderevnya','L1_67eded96fb41':'circus','L1_8004899949a1':'zoo'})
def canon(pid):return aliases.get(pid,pid)
Q={q['id']:q for q in L['survey_questions']};current={r['actor'] for r in Q['sample_groups']['records'] if r['group']=='Нынешние'}
practice_q=['frequent_places','known_places','leisure_places'];negative_q=['avoided_places','negative_places','tourism_locations'];eligible={r['actor'] for q in practice_q for r in Q[q]['records'] if r['actor']in current and r['answered']and r['applicable']};negative_eligible={r['actor'] for q in negative_q for r in Q[q]['records'] if r['actor']in current and r['answered']and r['applicable']}
audit=[];unmapped=[]
for o in objects.values():
 o['resident_v6']=dict(practice_actors=[],value_actors=[],protect_actors=[],burden_actors=[],interference_actors=[],review_conflict_ids=[],evidence=[],context=[],interviews=[])
def evidence(pid,r,q,kind,quote=None,note='Прямо названное место; геометрия взята из проверенного реестра'):
 pid=canon(pid)
 e=dict(place_id=pid,actor=r['actor'],source='survey',question=q,kind=kind,quote=quote or r['text'],note=note)
 audit.append(e)
 if pid not in objects:unmapped.append(e);return
 v=objects[pid]['resident_v6'];v['evidence'].append(e)
 field={'practice':'practice_actors','value':'value_actors','protect':'protect_actors','burden':'burden_actors','interference':'interference_actors'}.get(kind)
 if field:v[field].append(r['actor'])
 else:v['context'].append(e)
for qid in practice_q:
 for r in Q[qid]['records']:
  if r['actor']not in current or not r['answered']:continue
  for pl in r['places']:evidence(pl['id'],r,qid,'practice')
# This question is explicitly about excessive tourism. Two answers reject that interpretation.
for r in Q['tourism_locations']['records']:
 if r['actor']not in current or not r['answered']:continue
 for pl in r['places']:
  evidence(pl['id'],r,'tourism_locations','context' if r['actor']in ['R068','R072'] else 'burden',note='Вопрос о чрезмерном числе туристов; исключены ответы без претензии. Это частота упоминаний, не доля пользователей, испытывающих помехи.')
# Clause-level recoding: negative statements about other places in a list are not propagated.
clauses={
 ('avoided_places','R009'):('baumana','Баумана, очень много людей и ощущение беспорядка и грязи'),
 ('avoided_places','R049'):('baumana','Стараюсь избегать ул. Баумана, слишком много людей.'),
 ('avoided_places','R054'):('baumana','Баумана - не люблю - много людей, шума визуального в том числе, ощущение какой-то помойки'),
 ('avoided_places','R060'):('baumana','Баумана избегаю (шумно, куча людей, листовок и сложно ходить)'),
 ('avoided_places','R064'):('baumana','Предпочитаю не ходить на улицу Баумана из-за большого количества людей'),
 ('avoided_places','R066'):('baumana','Стараюсь не появляться в районе Кольца, улицы Баумана : многолюдно, грязно, шум от зазывал и навязчивых экскурсий'),
 ('avoided_places','R076'):('baumana','Улица Баумана , слишком много туристов'),
 ('avoided_places','R078'):('baumana','Не нравится центр города в час пик/туристический сезон/во время массовых мероприятий, особенно ул. Баумана. Тяжело передвигаться в толпе, сложно быть в общественном транспорте и даже аудио-визуально тяжело бывает от обилия шума, ярких вывесок и уличной музыки'),
 ('negative_places','R002'):('baumana','Баумана когда много людей.'),
 ('negative_places','R007'):('baumana','Баумана, слишком много людей'),
 ('negative_places','R066'):('baumana','Улица Баумана: людно, грязно, шум от зазывал, в вечернее время люди в измененном сознании. Переполненный общественный транспорт'),
 ('negative_places','R071'):('baumana','ул. Баумана отталкивает многолюдностью и громкими звуками'),
}
for qid in ['avoided_places','negative_places']:
 for r in Q[qid]['records']:
  if r['actor']not in current or not r['answered']:continue
  key=(qid,r['actor']);coded=clauses.get(key)
  if coded:evidence(coded[0],r,qid,'interference',coded[1],note='Проверена связь конкретного места и негативной многолюдности / помех. Источник скопления не всегда установлен как туристский.')
  for pl in r['places']:
   if coded and canon(pl['id'])==coded[0]:continue
   evidence(pl['id'],r,qid,'urban_context',note='Негативное впечатление или избегание; связь с туристской нагрузкой не доказана. Не назначает зону напряжения.')
for r in Q['tourism_protected_places']['records']:
 if r['actor']not in current or not r['answered']:continue
 for pl in r['places']:
  if pl['id']=='L1_427970b4afde':
   unmapped.append(dict(place_id=pl['id'],actor=r['actor'],source='survey',question='tourism_protected_places',kind='protect',quote=r['text'],note='В ответе говорится об улицах за пределами центра. Не привязывается к центру.'));continue
  evidence(pl['id'],r,'tourism_protected_places','protect',note='Прямая просьба не усиливать популярность. Это не автоматически любимое место и не согласие всех жителей.')
# Existing, attributable direct value statements. Multi-place adjective lists remain context.
seen=set()
for e in L['evidence']:
 if e.get('past') or e.get('provisional') or e.get('contextual') or e['group']!='Нынешние':continue
 pid=canon(e['place'])
 if pid not in objects:continue
 if e['source']=='survey' and any(t in e['themes']for t in ['protect']) and e['actor']in current:
  # Already captured from complete question records; no double counting.
  continue
 if e['source']=='survey' and any(w in e['quote'].lower()for w in ['любим','родн','значим','сохран']) and 'practice'not in e['themes']:
  key=(pid,e['actor'],e['quote'])
  if key not in seen:
   seen.add(key);evidence(pid,dict(actor=e['actor'],text=e['quote']),'direct_value','value',note='Буквальное прямое высказывание о ценности; неполная оценка привязанности')
 if e['source']=='interview' and ('positive'in e['themes']or 'calm'in e['themes']):
  key=(pid,e['actor'],e['quote'])
  if key not in seen:
   seen.add(key);objects[pid]['resident_v6']['interviews'].append(dict(actor=e['actor'],quote=e['quote'],kind='Ценность / приятные ассоциации',locator=e.get('locator'),note='Качественное пояснение; не прибавляется к числу анкет'))
# Interview re-read: the former orientation code concealed a direct interference statement.
iv=next((e for e in L['evidence'] if e['source']=='interview'and e['actor']=='I02'and e['quote'].startswith('Дискомфорт во время пика')),None)
if iv:
 objects['baumana']['resident_v6']['interviews'].append(dict(actor='I02',quote=iv['quote'],kind='Избегание из-за скопления',locator=iv.get('locator'),note='Анкета и интервью могут принадлежать одному человеку; не суммируются'))
 unmapped.append(dict(place_id='Окрестности Кольца',actor='I02',source='interview',question='interview',kind='interference',quote=iv['quote'],note='Границы окрестностей не заданы: не переносится на всё здание торгового центра'))
for e in E['evidence']:
 text=e['quote'].lower();pid=canon(e['place_id'])
 if e['polarity']=='negative'and (e['aspect']=='queue'or any(s in text for s in ['народу просто ужас','не разойтись']))and pid in objects:
  v=objects[pid]['resident_v6'];v['review_conflict_ids'].append(e['review_id']);v['evidence'].append(dict(place_id=pid,actor=e['review_id'],source='review',question=e['aspect'],kind='visitor_interference',quote=e['quote'],url=e['url'],note='Посетительская теснота / очередь; статус местного жителя не установлен. Полнота оценочного корпуса не подтверждена.'))
for o in objects.values():
 v=o['resident_v6']
 for k in ['practice_actors','value_actors','protect_actors','burden_actors','interference_actors','review_conflict_ids']:v[k]=sorted(set(v[k]))
 v['practice_n']=len(v['practice_actors']);v['practice_N']=len(eligible);v['practice_share']=v['practice_n']/len(eligible)
 v['tension_actors']=sorted(set(v['burden_actors'])|set(v['interference_actors']));v['tension_n']=len(v['tension_actors']);v['tension_N']=len(negative_eligible);v['tension_share']=v['tension_n']/len(negative_eligible);v['review_n']=len(v['review_conflict_ids']);v['review_N']=None
pop=[o for o in objects.values()if o['resident_v6']['practice_n']>0];reviewpop=[o for o in objects.values()if o['U']is not None and len(o['U'])>0]
cuts={q:dict(practice=float(np.percentile([o['resident_v6']['practice_share']for o in pop],q)),reviews=float(np.percentile([len(o['U'])for o in reviewpop],q)))for q in [65,75,85]}
def object_types(o,q=75,repeats=2):
 v=o['resident_v6'];tour=(o['O']is not None and (len(o['O'])>=1 or len(o['K'])>=2)and len(o['U'])>=max(5,cuts[q]['reviews']))
 local=v['practice_n']>=2 and v['practice_share']>=cuts[q]['practice']
 tension=v['tension_n']>=repeats or v['review_n']>=repeats
 return dict(influence=tour,local=local,conflict=tension)
for o in objects.values():o['types_v6']=object_types(o)
tm=Transformer.from_crs(4326,32639,always_xy=True).transform;ll=Transformer.from_crs(32639,4326,always_xy=True).transform
existing={f['properties']['hex_id']for f in D['hexes']['features']if f['properties']['in_framework']};oldfeatures={f['properties']['hex_id']:f for f in D['hexes']['features']};target=set(oldfeatures)
for o in objects.values():
 v=o['resident_v6']
 if v['practice_n']or v['protect_actors']or v['tension_n']or v['review_n']:target.update(o['hexes'])
grid={};geoms={}
def gpkggeom(blob):
 import shapely
 env=(blob[3]>>1)&7;return shapely.from_wkb(blob[8+{0:0,1:32,2:48,3:48,4:64}[env]:])
for pattern,table in [('*heritage*.gpkg','heritage_hex_250'),('*service*.gpkg','service_hex_250'),('*transport*.gpkg','transport_hex_250'),('*barriers*.gpkg','barrier_hex_250'),('*walk*.gpkg','walk_hex_250')]:
 c=sqlite3.connect(next((B/'2026-12-08/ner-3/work').glob(pattern)));c.row_factory=sqlite3.Row
 for r in c.execute('select * from '+table):
  hid=r['hex_id'];grid.setdefault(hid,{}).update({k:r[k]for k in r.keys()if k not in ['fid','geom','hex_id']})
  if hid in target and hid not in geoms:geoms[hid]=mapping(transform(ll,gpkggeom(r['geom'])))
 c.close()
features=[]
for hid in sorted(target):
 if hid in oldfeatures:f=oldfeatures[hid]
 elif hid in geoms:f=dict(type='Feature',geometry=geoms[hid],properties=dict(hex_id=hid,in_framework=False,object_ids=[i for i,o in objects.items()if hid in o['hexes']],resource_ids=[],bridge=None,chains=[],service_availability={k:None for k in ['food','wc','rest','stop']},service_catchment={},frame_min=None,readiness='не проверено: новая ячейка локального слоя',**grid[hid]))
 else:continue
 p=f['properties'];obs=[objects[i]for i in p['object_ids']];p['old_status_v5']=dict(p.get('zone_status',{}));local=any(o['types_v6']['local']for o in obs);p['local_priority']=local
 p['resource_candidate']=p.get('zone_status',{}).get('potential')in ['confirmed','preliminary_chain']
 p['heritage_context']=bool((p.get('zones_pct')or 0)>0 or(p.get('territories_pct')or 0)>0)
 p['zone_status']={k:'none'for k in ['influence','potential','local','conflict','restriction']}
 for k in ['influence','local','conflict']:
  if any(o['types_v6'][k]for o in obs):p['zone_status'][k]='confirmed'
 if not local:p['zone_status']['potential']=p['old_status_v5'].get('potential','none')
 if (p.get('water_pct')or 0)>=50:p['zone_status']['restriction']='confirmed'
 elif p.get('network_break')is True:p['zone_status']['restriction']='preliminary'
 p['signal_types']=[]
 if any(o['resident_v6']['protect_actors']or o['resident_v6']['value_actors']for o in obs)and not local:p['signal_types'].append('local')
 if any(o['resident_v6']['tension_n']or o['resident_v6']['review_n']for o in obs)and p['zone_status']['conflict']=='none':p['signal_types'].append('conflict')
 if p['zone_status']['potential']=='reserve':p['signal_types'].append('potential')
 p['local_object_ids']=[o['id']for o in obs if o['types_v6']['local']];p['conflict_object_ids']=[o['id']for o in obs if o['types_v6']['conflict']]
 p['planning_rule']='Сохранять местные практики; новые туристские аттракторы и увеличение потока в этом проекте не предлагаются'if local else 'Потенциал требует проверки совместимости с местными практиками и фактического доступа'
 p['zone_types']=[k for k,s in p['zone_status'].items()if s in ['confirmed','preliminary','preliminary_chain']];p['confirmed_types']=[k for k,s in p['zone_status'].items()if s=='confirmed'];p['preliminary_types']=[k for k,s in p['zone_status'].items()if s in ['preliminary','preliminary_chain']]
 p['thresholds']=dict(practice_percentile=75,practice_share=cuts[75]['practice'],practice_min_people=2,tension_min_repeated_source=2,tourist_review_percentile=75,tourist_review_cut=cuts[75]['reviews'],resource_access_min=15,bridge_access_min=10,water_cover_min_pct=50)
 p['missing_data']=['Полная оценка привязанности и любимых качеств по месту не установлена','Доля пользователей места, испытывающих помеху, неизвестна','Оценочная кодировка отзывов неполная','Входы, часы посещения и вместимость требуют проверки']
 features.append(f)
def sectors(f,types):
 if not types:return []
 g=transform(tm,shape(f['geometry']));x,y=g.centroid.x,g.centroid.y
 def wedge(a,b):
  if b-a>359.999999:return g
  steps=max(1,math.ceil((b-a)/5));angles=[a+(b-a)*i/steps for i in range(steps+1)]
  return g.intersection(Polygon([(x,y)]+[(x+1500*math.cos(math.radians(t)),y+1500*math.sin(math.radians(t)))for t in angles]+[(x,y)]))
 cuts=[0.]
 for n in range(1,len(types)):
  lo,hi=cuts[-1],360.
  for _ in range(32):
   mid=(lo+hi)/2
   if wedge(0,mid).area<g.area*n/len(types):lo=mid
   else:hi=mid
  cuts.append((lo+hi)/2)
 cuts.append(360.);parts=[]
 for j,k in enumerate(types):
  gg=wedge(cuts[j],cuts[j+1]);xx,yy=ll(gg.centroid.x,gg.centroid.y);assert abs(gg.area/g.area-1/len(types))<1e-6
  parts.append(dict(zone=k,geometry=mapping(transform(ll,gg)),center=[yy,xx]))
 return parts
for f in features:
 p=f['properties'];p['zone_parts']=sectors(f,p['zone_types']);p['confirmed_parts']=sectors(f,p['confirmed_types']);p['default_parts']=sectors(f,[k for k in p['zone_types']if k!='potential'or p['zone_status'][k]!='preliminary_chain'or any(c['walk_min']<=15 for c in p['chains'])])
labels=dict(influence='Туристское использование',potential='Потенциал развития и связи',local='Выраженные практики горожан',conflict='Нагрузка и напряжения',restriction='Ограничения пешей доступности')
summary={k:dict(collections.Counter(f['properties']['zone_status'][k]for f in features))for k in labels}
comparison=[dict(hex_id=f['properties']['hex_id'],old=f['properties']['old_status_v5'],new=f['properties']['zone_status'],local_priority=f['properties']['local_priority'])for f in features]
sens=[]
for q in [65,75,85]:
 for repeats in [1,2,3]:
  ob={i:object_types(o,q,repeats)for i,o in objects.items()}
  for k in ['influence','local','conflict']:
   ids={f['properties']['hex_id']for f in features if any(ob[i][k]for i in f['properties']['object_ids'])};base={f['properties']['hex_id']for f in features if f['properties']['zone_status'][k]=='confirmed'}
   sens.append(dict(percentile=q,min_repeated_tension=repeats,type=labels[k],cells=len(ids),retained=len(ids&base),gained=len(ids-base),lost=len(base-ids),changed_ids=sorted(ids^base)))
new=dict(meta=dict(labels=labels,total_cells=len(features),existing_cells=len(existing),date='10.12.2026',practice_N=len(eligible),tension_N=len(negative_eligible),practice_cut=cuts[75]['practice'],practice_population=len(pop),review_cut=cuts[75]['reviews']),objects=objects,hexes=dict(type='FeatureCollection',features=features),boundary=D['boundary'],water=D['water'],resources=D['resources'],bridge_paths=D['bridge_paths'],chains=D['chains'],summary=summary,cuts=cuts,sensitivity=sens)
(OUT/'data.js').write_text('window.RESIDENT_ZONES='+json.dumps(new,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
def csvout(name,rows):
 if not rows:return
 with (OUT/name).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows([{k:json.dumps(v,ensure_ascii=False)if isinstance(v,(dict,list))else v for k,v in row.items()}for row in rows])
csvout('Объекты_и_доли.csv',[dict(id=i,name=o['name'],**{k:v for k,v in o['resident_v6'].items()if k not in ['evidence','context','interviews']},**o['types_v6'])for i,o in objects.items()])
csvout('Реестр_свидетельств.csv',audit);csvout('Непривязанные_свидетельства.csv',[{k:e.get(k)for k in ['place_id','actor','source','question','kind','quote','note']}for e in unmapped]);csvout('Старая_и_новая_принадлежность.csv',comparison);csvout('Чувствительность.csv',sens)
csvout('Гексагоны.csv',[dict(hex_id=p['hex_id'],in_framework=p['in_framework'],zones=p['zone_types'],statuses=p['zone_status'],local_objects=p['local_object_ids'],conflict_objects=p['conflict_object_ids'],planning_rule=p['planning_rule'],resource_candidate=p['resource_candidate'],heritage_context=p['heritage_context'],water_pct=p.get('water_pct'),rail_m=p.get('rail_m'),zones_pct=p.get('zones_pct'),territories_pct=p.get('territories_pct'),object_ids=p['object_ids'])for p in (f['properties']for f in features)])
csvout('Полная_сетка.csv',[dict(hex_id=hid,in_framework=hid in existing,analysed=hid in target,zones=next((f['properties']['zone_types']for f in features if f['properties']['hex_id']==hid),[]))for hid in grid])
(OUT/'Гексагоны.geojson').write_text(json.dumps(new['hexes'],ensure_ascii=False),encoding='utf-8');(OUT/'Граница.geojson').write_text(json.dumps(D['boundary'],ensure_ascii=False),encoding='utf-8')
assert len(existing)==352
assert hashlib.sha256((OLD/'Граница_туристского_каркаса.geojson').read_bytes()).digest()==hashlib.sha256((OUT/'Граница.geojson').read_bytes()).digest() or load(OUT/'Граница.geojson')==load(OLD/'Граница_туристского_каркаса.geojson')
(OUT/'Проверка.json').write_text(json.dumps(dict(boundary_equal=True,existing_cells=352,equal_area_sectors=True,survey_interviews_not_added=True,denominators=dict(practice=len(eligible),tension=len(negative_eligible)),summary=summary),ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copytree(OLD/'vendor',OUT/'vendor',dirs_exist_ok=True);shutil.copy2(__file__,OUT/'Расчёт.py')
print(json.dumps(dict(summary=summary,cut=cuts,N=len(eligible),local_objects=[o['name']for o in objects.values()if o['types_v6']['local']],tension_objects=[dict(name=o['name'],residents=o['resident_v6']['tension_n'],interference=len(o['resident_v6']['interference_actors']),reviews=o['resident_v6']['review_n'])for o in objects.values()if o['resident_v6']['tension_n']or o['resident_v6']['review_n']],cells=len(features),unmapped=len(unmapped)),ensure_ascii=False))
