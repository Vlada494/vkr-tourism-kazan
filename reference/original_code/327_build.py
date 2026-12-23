import sys,pathlib,json,collections,hashlib,shutil,csv,sqlite3,re,warnings
warnings.filterwarnings('ignore',category=DeprecationWarning)
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
import shapely
from shapely.geometry import shape,mapping,box,Point
from shapely.ops import transform,unary_union
from pyproj import Transformer

R=pathlib.Path.cwd();O=R/'outputs/Карта_задач_развития_каркаса_2026-12-11';O.mkdir(exist_ok=True)
SRC=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки')
CMP=R/'outputs/Сравнительный_анализ_каркаса_2026-12-10'
D=json.loads((SRC/'data.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
OBJ=json.loads((CMP/'Места_и_свидетельства.json').read_text(encoding='utf-8'))
RES=json.loads((CMP/'Внешние_ресурсы_с_проверкой_качества.json').read_text(encoding='utf-8'))
AN=json.loads((CMP/'Расчёты_сравнения.json').read_text(encoding='utf-8'))
assert hashlib.sha256((SRC/'data.js').read_bytes()).hexdigest()==AN['meta']['sha256']
F={f['properties']['hex_id']:f for f in D['hexes']['features']};P={h:f['properties']for h,f in F.items()}
T=Transformer.from_crs(4326,32639,always_xy=True).transform;Ti=Transformer.from_crs(32639,4326,always_xy=True).transform
HG={h:transform(T,shape(f['geometry']))for h,f in F.items()}
LABEL={'preserve':'Сохранить существующее использование','conflict':'Уточнить и устранить помеху','connect':'Проверить внешнее подключение'}
COLOR={'preserve':'#328568','conflict':'#B8524B','connect':'#386EC1'}
TASKS=[];GEOM={};ROUTE={}
def add(t,geom):
 t['category_label']=LABEL[t['category']];t['color']=COLOR[t['category']]
 t['scope']='Исходные контекстные гексагоны 250 м; не граница участка и не точная локализация опыта.'
 t['basis_date']='База 10.12.2026; источники помех 2022–2026. Состояние перед вмешательством требует обновления.'
 t['point']=mapping(transform(Ti,geom.representative_point()))['coordinates'];GEOM[t['id']]=geom;TASKS.append(t)
def ctx(hs):return unary_union([HG[h]for h in hs])
def svc_actions(ps,prefix='На участке'):
 a=[]
 for k,title in [('rest','место короткого отдыха'),('wc','туалет с открытым доступом'),('stop','доступный подход от остановки'),('food','доступное питание на маршруте')]:
  vals=[p.get('service_availability',{}).get(k)for p in ps]
  if False in vals:
   wording={'rest':'После проверки существующих мест предусмотреть место короткого отдыха на публичном подходе.','wc':'Проверить разрыв доступа к открытому туалету; сначала рассмотреть существующий сервис с подтверждённым режимом.','stop':'Проверить путь от действующих остановок и непрерывность подхода; не назначать новую остановку без проверки необходимости.','food':'Проверить доступное питание на маршруте вне чувствительной или жилой территории; наличие нового кафе у самого объекта не предполагается.'}
   a.append(f'{prefix}: '+('в этой ячейке'if len(ps)==1 else'в одной или нескольких контекстных ячейках')+f' модель не нашла {title} в принятом охвате. '+wording[k])
  elif None in vals:
   a.append(f'{prefix}: подтвердить {title}, поскольку данные о доступности неполны; неизвестность не означает отсутствия.')
 return a
def sources(o):
 rr=D['objects'][o['id']]['resident_v6'];out=[]
 for e in rr.get('new_conflicts',[]):
  out.append({k:e.get(k)for k in ['actor','source','mechanism','quote','date','url','tourism_link','note']})
 for e in D['objects'][o['id']].get('review_conflict_evidence',[]):
  out.append(dict(actor=e.get('review_id'),source='review',mechanism=e.get('aspect_label'),quote=e.get('basis'),date=None,url=e.get('url'),note=e.get('review_note')or e.get('geo_scope')))
 return out
def proof(o):
 return dict(practice_n=o['practice_n'],practice_N=67,practice_actors=o['practice_actors'],burden_n=o['burden_n'],burden_actors=o['burden_actors'],mechanisms=o['mechanisms'],precision=o['precision'],geometry_source=o['geometry_source'],
  survey_examples=o['evidence']['evidence'][:12],sources=sources(o),services=o['services'])

presets={
 'gorky':['Составить схему существующих прогулочных проходов парка Горького и сохранить их непрерывность при размещении новых входов и ожидания.','Сверить новые занятия с местами спокойного отдыха; спокойствие описано отдельным интервью, а не всеми посетителями.'],
 'gorkomet':['Сохранить непрерывные повседневные прогулочные связи Горкинско-Ометьевского леса.','Для нового элемента показать занимаемую площадь и обход; входы и очереди не должны автоматически занимать существующий проход.'],
 'library':['Согласовать экскурсионное посещение Национальной библиотеки с основной работой библиотеки и доступом обычных читателей.','На плане выделить места сбора группы отдельно от основного входа и прохода.'],
 'uram':['Сохранить возможность спортивных занятий в Ураме.','Новые места ожидания и сбора групп размещать после сверки со спортивными траекториями и сквозной набережной; сами траектории пока не оцифрованы.'],
 'arsk_cemetery':['Сохранить спокойный мемориальный характер посещения Арского кладбища.','Уточнить разрешённые входы и дорожки к местам показа; места ожидания и обслуживания рассматривать на подходах, не на захоронениях.'],
 'krylya':['Сохранить повседневный доступ к парку «Крылья Советов» при возможном уточнении туристской границы.','Исходная карточка находится снаружи каркаса, но уже имеет туристский признак: сначала согласовать географию и существующее посещение.'],
}
for n,o in enumerate(sorted([o for o in OBJ.values()if o['types']['local']and not o['types']['conflict']],key=lambda o:o['name']),1):
 name=o['name'];acts=presets.get(o['id'])
 if acts is None:
  if 'Метро'in name or'метро'in name or'Станция'in name:acts=['Сохранить повседневный проход к входам '+name+' и пути пересадки.','Место сбора экскурсионной группы показать отдельно от пассажирского транзита; сверить точные входы и часы доступа.']
  elif any(w in name.lower()for w in ['рынок','тц ','трк ','корстон']):acts=['Зафиксировать обычный доступ к торговле и услугам '+name+'.','Новую туристскую функцию и ожидание проверить по отношению к действующим входам и повседневным покупкам.']
  elif any(w in name.lower()for w in ['улица','проспект','дамба','мост']):acts=['Зафиксировать и сохранить сквозной пешеходный проход по участку «'+name+'».','На подробном плане проверить, где новые остановки групп и объекты занимают проход; названные жителями точные траектории неизвестны.']
  elif any(w in name.lower()for w in ['парк','сад','лес','бульвар','роща','площадь']):acts=['Зафиксировать существующие прогулочные пути и места повседневного использования «'+name+'».','Проверить совместимость новой функции с этими занятиями; сохранить независимый проход через территорию при изменении планировки.']
  else:acts=['Зафиксировать существующие посещения и доступ к месту «'+name+'».','Для нового туристского предложения показать изменения входов, ожидания и режима, сохраняя возможность обычного посещения.']
 acts=acts+svc_actions([P[h]for h in o['hex_ids']],name)
 add(dict(id=f'S{n:02}',category='preserve',subtype='named_place',source_id=o['id'],name=name,cohort=o['cohort'],hex_ids=o['hex_ids'],actions=acts,
   decision='Сохранение существующего использования при проверке совместимости новых функций.',verification='Схема действующих проходов, входов и занятий; сопоставление с новым элементом. Отсутствие зафиксированной помехи не доказывает бесконфликтность.',
   evidence=proof(o),rule_ids=['D01'],condition='Местное использование подтверждено хотя бы одним нынешним участником. Это не запрет туристского решения и не оценка всех пользователей.'),ctx(o['hex_ids']))

conf_actions={
 'baumana':['Выделить на подробной схеме Баумана сквозной проход, места сбора групп и размещения уличных услуг.','Локализовать часы и участки скоплений наблюдением; до переноса потока на Профсоюзную проверить принимающий участок.','Отдельно проверить источник и режим ночного шума, а не считать все помехи следствием числа туристов.'],
 'blacklake':['Составить пространственно-временную схему событий на Чёрном озере и спокойного отдыха.','Сохранить свободный прогулочный путь и спокойные участки во время событий; проверить актуальность помехи из M03.'],
 'profsoyuznaya':['На плане Профсоюзной раздельно показать свободный проход, автобусную высадку и площадку сбора группы.','Проверить ночные скопления и шум по конкретным источникам и часам; дневное освобождение автомобильной полосы не считается устранением ночной помехи.'],
 'moscow_market':['Проверить, сохранилась ли привычная доступная торговля Московского рынка после изменений.','В задании на дальнейшие изменения закрепить условия её сохранения; новая гастрономическая программа не заменяет эту функцию.'],
 'lyadsky':['Сверить нынешнее озеленение Лядского сада с зафиксированными запросами сохранить привычный облик.','В новом решении отдельно показать изменения деревьев, зелёных участков и спокойного отдыха; проверить актуальность исторического случая M09.'],
 'german_switzerland':['До нового освоения Русско-Немецкой Швейцарии проверить совместимость с запросом сохранить природное место и применимые режимы территории.','Короткую расчётную связь LINK_13 использовать как повод для обследования существующего прохода, не как основание строительства.'],
 'chistopol':['Локализовать на Чистопольской участок и время неприятных запахов из ответа R071.','Установить источник помехи и способ её устранения до предложения нового прогулочного маршрута; туристическое происхождение не установлено.'],
 'koltso':['Проверить фактический доступ к санитарным узлам ТРК «Кольцо»: вход, часы, условия и ограничения.','Подтвердить альтернативный открытый туалет на маршруте, если режим объекта не обеспечивает доступ; показателя ячейки недостаточно.'],
 'osm_fc1a39d3c6eb98':['Локализовать шумный участок Московской улицы у рынка и время помехи по ответу R054.','Сверить источник шума и окружающее использование; предлагаемый туристский маршрут не должен подменять решение этой городской проблемы.'],
 'yuzhny':['Проверить реальный пешеходный подход к ТЦ «Южный» от остановок, переходы через магистраль и перепады.','Сопоставить возможные непрерывные доступные пути и места отдыха; близость по карте не считается удобным подходом.'],
 'L1_f99df9184671':['Обследовать проход от Хлебозаводской через железную дорогу к парку Урицкого, описанный R032.','Зафиксировать нынешние ограждения, разрешённый переход, длину обхода и доступность для маломобильных людей.','Выбирать решение восстановления связи после проверки безопасности и режима железнодорожной территории; не предлагать несанкционированный переход.'],
 'modelnaya':['Проверить, сохраняются ли запахи на Модельной и соседних улицах: источник M07 относится к 2022 году.','При подтверждении локализовать источник и направить задачу профильной городской службе; благоустройство туристского маршрута не устраняет запах.'],
 'kirov_dam':['Проверить нынешнюю конфигурацию экранов, видовые раскрытия и непрерывность пешеходного и велосипедного прохода по Кировской дамбе.','Сопоставить варианты сохранения проезда и видов при выполнении требований безопасности; источник M05 не подтверждает неизменность состояния сегодня.'],
 'L1_47c8ccfc2bd8':['Обследовать вечерний путь по названному участку Нариманова: освещение, непрерывность и действующие входы.','После локализации тёмных разрывов предложить адресное освещение и читаемый путь; не распространять субъективную оценку на всю улицу.'],
 'water_riviera':['Проверить места и часы очередей аквапарка «Ривьера», упомянутые в отобранных отзывах.','Составить схему ожидания, входа и внутренних потоков; режим допуска и вместимость оценивать по фактическим данным, а не по цвету ячейки.'],
 'kremlin':['Проверить расположение и время сбора экскурсионных групп в Кремле относительно сквозных проходов и входов.','Отдельно локализовать упомянутую в отзыве лестницу смотровой башни: точная башня не установлена.','Выбирать действия по наблюдаемой помехе; шесть упоминаний избытка туристов не устанавливают допустимую вместимость.'],
 'kremlin_bank':['Локализовать на Кремлёвской набережной места и часы скоплений, названных участниками.','Проверить свободный прогулочный проход и размещение ожидания; отдельно сверить содержание территории и доступ к сервисам.'],
 'kaban':['Уточнить, какие участки прогулочного пути Нижнего Кабана затрагивает сигнал об избытке туристов.','Сопоставить остановки групп с повседневным отдыхом и непрерывным маршрутом вдоль воды; одно упоминание не обосновывает ограничение всего озера.'],
 'farmers':['Локализовать место и время скопления возле Дворца земледельцев по сигналу R044.','Проверить площадку сбора группы и свободный проход; до этого не назначать запрет всему объекту.'],
 'allreligions':['Уточнить участок и время скопления у Храма всех религий по одному сигналу R034.','Проверить организацию прибытия и ожидания групп; без локализации не назначать ограничение всей территории.'],
}
for n,o in enumerate(sorted([o for o in OBJ.values()if o['types']['conflict']],key=lambda o:o['name']),1):
 assert o['id']in conf_actions,o['id'];ev=proof(o);specific=bool(ev['sources'])
 add(dict(id=f'C{n:02}',category='conflict',subtype='named_place',source_id=o['id'],name=o['name'],cohort=o['cohort'],hex_ids=o['hex_ids'],actions=conf_actions[o['id']],
   decision='Проверить актуальность и урегулировать указанный механизм помехи.'if specific else'Сначала локализовать и уточнить сигнал перегрузки.',verification='Повторная проверка источника, места и времени помехи; план или режим использования, отвечающий именно этой помехе.',
   evidence=ev,rule_ids=['D02','D09']if o['id']in ['baumana','kremlin','kremlin_bank']else['D02'],condition='Свидетельство относится к именованному месту или его части. Не доказывает конфликт каждого объекта в окрашенной ячейке и не всегда связано с туризмом.'),ctx(o['hex_ids']))

clean={rid:r for rid,r in RES.items()if r['not_flagged']and r['frame_min']is not None and r['frame_min']<=15}
byhex=collections.defaultdict(list)
for rid,r in clean.items():
 for hid in r['hex_ids']:byhex[hid].append(rid)
assert len(byhex)==77
for n,(hid,rids)in enumerate(sorted(byhex.items()),1):
 rs=[clean[rid]for rid in sorted(rids)];p=P[hid];assert not p['in_framework']
 names=[r['name']for r in rs];addresses=sorted({r['address']for r in rs if r.get('address')});cemetery=any('кладбищ'in (r.get('address')or'').lower()for r in rs)
 name=(addresses[0]if addresses else names[0]);name=re.sub(r'^Республика Татарстан,?\s*','',name);name=re.sub(r'^(г\.\s*)?Казань,?\s*','',name)
 if len(rs)>1:name+=f' · записей в базе: {len(rs)}'
 acts=['Уточнить фактическое положение и сохранность перечисленных ресурсов; выбрать общедоступную точку осмотра или подтверждённый вход.']
 if cemetery:
  acts+=['Проверить тихий мемориальный маршрут по существующим дорожкам кладбища и разрешённым входам.','Места ожидания и обслуживания рассматривать на подходах, не на захоронениях; время до границы не учитывает весь маршрут внутри.']
 elif all(r['type']in ['okn','forming']for r in rs):
  acts+=['Испытать короткое архитектурное или историческое ответвление от ближайшей части каркаса с возвратом.','Для жилых домов предусматривать осмотр с общедоступной улицы; вход внутрь не предполагается без отдельного подтверждения.']
 else:acts+=['Уточнить программу посещения учреждений и часы доступа; затем собрать короткое ответвление от ближайшей части каркаса с возвратом.']
 acts+=svc_actions([p],'; '.join(addresses[:2])or names[0])
 known_outer=[OBJ[i]['name']for i in OBJ if OBJ[i]['cohort']=='outside'and OBJ[i]['types']['influence']and hid in OBJ[i]['hex_ids']]
 if known_outer:acts.append('В этой ячейке уже есть внешние карточки туристского корпуса: '+', '.join(known_outer)+'. Сверить идентичность и границу; не объявлять автоматически новым освоением.')
 localconf=[t['id']for t in TASKS if t['category']in ['preserve','conflict']and hid in t['hex_ids']]
 if localconf:acts.append('Согласовать подключение с задачами существующего использования этой ячейки: '+', '.join(localconf)+'. Совпадение ячейки не доказывает совпадение источника помехи с ресурсом.')
 add(dict(id=f'E{n:02}',category='connect',subtype='resource',source_id=hid,name=name,cohort='outside',hex_ids=[hid],resource_ids=sorted(rids),addresses=addresses,actions=acts,
   decision='Кандидат на короткое подключение; требуется проверка входа, содержания и обслуживания.',verification='Публичный подход, сохранность и программа посещения; полный маршрут с возвратом, проверенные сервисы. После этого отдельно обосновать изменение границы.',
   evidence=dict(resources=rs,services=p.get('service_availability'),frame_min_range=[round(min(r['frame_min']for r in rs),2),round(max(r['frame_min']for r in rs),2)],existing_tourist_cards=known_outer,related_tasks=localconf),rule_ids=['D03','D04','D05','D07'],
   condition='Порог 15 минут — рабочий авторский. Время дано до ближайшей части каркаса по старой модели, не от туристского узла и не время полного посещения.'),HG[hid])

bridges={f['properties']['hex_id']:f for f in D['bridge_paths']['features']}
for n,(hid,f)in enumerate(sorted(bridges.items()),1):
 p=P[hid];assert not p['in_framework']and p['bridge']['valid'];v=f['properties']
 acts=[f'Обследовать существующую короткую связь через ячейку {hid} между перечисленными частями каркаса.','Зафиксировать фактические проходы, ограждения, переходы и часы доступа; подтвердить непрерывность и удобство для разных пользователей.','При подтверждении связи предложить адресную навигацию и устранение установленного разрыва; не создавать новую точку притяжения только для заполнения ячейки.']+svc_actions([p],hid)
 add(dict(id=f'B{n:02}',category='connect',subtype='bridge',source_id=v['id'],name='Короткая связка · '+hid,cohort='outside',hex_ids=[hid],actions=acts,decision='Кандидат на обследование короткой связи внутри связанной части сети.',
   verification='Согласованный путь от реальных входов и переходов; повторный расчёт после уточнения. Геометрия взята из исходного расчёта.',
   evidence=dict(path=v,neighbours=p['bridge']['neighbours'],services=p.get('service_availability')),rule_ids=['D06'],condition='Это расчётный связующий участок, не готовый проект и не доказанное новое туристское место.'),HG[hid]);ROUTE[f'B{n:02}']=transform(T,shape(f['geometry']))

for n,f in enumerate(sorted([f for f in D['chains']['features']if f['properties']['walk_min']<=15],key=lambda f:f['properties']['id']),1):
 v=f['properties'];hs=[h for h,p in P.items()if any(c['id']==v['id']for c in p.get('chains',[]))]
 assert hs,v['id'];g=transform(T,shape(f['geometry']));names=' / '.join(v['names'][:2]);acts=['Обследовать соединение «'+names+'» от фактических входов и подтвердить непрерывность существующего пути.','Проверить переходы, перепады, ограждения и часы; затем сравнить полный маршрут с действующими способами прибытия.']
 if v['id']=='LINK_13':acts.insert(0,'Сначала проверить совместимость с сохранением Русско-Немецкой Швейцарии и применимыми режимами; короткое время не обосновывает дополнительное освоение.')
 add(dict(id=f'L{n:02}',category='connect',subtype='link',source_id=v['id'],name='Соединение · '+names,cohort='outside_link',hex_ids=hs,actions=acts,decision='Кандидат на проверку соединения обособленного компонента с главным фрагментом.',verification='Уточнённые входы, непрерывность и режим; время от реальных точек, а не только представительских узлов.',evidence=dict(path=v),rule_ids=['D06'],condition='Показан исходный расчётный путь. Это не новый утверждённый маршрут, не проект строительства и не разрешение прохода.'),ctx(hs));ROUTE[f'L{n:02}']=g

TASKBY={t['id']:t for t in TASKS}
task_cells=[]
for hid,p in P.items():
 ids=[t['id']for t in TASKS if hid in t['hex_ids']];props=dict(p);props.update(development_task_ids=ids,development_categories=sorted({TASKBY[i]['category']for i in ids}),baseline_zone_types=p['zone_types'],source_zone_classification_unchanged=True)
 task_cells.append(dict(type='Feature',geometry=F[hid]['geometry'],properties=props))
def dump(name,a): (O/name).write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf-8')
dump('Участки_и_действия.json',TASKS)
dump('Участки_задач.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',geometry=mapping(transform(Ti,GEOM[t['id']])),properties=t)for t in TASKS]))
dump('Расчётные_связи.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',geometry=mapping(transform(Ti,g)),properties=dict(task_id=i,source_id=TASKBY[i]['source_id'],name=TASKBY[i]['name'],condition=TASKBY[i]['condition']))for i,g in ROUTE.items()]))
dump('Гексагоны_с_задачами.geojson',dict(type='FeatureCollection',features=task_cells))
with (O/'Участки_и_конкретные_действия.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['ID','Группа задач','Участок','Положение','Подтип','Основание','Конкретные действия','Проверка результата','Ограничение вывода','Гексагоны'])
 for t in TASKS:w.writerow([t['id'],t['category_label'],t['name'],t['cohort'],t['subtype'],', '.join(t['rule_ids']),'\n'.join(f'{i+1}. {a}'for i,a in enumerate(t['actions'])),t['verification'],t['condition'],', '.join(t['hex_ids'])])

# Offline vector context: local water, street network and unchanged framework boundary.
extent=unary_union([HG[h]for h in P]).envelope.buffer(500);x0,y0,x1,y1=extent.bounds
con=sqlite3.connect(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
roads=[]
for b,n,k in con.execute('select a.geom,a.name,a.kind from roads_all a join rtree_roads_all_geom r on a.fid=r.id where r.minx<=? and r.maxx>=? and r.miny<=? and r.maxy>=?',(x1,x0,y1,y0)):
 if k not in ['primary','secondary','trunk','tertiary','residential','pedestrian']or not n:continue
 g=shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:]).intersection(extent).simplify(2)
 if not g.is_empty:roads.append(dict(type='Feature',geometry=mapping(transform(Ti,g)),properties=dict(name=n,kind=k)))
