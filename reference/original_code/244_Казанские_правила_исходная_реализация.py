import json,csv,sys,sqlite3,copy,shutil,html,zipfile,math
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'work/geo-lib'))
import shapely,numpy as np
from shapely.geometry import shape,mapping,Polygon
from shapely.ops import transform,unary_union
from pyproj import Transformer
OLD=R/'outputs/Казань_диагностика_каркаса';OUT=R/'outputs/Казань_зоны_после_проверки';OUT.mkdir(exist_ok=True)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
D=json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.RESIDENT_ZONES='):-1]);A=load(R/'outputs/Казань_проверка_СМИ/Реестр_мест.json');S={s['id']:s for s in A['sources']};objects=D['objects'];fs=D['hexes']['features'];original=copy.deepcopy(D['boundary']);old_ids={f['properties']['hex_id']for f in fs if f['properties']['in_framework']}
original_geometries={f['properties']['hex_id']:copy.deepcopy(f['geometry'])for f in fs};objects['kazanmall']['name']='ТЦ «КазанМолл» (KazanMall)'
L=load(r'C:\Users\Vlada\Documents\Codex\2026-12-08\files-mentioned-by-the-user-2026\outputs\Карта_локального_слоя_Казани_зоны_2026-12-08\data.json');Q={q['id']:q for q in L['survey_questions']};current={r['actor']for r in Q['sample_groups']['records']if r['group']=='Нынешние'};assert len(current)==67
aliases={sid:pid for pid,o in objects.items()for sid in o.get('source_object_ids',[pid])}
aliases.update({'L1_868484cf08b8':'ekiyat','L1_b7332cc7a450':'library','L1_d395caa4c9f7':'chakchak','L1_e8bf93171e55':'tatderevnya','L1_67eded96fb41':'circus','L1_8004899949a1':'zoo','kazan_mall':'kazanmall','L1_7bf5069d6e6a':'chistopol','L1_3d70b1ca0880':'osm_f57a9135b2628e','L1_84600b7e605b':'osm_fc1a39d3c6eb98','L1_a6996cca1976':'street_amirkhan','L1_dd47752dfe56':'kaban'})
def canon(pid):return aliases.get(pid,pid)
tm=Transformer.from_crs(4326,32639,always_xy=True).transform;ll=Transformer.from_crs(32639,4326,always_xy=True).transform
def gpkggeom(b):return shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])
dbpath=r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg';db=sqlite3.connect(dbpath);db.row_factory=sqlite3.Row
grid=[(r['hex_id'],gpkggeom(r['geom']))for r in db.execute('select hex_id,geom from tourism_hex250_reference')];gridtree=shapely.STRtree([g for _,g in grid]);byhex={f['properties']['hex_id']:f for f in fs}
created=[]
# Only exact named road geometries from the existing transport database are joined.
# No district boundaries, anonymous places, or guessed address points are introduced.
road_names={'L1_f99df9184671':'Хлебозаводская улица','modelnaya':'Модельная улица','L1_e7800561ab21':'улица Николая Ершова','L1_f8fac8edee0a':'Гвардейская улица','kirov_dam':'Кировская дамба','L1_47c8ccfc2bd8':'улица Нариманова','L1_b1fa190608ab':'Техническая улица','L1_42d45e39245a':'улица Столбова'}
for pid,name in road_names.items():
 parts=[gpkggeom(r['geom'])for r in db.execute('select geom from roads_all where name=?',(name,))]
 if not parts:continue
 g=unary_union(parts);hs=[grid[int(i)][0]for i in gridtree.query(g,predicate='intersects')];hs=sorted(set(hs))
 objects[pid]=dict(id=pid,name=name,O=[],K=[],U=[],hexes=hs,precision='Именованная улица/дамба по транспортному слою; участок конкретного переживания не уточнён',geometry_source='Kazan_Transport.gpkg · roads_all · точное совпадение name='+name,geometry=mapping(transform(ll,g)),source_object_ids=[pid],experience_context=[],resident_v6=dict(value_actors=[],protect_actors=[],interviews=[],evidence=[],context=[],review_conflict_ids=[],review_n=0))
 created.append(dict(id=pid,name=name,hexes=hs,geometry_source=objects[pid]['geometry_source']))
 for hid in hs:
  if hid not in byhex:
   gg=next(g for h,g in grid if h==hid)
   p=dict(hex_id=hid,status='resident_named_place',in_framework=False,object_ids=[],resource_ids=[],bridge=None,chains=[],water_pct=None,rail_m=None,zones_pct=None,territories_pct=None,cross_n=None,steps_m=None,walk_stop_min=None,service_availability={k:None for k in ['food','wc','rest','stop']},service_catchment={},readiness='Сервисы для этой добавленной ячейки не рассчитаны',approach_difficulty=None,resource_candidate=False,heritage_context=False,network_break=None)
   f=dict(type='Feature',geometry=mapping(transform(ll,gg)),properties=p);fs.append(f);byhex[hid]=f
  if pid not in byhex[hid]['properties']['object_ids']:byhex[hid]['properties']['object_ids'].append(pid)

for o in objects.values():
 v=o['resident_v6'];v['practice_actors']=[];v['protect_actors']=[];v['new_conflicts']=[];v['media']=[];v['new_context']=[]
 v['evidence']=[e for e in v.get('evidence',[])if e.get('kind')not in ['practice','protect']]
for qid in ['frequent_places','known_places','usual_routes','leisure_places','tourism_protected_places']:
 for r in Q[qid]['records']:
  if r['actor']not in current or not r['answered']or not r['applicable']:continue
  for pl in r['places']:
   pid=canon(pl['id'])
   if pid not in objects or(qid=='tourism_protected_places'and pl['id']=='L1_427970b4afde'):continue
   v=objects[pid]['resident_v6'];kind='protect'if qid=='tourism_protected_places'else'practice';v[kind+'_actors'].append(r['actor']);v['evidence'].append(dict(place_id=pid,actor=r['actor'],source='survey',question=qid,kind=kind,quote=r['text'],note='Прямо названо в ответе нынешнего жителя; повторения одного участника учитываются один раз.'))
# Clause-level additions. Negative feelings, ethnic stereotypes, private memories and
# unspecified broad districts do not become evidence of a conflict of uses.
clauses={
 'yuzhny':[('R067','Неудобно добираться к ТЦ «Южный».','Доступность'),('R071','Область вокруг Южного и сам ТЦ: много надземных переходов, широкая магистраль, место не для человека, а для машин.','Пешеходное использование')],
 'koltso':[('R040','Сложности с посещением санитарных узлов в ТЦ «Кольцо».','Доступ к сервису')],
 'chistopol':[('R071','Улица Чистопольская неприятными запахами.','Качество прогулочной среды')],
 'osm_fc1a39d3c6eb98':[('R054','Район колхозного рынка, улицы Московской — неуютно и шумно.','Шум')],
 'street_amirkhan':[],
 'L1_e7800561ab21':[], 'L1_f8fac8edee0a':[], 'osm_f57a9135b2628e':[],
 'L1_f99df9184671':[], 'L1_47c8ccfc2bd8':[]}
# Author ids are resolved from original place-linked answers instead of guessed.
for pid in ['street_amirkhan']:
 clauses[pid]=[]
for qid in ['avoided_places','negative_places']:
 for r in Q[qid]['records']:
  if r['actor']not in current or not r['answered']or not r['applicable']:continue
  named={canon(p['id'])for p in r['places']};text=r['text']
  for pid in named:
   if pid not in objects:continue
   objects[pid]['resident_v6']['new_context'].append(dict(actor=r['actor'],question=qid,quote=text,kind='urban_context',source='survey'))
   code=None
   if pid in ['L1_e7800561ab21','L1_f8fac8edee0a','osm_f57a9135b2628e']and 'Маркса, Ершова, Гвардейская' in text:code=('Маркса, Ершова, Гвардейская: часто пробки.','Движение')
   if pid=='street_amirkhan'and 'активное движение' in text:code=('На улице Амирхана слишком активное движение и большое количество пробок.','Движение')
   if pid=='L1_f99df9184671'and any(w in text.lower()for w in ['переезд','забор','ограничили доступ']):code=(text,'Повседневный проход перекрыт')
   if pid=='L1_47c8ccfc2bd8'and 'темно вечером' in text:code=('Район улицы Нариманова: темно вечером, пустынно.','Условия вечернего передвижения')
   if code:clauses.setdefault(pid,[]).append((r['actor'],code[0],code[1]))
for pid,items in clauses.items():
 if pid not in objects:continue
 for actor,quote,mechanism in items:
  if actor not in current:continue
  objects[pid]['resident_v6']['new_conflicts'].append(dict(actor=actor,source='survey',kind='interference',quote=quote,mechanism=mechanism,tourism_link=False,note='Смысловая выдержка/пересказ; полный ответ сохранён в разделе городского контекста и реестре проверки.'))

media_cases={
'M01':('Ночной шум мешает проживанию','Исторический случай; работа бара приостанавливалась'),
'M02':('Навязчивые уличные услуги мешают использованию улицы','Зафиксированы жалобы и меры реагирования'),
'M03':('Активная событийная программа против спокойного отдыха','Исторический случай; объявлена смена формата'),
'M05':('Виды и безопасность велопроезда против экранов на дамбе','Зафиксированное обращение; нынешнее решение требует сверки'),
'M06':('Ночной шум и скопления мешают движению','Объявлены меры патрулирования'),
'M07':('Неприятные запахи мешают жителям','Исторические жалобы; нынешнее состояние не установлено'),
'M08':('Реновация против сохранения привычной доступной торговли','Зафиксированные опасения изменения функции'),
'M09':('Изменение озеленения против привычного облика сада','Исторический случай; проект пересмотрен'),
'M10':('Вырубка против сохранения природного места','Зафиксированное нарушение; нынешнее состояние требует сверки'),
'M11':('Рекреационная нагрузка против сохранения природы','Сведения 2023 года уточняются публикацией 2026 года')}
for p in A['places']:
 pid=canon(p['id'])
 if pid not in objects:continue
 v=objects[pid]['resident_v6']
 for sid in p['source_ids']:
  if sid not in {x['id']for x in v['media']}:v['media'].append(S[sid])
  if sid in media_cases:v['new_conflicts'].append(dict(actor=sid,source='media',kind='interference',quote=S[sid]['summary'],mechanism=media_cases[sid][0],date=S[sid]['date'],temporal=media_cases[sid][1],tourism_link=sid=='M02',url=S[sid]['url'],note='Самостоятельный источник; не увеличивает число респондентов. Случай фиксируется в периоде 2022–2026, без утверждения о неизменном нынешнем состоянии.'))