con.close()
base=dict(water=D['water'],roads=dict(type='FeatureCollection',features=roads),boundary=D['boundary'])
dump('Основа_карты.json',base)
frame=transform(T,shape(D['boundary']['features'][0]['geometry']));parts=list(frame.geoms)if hasattr(frame,'geoms')else[frame];largest=max(parts,key=lambda g:g.area)
central_sources={'profsoyuznaya','blacklake','kremlin','gorky','KZN250_C1772_R24735'}
central_area=unary_union([GEOM[t['id']]for t in TASKS if t['source_id']in central_sources]).envelope.buffer(300)
def llbounds(g):
 xx0,yy0,xx1,yy1=transform(Ti,g).bounds;return [[yy0,xx0],[yy1,xx1]]
counts=collections.Counter(t['category']for t in TASKS);subcounts=collections.Counter(t['subtype']for t in TASKS)
metadata=dict(map_date='2026-12-11',source_snapshot='2026-12-10',task_records=len(TASKS),counts=dict(counts),subtype_counts=dict(subcounts),task_cells=sum(bool(f['properties']['development_task_ids'])for f in task_cells),external_candidate_cells=len({h for t in TASKS if t['category']=='connect'for h in t['hex_ids']if not P[h]['in_framework']}),
  preserve_inside=sum(t['category']=='preserve'and t['cohort']=='inside'for t in TASKS),source_unchanged=True,source_hash=hashlib.sha256((SRC/'data.js').read_bytes()).hexdigest(),
  central_bounds=llbounds(central_area),all_bounds=llbounds(unary_union(list(GEOM.values()))),colors=COLOR,labels=LABEL,
  explanation='Количество записей задач не равно числу независимых участков или будущих проектов. Участки перекрываются. E — ресурсная ячейка; B — короткая связка; L — соединение компонентов; S/C — именованное место. Синие участки условные кандидаты, граница не расширена.')