for o in objects.values():
 v=o['resident_v6'];v['practice_actors']=sorted(set(v['practice_actors']));v['practice_n']=len(v['practice_actors']);v['practice_N']=67;v['practice_share']=v['practice_n']/67;v['protect_actors']=sorted(set(v['protect_actors']));v.setdefault('value_actors',[]);v.setdefault('burden_actors',[]);v.setdefault('interference_actors',[]);v.setdefault('tension_actors',[]);v.setdefault('review_conflict_ids',[]);v.setdefault('review_n',0);v['review_N']=None
 v['city_conflict_actors']=sorted({e['actor']for e in v['new_conflicts']if e['source']=='survey'});v['tension_actors']=sorted(set(v['burden_actors']+v['interference_actors']));v['tension_n']=len(v['tension_actors']);v['tension_N']=67;v['tension_share']=v['tension_n']/67
 o['types_v6']=dict(influence=any(o.get(k)for k in ['O','K','U']),local=bool(v['practice_n']or v['value_actors']or v['protect_actors']),conflict=bool(v['tension_n']or v['review_n']or v['new_conflicts']))
 o['preservation_request']=bool(v['protect_actors']or v['value_actors']);o.setdefault('experience_context',[])

comparison=[]
for f in fs:
 p=f['properties'];before=p.get('zone_status',{}).copy();obs=[objects[i]for i in p['object_ids']];p['zone_status']={k:'none'for k in ['influence','potential','local','conflict','restriction']}
 for k in ['influence','local','conflict']:
  if any(o['types_v6'][k]for o in obs):p['zone_status'][k]='confirmed'
 p['potential_role']=[];p['connector_role']=bool(p['in_framework']and p.get('status')=='connector')
 if p['connector_role']:p['potential_role'].append('Расчётный связующий участок исходного каркаса; фактическое туристское использование отдельно не установлено')
 short_resource=[i for i in p['resource_ids']if isinstance(D['resources'][i].get('frame_min'),(float,int))and D['resources'][i]['frame_min']<=15]
 if not p['in_framework']:
  if short_resource:p['potential_role'].append('Документированный ресурс и расчётная пешая связь с исходным каркасом до 15 минут')
  if p.get('bridge')and p['bridge']['valid']:p['potential_role'].append('Короткая расчётная связь между участками каркаса до 10 минут')
  if any(c['walk_min']<=15 for c in p['chains']):p['potential_role'].append('Внешняя связующая цепочка: полное время до 15 минут')
 if p['potential_role']:p['zone_status']['potential']='confirmed'
 p['restriction_basis']=[]
 # A whole water cell is a geometric condition, not a 50%-coverage planning threshold.
 if isinstance(p.get('water_pct'),(int,float))and p['water_pct']>=99.999 and not(p.get('bridge_n')or 0):p['restriction_basis'].append('Ячейка целиком в акватории по исходному слою: новая непрерывная сухопутная прогулочная связь требует отдельного решения. Наличие перехода проверяется на месте.')
 if 'lokomotiv'in p['object_ids']:p['restriction_basis'].append('Купание: опубликовано сезонное санитарное ограничение от 05.08.2026 (M21). Текущий режим нужно обновить; прогулки и строительство этой записью не запрещены.')
 if p['restriction_basis']:p['zone_status']['restriction']='confirmed'
 p['local_priority']=any(o['preservation_request']for o in obs)
 p['planning_rule']='Есть прямой запрос сохранить место. В этом проекте приоритет — сохранение названных качеств; новые туристские аттракторы не предлагаются до проверки последствий и обсуждения с пользователями.'if p['local_priority']else'Сохранять названные повседневные практики. Возможность туристского решения проверять по помехам, сервисам и режиму; частое использование само по себе не означает запрета.'
 p['zone_types']=[k for k,s in p['zone_status'].items()if s=='confirmed'];p['confirmed_types']=p['zone_types'].copy();p['preliminary_types']=[];p['signal_types']=[]
 p['local_object_ids']=[o['id']for o in obs if o['types_v6']['local']];p['conflict_object_ids']=[o['id']for o in obs if o['types_v6']['conflict']]
 practice=set().union(*(set(o['resident_v6']['practice_actors'])for o in obs))if obs else set();pressure=set().union(*(set(o['resident_v6']['tension_actors'])for o in obs))if obs else set();city=set().union(*(set(o['resident_v6']['city_conflict_actors'])for o in obs))if obs else set()
 p['resident_hex']=dict(practice_n=len(practice),practice_actors=sorted(practice),practice_share=len(practice)/67,pressure_n=len(pressure),pressure_actors=sorted(pressure),pressure_share=len(pressure)/67,city_n=len(city),city_actors=sorted(city),city_share=len(city)/67)
 p['thresholds']=dict(evidence_presence_min=1,survey_den=67,short_connection_min=10,resource_connection_min=15)
 p['diagnostic_advantages']=[label for k,label in [('food','В реестре найдено питание до 10 минут'),('wc','В реестре найден туалет с открытым доступом до 10 минут'),('rest','В реестре найдено место отдыха до 10 минут'),('stop','Остановка доступна до 10 минут')]if p.get('service_availability',{}).get(k)is True]
 p['diagnostic_needs']=[label for k,label in [('food','Проверить обеспечение питанием'),('wc','Проверить обеспечение открытым туалетом'),('rest','Проверить места отдыха'),('stop','Проверить связь с остановкой')]if p.get('service_availability',{}).get(k)is False]
 if p.get('network_break'):p['diagnostic_needs'].append('Путь не найден в графе: проверить полноту данных и реальную связность; это не автоматический запрет')
 p['inclusion_conditions']=['Подтвердить реальный непрерывный и безопасный пеший проход до существующего каркаса','Проверить входы, часы посещения и доступность для разных пользователей','Обеспечить питание, открытый туалет, место отдыха и остановку в принятом 10-минутном пешем охвате','Проверить актуальные ограничения именно предлагаемого действия','Проверить влияние решения на названные практики и запросы сохранить место; устранить выявленные помехи','После проверки отдельно обосновать изменение границы; зелёная заливка её не расширяет']if p['potential_role']else[]
 comparison.append(dict(hex_id=p['hex_id'],in_framework=p['in_framework'],before=before,after=p['zone_status']))

src=(R/'work/rezone_residents.py').read_text(encoding='utf-8');exec(src[src.index('def sectors('):src.index("for f in features:\n p=f['properties'];p['zone_parts']")])
for f in fs:
 p=f['properties'];p['zone_parts']=sectors(f,p['zone_types']);p['confirmed_parts']=p['zone_parts'];p['default_parts']=p['zone_parts']
labels=dict(influence='Туристское использование и восприятие',potential='Зона потенциала',local='Значимые места горожан',conflict='Конфликты и помехи',restriction='Зона ограничений')
D['meta'].update(labels=labels,total_cells=len(fs),practice_cut=1/67,version='Зоны после проверки опроса и СМИ',evidence_period='СМИ 2022–2026; даты каждого случая приведены в карточках');D['counts']={k:dict(core=sum(k in f['properties']['zone_types']for f in fs if f['properties']['in_framework']),all=sum(k in f['properties']['zone_types']for f in fs))for k in labels}
D['coverage']=dict(total=352,after=sum(bool(f['properties']['zone_types'])for f in fs if f['properties']['in_framework']));D['media_sources']=S
unmapped=[p for p in A['places']if canon(p['id'])not in objects];D['unmapped_places']=[dict(id=p['id'],name=p['name'],note=p['interpretation'],source_ids=p['source_ids'])for p in unmapped]
def csvout(name,rows):
 if not rows:return
 with (OUT/name).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows([{k:json.dumps(v,ensure_ascii=False)if isinstance(v,(dict,list))else v for k,v in row.items()}for row in rows])