dump('Сводка_карты.json',metadata)
payload=dict(meta=metadata,tasks=TASKS,cells=[dict(type='Feature',geometry=f['geometry'],properties=dict(hex_id=f['properties']['hex_id'],task_ids=f['properties']['development_task_ids']))for f in task_cells],
 original_sectors=[dict(type='Feature',geometry=z['geometry'],properties=dict(zone=z['zone']))for f in F.values()for z in f['properties'].get('zone_parts',[])],base=base,routes=[dict(type='Feature',geometry=mapping(transform(Ti,g)),properties=dict(task_id=i))for i,g in ROUTE.items()])
payload['landmarks']=[dict(name=label,point=list(shape(D['objects'][pid]['geometry']).representative_point().coords)[0])for pid,label in [('kremlin','Кремль'),('kaban','Нижний Кабан'),('gorky','Парк Горького'),('arena','Ак Барс Арена'),('chasha','Чаша'),('uritsky','Парк Урицкого'),('riverport','Речной порт'),('moscow_market','Московский рынок'),('profsoyuznaya','Профсоюзная'),('blacklake','Чёрное озеро')]]
(R/'work/development_tasks/payload.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
shutil.copy2(SRC/'Карта_зон_Казани.html',O/'Исходная_карта_зон_без_изменений.html');shutil.copy2(SRC/'vendor/LEAFLET-LICENSE.txt',O/'LEAFLET-LICENSE.txt')
dump('Сохранность_исходников.json',dict(data_source=str(SRC/'data.js'),data_sha256=metadata['source_hash'],original_map_source=str(SRC/'Карта_зон_Казани.html'),original_map_sha256=hashlib.sha256((SRC/'Карта_зон_Казани.html').read_bytes()).hexdigest(),copy_map_sha256=hashlib.sha256((O/'Исходная_карта_зон_без_изменений.html').read_bytes()).hexdigest(),comparison_sha256=hashlib.sha256((CMP/'Расчёты_сравнения.json').read_bytes()).hexdigest()))
print(json.dumps({k:v for k,v in metadata.items()if k not in ['central_bounds','all_bounds']},ensure_ascii=False));print('payload_MB',round((R/'work/development_tasks/payload.json').stat().st_size/1e6,2));print('keyids',[(t['id'],t['name'])for t in TASKS if t.get('source_id')in ['gorky','profsoyuznaya','blacklake','KZN250_C1772_R24735','KZN250_C1749_R24746','LINK_03','LINK_11']])