csvout('Гексагоны.csv',[dict(hex_id=p['hex_id'],in_framework=p['in_framework'],zones=p['zone_types'],practice_n=p['resident_hex']['practice_n'],practice_N=67,practice_share=p['resident_hex']['practice_share'],pressure_n=p['resident_hex']['pressure_n'],pressure_share=p['resident_hex']['pressure_share'],city_n=p['resident_hex']['city_n'],city_share=p['resident_hex']['city_share'],object_ids=p['object_ids'],potential=p['potential_role'],restrictions=p['restriction_basis'],conditions=p['inclusion_conditions'])for p in(f['properties']for f in fs)])
csvout('Объекты_и_доли.csv',[dict(id=i,name=o['name'],practice=o['resident_v6']['practice_n'],practice_N=67,practice_share=o['resident_v6']['practice_share'],tourist_pressure=o['resident_v6']['tension_n'],city_conflict=len(o['resident_v6']['city_conflict_actors']),protection_requests=len(o['resident_v6']['protect_actors']),media=[s['id']for s in o['resident_v6']['media']],zones=o['types_v6'])for i,o in objects.items()])
csvout('Изменения_зон.csv',comparison);csvout('Восстановленные_геометрии.csv',created);csvout('Места_без_точной_привязки.csv',[dict(id=p['id'],name=p['name'],reason=p['interpretation'])for p in unmapped])
(OUT/'data.js').write_text('window.RESIDENT_ZONES='+json.dumps(D,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8');(OUT/'Гексагоны.geojson').write_text(json.dumps(D['hexes'],ensure_ascii=False),encoding='utf-8');(OUT/'Граница.geojson').write_text(json.dumps(D['boundary'],ensure_ascii=False),encoding='utf-8')
for name in ['index.html','app.js','style.css']:shutil.copy2(OLD/name,OUT/name)
shutil.copytree(OLD/'vendor',OUT/'vendor',dirs_exist_ok=True);shutil.copytree(R/'outputs/Казань_проверка_СМИ',OUT/'Проверка_СМИ',dirs_exist_ok=True)
index=(OUT/'index.html').read_text(encoding='utf-8').replace('Казань · диагностика всего каркаса','Казань · зоны после проверки').replace('Диагностика всего существующего каркаса · 10.12.2026','Практики горожан, туристское использование и условия изменений · 10.12.2026')
start=index.index('<p class="note"><b>294');end=index.index('</p>',start)+4
index=index[:start]+'<p class="note">Граница исходного каркаса сохранена: 352 ячейки. Числа в легенде — видимые ячейки; зоны могут пересекаться.</p>'+index[end:]
index=index.replace('id="outside" type="checkbox"','id="outside" type="checkbox" checked').replace('Все основания и короткие внешние связи','Зоны по новым правилам').replace('Все назначенные зоны','Зоны по новым правилам').replace('Также все цепочки потенциала','Зоны по новым правилам')
index=index.replace('<option value="main">Зоны по новым правилам</option><option value="all">Зоны по новым правилам</option>','').replace('Охра — зафиксированное местное использование или значимость; приоритет сохранения в этом проекте; действующий туризм не запрещается.','Охра — зарегистрированные практики и значимость. Прямая просьба сохранить место показана отдельно в карточке.').replace('<a href="Чувствительность.csv">Проверка порогов</a>','<a href="Проверка_СМИ/Проверка_СМИ.html" target="_blank">Реестр проверки СМИ</a><a href="Места_без_точной_привязки.csv">Места без точной привязки</a>')
index=index.replace('Пять признаков территории','Зоны')
index=index.replace('Равные сектора обозначают принадлежность, а не долю явления.','Равные сектора обозначают принадлежность, а не долю явления. Красный цвет включает датированные случаи 2022–2026; механизм и изменения ситуации указаны в карточке.')
(OUT/'index.html').write_text(index,encoding='utf-8')
app=(OUT/'app.js').read_text(encoding='utf-8')
a=app.index('function objectCard(');b=app.index('function quote(',a)
app=app[:a]+'''function objectCard(o,opened){const v=o.resident_v6;return `<details ${opened?'open':''}><summary>${esc(o.name)}</summary><p class="note">${esc(o.precision)}. Одно свидетельство не считается несколькими ответами при отображении в соседних ячейках.</p><table><tr><th>Практики нынешних жителей</th><td>${frac(v.practice_n,67)}</td></tr><tr><th>Просьба сохранить место</th><td>${v.protect_actors.length} анкет; прямые ценностные свидетельства: ${v.value_actors.length}</td></tr><tr><th>Избыточное туристское присутствие / теснота, опрос</th><td>${frac(v.tension_n,67)}</td></tr><tr><th>Другие конкретные помехи, опрос</th><td>${frac(v.city_conflict_actors.length,67)}</td></tr><tr><th>Теснота в отобранных отзывах</th><td>${v.review_n}; доля неизвестна</td></tr><tr><th>Туристские источники</th><td>Официальные программы: ${o.O?.length??'неизвестно'}; коммерческие: ${o.K?.length??'неизвестно'}; отзывы: ${o.U?.length??'неизвестно'}</td></tr></table><p class="note">Доли относятся к 67 участникам опроса, а не ко всем жителям или пользователям места. Один ответ — зарегистрированный случай; повторяемость показана числом и долей. СМИ не добавляются к числу респондентов.</p><details><summary>Практики и просьбы сохранить: исходные ответы</summary>${v.evidence.filter(e=>['practice','protect','value'].includes(e.kind)).map(quote).join('')||'<p>Привязанных ответов нет.</p>'}</details><details><summary>Конкретные помехи: источники и механизм</summary>${v.evidence.filter(e=>['burden','interference','visitor_interference'].includes(e.kind)).map(quote).join('')}${v.new_conflicts.map(e=>'<p><b>'+esc(e.mechanism)+'</b> · '+esc(e.date||e.actor)+'</p><p>'+esc(e.quote)+'</p><p class="note">'+esc(e.temporal||'Восприятие участника опроса')+'; '+(e.tourism_link?'есть связь с туристским использованием':'связь именно с туристами не установлена')+'. '+esc(e.note||'')+'</p>'+(e.url?'<a href="'+esc(e.url)+'" target="_blank" rel="noopener">Публикация</a>':'')).join('')}</details><details><summary>Проверка СМИ: все прочитанные материалы</summary>${v.media.map(s=>'<p><a href="'+esc(s.url)+'" target="_blank" rel="noopener">'+esc(s.publisher+' · '+s.date+' · '+s.title)+'</a></p><p>'+esc(s.summary)+'</p>').join('')||'<p>Прочитанного подходящего материала в реестре нет. Это не опровергает данные опроса.</p>'}</details><details><summary>Другие оценки и полный контекст ответов</summary>${v.new_context.map(quote).join('')||'<p>Нет дополнительных фрагментов.</p>'}<p class="note">Неприятная эмоция или оценка облика сама по себе не назначает конфликт. Мотивы других мест из того же ответа не переносятся на этот объект.</p></details></details>`;}
''' +app[b:]
app=app.replace("const kinds={", "const kinds={")
app=app.replace("esc(e.question):''", "esc(({frequent_places:'Частые посещения',known_places:'Хорошо знакомые и часто используемые места',usual_routes:'Привычные маршруты',leisure_places:'Досуг',tourism_protected_places:'Что лучше не делать популярнее',tourism_locations:'Где туристов слишком много',avoided_places:'Избегаемые места',negative_places:'Неприятные впечатления'})[e.question]||'Исходный вопрос'):''")
app=app.replace("if(p.resource_candidate&&p.local_priority)","if(p.potential_role.length&&p.local_priority)").replace('в этой версии приоритет местных практик исключает предложение нового туристского освоения. Исходный потенциал сохранён в данных.','есть прямой запрос сохранить место. Ресурсный потенциал остаётся диагностическим признаком; он не разрешает увеличение нагрузки.')
needle="h+='<h3>Преимущества по используемым данным</h3>'"
addition="""h+='<h3>Опрос: уникальные участники в ячейке</h3><p>Практики: '+frac(p.resident_hex.practice_n,67)+'.<br>Туристское присутствие / теснота: '+frac(p.resident_hex.pressure_n,67)+'.<br>Другие конкретные помехи: '+frac(p.resident_hex.city_n,67)+'.</p><p class="note">Участник учтён один раз по каждому признаку, даже если назвал несколько мест ячейки.</p>';if(p.restriction_basis.length)h+='<h3>Что именно ограничено</h3>'+p.restriction_basis.map(x=>'<p>'+esc(x)+'</p>').join('');if(p.inclusion_conditions.length)h+='<h3>Условия включения потенциала в каркас</h3><ol>'+p.inclusion_conditions.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ol>';"""
app=app.replace(needle,addition+needle)
app=app.replace('Охранный статус не означает запрета посещения. Вода ограничивает непрерывную сухопутную связь; отсутствие пути в графе требует проверки полноты сети.','Охранный статус не означает запрета посещения. Само пересечение акватории, охранного контура или отсутствие пути в графе не назначает ограничение строительства. Конкретное действие и основание приведены выше.')
(OUT/'app.js').write_text(app,encoding='utf-8')

# Keep qualitative visitor experience visible, and make unlocated survey records searchable.
app=app.replace("${esc(e.source||'интервью')}","${esc(({survey:'Опрос',review:'Отзыв',media:'СМИ'})[e.source]||'Интервью')}")
app=app.replace("s.toLowerCase().replaceAll('ё','е')", "s.toLowerCase().replaceAll('ё','е').replace(/[^а-яa-z0-9]/g,'')")
app='\n'.join(line for line in app.splitlines()if "if($('signals').checked"not in line)
experience='''<details><summary>Отзывы: другие проблемы и положительные качества</summary>${o.experience_context.map(e=>'<p class="note">'+esc(e.polarity==='negative'?'Описанная проблема':'Положительное качество')+'</p><blockquote>'+esc(e.quote)+'</blockquote><a href="'+esc(e.url)+'" target="_blank" rel="noopener">Исходный отзыв</a>').join('')||'<p>Отобранных оценочных фрагментов нет.</p>'}<p class="note">Корпус оценочных фрагментов неполон; частота этих оценок среди всех отзывов неизвестна.</p></details>'''
app=app.replace('<details><summary>Другие оценки и полный контекст ответов</summary>',experience+'<details><summary>Другие оценки и полный контекст ответов</summary>')
app=app.replace("$('results').querySelectorAll('[data-object]')", "$('results').innerHTML+=D.unmapped_places.filter(p=>norm(p.name).includes(q)).slice(0,4).map(p=>'<button data-unlocated=\"'+esc(p.id)+'\">'+esc(p.name)+' · без точной привязки</button>').join('');$('results').querySelectorAll('[data-unlocated]').forEach(b=>b.onclick=()=>{const p=D.unmapped_places.find(x=>x.id===b.dataset.unlocated);$('detail').hidden=false;select.clearLayers();$('detailBody').innerHTML='<h2>'+esc(p.name)+'</h2><p>Запись сохранена в анализе, но точная пространственная привязка не установлена. Заливка произвольных ячеек не назначена.</p><p>'+esc(p.note)+'</p><a href=\"Проверка_СМИ/Проверка_СМИ.html\" target=\"_blank\">Исходные ответы и проверка СМИ</a>';});$('results').querySelectorAll('[data-object]')")
(OUT/'app.js').write_text(app,encoding='utf-8')

rules=[
('Туристское использование и восприятие','Есть хотя бы одно включение места в официальный/коммерческий маршрут или одно упоминание в туристском отзыве.','Фиксирует присутствие в корпусе, а не интенсивность фактического потока.'),
('Значимые места горожан','Хотя бы один нынешний житель называет место в частых посещениях, привычных маршрутах или досуге; либо есть прямое свидетельство ценности или просьба сберечь.','Один участник — один случай; число и процент из 67 показываются отдельно. Частое использование не равно запрету туристских решений.'),
('Конфликты и помехи','Есть конкретная помеха использованию места или противоречие функций в опросе, отобранном отзыве или прочитанной публикации.','Отдельно указаны механизм, источник, связь с туризмом и дата. Цвет включает исторические случаи 2022–2026, не объявляет их неизменным сегодняшним состоянием.'),
('Зона потенциала','Есть расчётный связующий участок исходного каркаса; либо внешний культурный ресурс с пешей связью до 15 минут; либо короткая связь между участками до 10 минут/цепочка до 15 минут.','Это кандидат для проверки и улучшения, а не уже готовое расширение. 10–15 минут — авторский рабочий масштаб пешей связи, не научно установленный универсальный порог.'),
('Зона ограничений','Есть опубликованное ограничение конкретного занятия с датой; либо ячейка целиком в акватории без зарегистрированного моста — условие для новой сухопутной связи.','Для пляжа речь только о купании в указанный период. Не найденный путь в графе и охранный контур сами по себе эту зону не назначают.')]
def table(headers,rows):return '<table><tr>'+''.join('<th>'+html.escape(str(x))+'</th>'for x in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>'for x in row)+'</tr>'for row in rows)+'</table>'
counts=table(['Зона','В исходном каркасе','Во всём показанном наборе'],[(labels[k],v['core'],v['all'])for k,v in D['counts'].items()])
doc='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Новые правила зон · Казань</title><style>body{max-width:1180px;margin:40px auto;padding:0 24px;font:17px/1.6 system-ui;color:#273c44;background:#f6f3eb}table{border-collapse:collapse;width:100%;background:#fff;font-size:15px}th,td{padding:16px;text-align:left;vertical-align:top;border-bottom:1px solid #ddd}th{background:#e5e9e1}a{color:#28696a}h1{font-size:38px;line-height:1.2}h2{margin-top:38px}.note{padding:20px;background:#eee3ca}li{margin:10px 0}</style><h1>Пять зон: правила после проверки опроса и СМИ</h1><p>Апробация метода пространственной диагностики туристского каркаса Казани с учётом пространственных практик горожан · 10.12.2026.</p><p><a href="index.html">Открыть карту</a> · <a href="Проверка_СМИ/Проверка_СМИ.html">Реестр проверки СМИ</a></p><p class="note"><b>Единое основание — наличие проверенного свидетельства, а не заранее выбранная доля территории.</b> Одно свидетельство фиксирует случай; частота и процент показывают повторяемость. Карта не называет единичный случай массовым и не устанавливает населению репрезентативные доли.</p><h2>Правила для презентации</h2>RULES<h2>Как обосновано сравнение</h2><p>Порог наличия одинаков: минимум одно смыслово и пространственно привязанное свидетельство. Это операционное правило регистрации в данной апробации, не статистический порог массовости. Для практик и помех опроса показываются уникальные нынешние жители из 67; одинаковые участники в нескольких объектах одной ячейки не суммируются. Интервью, отзывы и СМИ с анкетами не складываются.</p><p>Частоты разных корпусов не усредняются в общий индекс: программы, отзывы и опрос собирались по-разному. Доли жителей не являются долями всех пользователей места. Равный сектор означает наличие признака, а не равную силу явлений.</p><h2>Почему изменились назначения</h2><p>Убран порог двух человек только для практик. Исправлены несовпадения названий: KazanMall, Чистопольская, Карла Маркса, Московская, Амирхана. Для нескольких названных улиц восстановлены геометрии из существующей транспортной базы. Широкие районы, неопределённые названия и частные воспоминания не превращены в точечные объекты.</p><p>Негативные ответы прочитаны по смыслу: темнота и затруднённый проход отличаются от нелюбимого архитектурного облика. Не приписывается криминальность району на основании стереотипа или субъективной оценки людей. СМИ могут дать дополнительный самостоятельный случай, но не новую анкету.</p><p>Красный цвет означает зарегистрированный случай в периоде источников 2022–2026. Смена формата мероприятий или пересмотр проекта указаны в карточках. Для решения сегодня исторические случаи требуют актуализации; карта не является картой всех действующих нарушений.</p><h2>Когда потенциал можно включить в туристский каркас</h2><ol><li>Проверен реальный непрерывный и безопасный пеший проход к существующему каркасу.</li><li>Установлены доступные входы, режим посещения и условия для разных пользователей.</li><li>Проверены питание, открытый туалет, отдых и остановка в принятом 10-минутном пешем охвате; выявленные дефициты устранены либо обеспечены проектом.</li><li>Проверен актуальный режим конкретного действия и точные границы его ограничений.</li><li>Сопоставлены предлагаемые изменения с названными практиками и просьбами сохранить место; выявленные помехи устранены, чувствительные решения обсуждены с пользователями.</li><li>Отдельно обосновано изменение границы. До этого кандидат остаётся вне исходного каркаса.</li></ol><p>В исходных данных нет полной проверки входов, вместимости и согласованности с местными практиками. Поэтому зелёные участки показывают кандидатов, а не обещание готовности. Неизвестный доступ к туалету не трактуется как отсутствие туалета.</p><h2>Что именно означает ограничение</h2><p>Ограничение всегда связано с действием: купание, проход, шумное мероприятие или строительство. Сезонная санитарная информация о пляже не запрещает прогулки. Охранная территория сама по себе не равна запрету посещения или строительства. Неформальная просьба сберечь место отражается в локальном приоритете, а не выдаётся за юридический запрет.</p><h2>Результат пересчёта</h2>COUNTS<p>Суммы больше числа ячеек из-за пересечений зон. Не стремились к равным площадям цветов. Внешние кандидаты не меняют границу исходного каркаса: 352 ячейки, 19,052589446 км².</p><h2>Пространственная точность и оставшиеся вопросы</h2><p>Новые линии взяты по точному названию из Kazan_Transport.gpkg, слой roads_all. Цвет на них означает упоминание именованного места; конкретная точка переживания или события может быть не известна. Свидетельство не считается отдельным наблюдением в каждом пересечённом гексагоне. Для добавленных ячеек сервисы не рассчитывались заново: неизвестные значения сохранены.</p><p>Голубые озёра и неоднозначный «Эрмитаж», обобщённые деревянные улицы и широкие районы сохранены в реестре без выдуманной привязки. Зелёная заливка за пределами расчётной близости убрана: наличие ресурса вдали само по себе не означает потенциала связности именно этого каркаса.</p><p><a href="Гексагоны.csv">Показатели ячеек</a> · <a href="Объекты_и_доли.csv">Места и доли</a> · <a href="Изменения_зон.csv">Сравнение с предыдущей версией</a> · <a href="Восстановленные_геометрии.csv">Восстановленные геометрии</a> · <a href="Места_без_точной_привязки.csv">Непривязанные записи</a></p></html>'''
doc=doc.replace('RULES',table(['Зона','Включаем, если…','Как понимать'],rules)).replace('COUNTS',counts);(OUT/'Методика.html').write_text(doc,encoding='utf-8');(OUT/'Правила_для_презентации.txt').write_text('\n\n'.join(n+': '+rule+' '+note for n,rule,note in rules),encoding='utf-8')
assert D['boundary']==original;assert old_ids=={f['properties']['hex_id']for f in fs if f['properties']['in_framework']};assert len(old_ids)==352
assert all(byhex[hid]['geometry']==geom for hid,geom in original_geometries.items())
for f in fs:
 p=f['properties'];assert len(p['zone_parts'])==len(p['zone_types'])
 if not p['zone_parts']:continue
 g=transform(tm,shape(f['geometry']));parts=[transform(tm,shape(x['geometry']))for x in p['zone_parts']];assert abs(unary_union(parts).symmetric_difference(g).area)<.02;assert all(abs(gg.area-g.area/len(parts))<.02 for gg in parts)
assert objects['kazanmall']['resident_v6']['protect_actors']==['R057'];assert objects['bulak']['resident_v6']['practice_n']==2
assert objects['yuzhny']['types_v6']['conflict'];assert objects['moscow_market']['types_v6']['conflict'];assert all(o['types_v6']['local']==bool(o['resident_v6']['practice_n']or o['resident_v6']['value_actors']or o['resident_v6']['protect_actors'])for o in objects.values())
checks=dict(boundary_preserved=True,grid_identifiers_preserved=True,equal_area_sectors=True,unique_people_per_hex=True,no_dotted_signal_contours=True,counts=D['counts'],coverage=D['coverage'],restored_geometries=created,unmapped_records=len(unmapped),fixed_kazanmall_protection=True)
(OUT/'Проверка.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8');shutil.copy2(__file__,OUT/'Расчёт_и_публикация.py')
standalone=index.replace('<link rel="stylesheet" href="vendor/leaflet.css">','<style>'+(OUT/'vendor/leaflet.css').read_text(encoding='utf-8')+'</style>').replace('<link rel="stylesheet" href="style.css">','<style>'+(OUT/'style.css').read_text(encoding='utf-8')+'</style>')
for n in ['vendor/leaflet.js','data.js','app.js']:standalone=standalone.replace('<script src="'+n+'"></script>','<script>'+(OUT/n).read_text(encoding='utf-8').replace('</script','<\\/script')+'</script>')
(OUT/'Карта_зон_Казани.html').write_text(standalone,encoding='utf-8')
with zipfile.ZipFile(R/'outputs/Казань_зоны_после_проверки.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in OUT.rglob('*'):
  if f.is_file():z.write(f,Path(OUT.name)/f.relative_to(OUT))
print(json.dumps(dict(counts=D['counts'],coverage=D['coverage'],new_geometries=len(created),unmapped=len(unmapped)),ensure_ascii=False))
