"""Source-specific, auditable qualitative coding. No geocoding of homes or contacts."""
import collections,csv,hashlib,json,re,sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8');W=Path(__file__).resolve().parents[1]/'work/local_field_20261027'
places=json.loads((W/'places_expanded.json').read_text(encoding='utf-8'));P={p['key']:p for p in places}
for p in places:p['patterns']=p['patterns'].replace('\x08',r'\b')
def norm(s):return str(s).lower().replace('ё','е').replace('—','-').replace('–','-')
def matches(text):
 text=norm(text);c=[]
 for p in places:
  for m in re.finditer(p['patterns'],text):c.append((m.start(),m.end(),p['key'],m.group()))
 selected=[]
 for a,b,k,fragment in sorted(c,key=lambda v:(-(v[1]-v[0]),v[0])):
  if not any(a<q[1] and b>q[0] for q in selected):selected.append((a,b,k,fragment))
 return sorted(selected)
cases=json.loads((W/'survey_cases_anonymous.json').read_text(encoding='utf-8'))
books=json.loads((W/'source_workbooks_extraction.json').read_text(encoding='utf-8'));rows=books[0]['sheets'][0]['rows']
docs=json.loads((W/'source_docx_with_breaks.json').read_text(encoding='utf-8'));D={d['source_id']:d for d in docs}
turns=json.loads((W/'interview_turns.json').read_text(encoding='utf-8'));T={(t['source_id'],t['turn']):t for t in turns}
E=[];U=[]
def emit(source,case,locator,text,key,themes,note='',fragment='',cohort='',time='not_specified'):
 assert key in P,key
 E.append(dict(source_type=source,case_id=case,cohort=cohort,locator=locator,place_key=key,place_name=P[key]['name'],
  themes='|'.join(sorted(set(themes))),quote=text,matched_fragment=fragment,coding_note=note,time_context=time))
def unit(source,case,locator,text,themes,only=None,note='',cohort='',time='not_specified',skip=()):
 found=matches(text)
 if only is not None:
  found=[(0,0,k,P[k]['name']) for k in only]
 for a,b,k,fragment in found:
  if k in skip:continue
  emit(source,case,locator,text,k,themes,note,fragment,cohort,time)
 U.append(dict(source_type=source,case_id=case,locator=locator,quote=text,theme_scope='|'.join(themes),place_keys='|'.join(k for a,b,k,f in found if k not in skip),coding_note=note))
def colletter(n):
 s=''
 while n:n,r=divmod(n-1,26);s=chr(65+r)+s
 return s
base={8:['everyday'],29:['image'],30:['image'],31:['familiar'],32:['route_anchor'],33:['avoid'],34:['leisure'],49:['discomfort'],50:['guest_primary'],51:['guest_alternative'],52:['guest_potential'],54:['tourism_crowding'],68:['tourism_sensitive']}
for case,row in zip(cases,rows[1:]):
 if not case['eligible']:continue
 sid=case['respondent_id'];r=case['source_row']
 for col,themes in base.items():
  raw=row[col-1]
  if raw is None or not str(raw).strip():continue
  text=str(raw).strip();loc='SURVEY:Sheet!'+colletter(col)+str(r);ks=matches(text)
  if col==33 and sid=='S059':
   unit('survey',sid,loc,text,['no_avoidance'],only=[],note='Отрицание: Авиастрой и Дербышки не являются избегаемыми.',cohort=case['cohort']);continue
  if col==49 and sid=='S042':
   unit('survey',sid,loc,text,['general_positive'],only=[],note='Общий положительный ответ без конкретного места.',cohort=case['cohort']);continue
  if col==49 and sid in ('S009','S054'):
   text=text+' [явная отсылка к AG'+str(r)+'] '+str(row[32]);ks=matches(text)
  if col==31 and sid=='S058':
   text=text+' [явная отсылка к H'+str(r)+'] '+str(row[7]);ks=matches(text)
  if col in (50,52) and re.search('перечисл|описанн',norm(text)):
   if sid=='S068' and col==52:
    text+=' [отсылка к AY'+str(r)+'] '+str(row[50]);ks=matches(text)
   else:
    unit('survey',sid,loc,text,themes,only=[],note='Отсылка не имеет однозначного списка; не распространяется на все прежние ответы.',cohort=case['cohort']);continue
  skip=[]
  if col==33 and sid=='S032':skip=['uritsky']
  # A purpose list is coded as leisure, not as comfort of every listed place.
  unit('survey',sid,loc,text,themes,note='Код по содержанию вопроса; единица подсчёта — человек, назвавший место.',cohort=case['cohort'],skip=skip)
  if col==34 and len({m[2] for m in ks})==1 and not re.search(r'[,;/]|\sи\s|\sили\s',text.lower()) and (row[35] or row[36]):
   k=ks[0][2]
   if P[k]['kind'] not in ('ambiguous','outside'):
    why=', '.join(str(v) for v in (row[35],row[36]) if v)
    emit('survey',sid,loc+';AJ'+str(r)+';AK'+str(r),text+' [выбраны причины: '+why+']',k,['comfort'],'Названо одно место без перечисления; спокойствие / уют из связанного вопроса относятся к нему. Для списков этот перенос не применяется.',cohort=case['cohort'])
  if col==33:
   # Explicit unpleasantness is distinct from inconvenience, distance and lack of need.
   for a,b,k,f in ks:
    if k in skip or (sid=='S072' and k=='avia_district'):continue
    if re.search(r'страш|опасн|неуют|не уют|шум|гряз|неприят|не нрав|не любят|помой|многолюд|много людей|плохо пах|депрессив|мрак|не для человека',norm(text)):
     emit('survey',sid,loc,text,k,['discomfort'],'Субъективное восприятие; это не проверенная характеристика безопасности.',f,case['cohort'])
  if col==33 and sid=='S032':emit('survey',sid,loc,text,'uritsky',['comfort'],'Парк оценён положительно; проблема относится к доступу по Хлебозаводской.',cohort=case['cohort'])
  if col==31 and sid=='S072':
   for k in ('gorky','gorkomet','kaban','metro_tukay'):
    if any(m[2]==k for m in ks):emit('survey',sid,loc,text,k,['comfort'],'Отдельная положительная оценка в ответе о знакомых местах.',cohort=case['cohort'])
   emit('survey',sid,loc,text,'metro_prospect',['discomfort'],'В ответе явно выделено неприятное место.',cohort=case['cohort'])
  if col==31 and sid=='S006':emit('survey',sid,loc,text,'kirov_district',['own'],'Явная формулировка «Свой район».',cohort=case['cohort'])
  if col==30 and sid=='S059':
   for k in ('avia_district','derbyshki'):emit('survey',sid,loc,text,k,['alien'],'Явная метафора «зоны отчуждения» в образе города; не означает избегание в других ответах.',cohort=case['cohort'])
  if col==33 and sid in ('S062','S066'):
   for k in ('baumana','tukay_square'):
    if any(m[2]==k for m in ks):emit('survey',sid,loc,text,k,['tourism_conflict'],'Дискомфорт в ответе прямо связан с туристическим предложением / навязчивыми экскурсиями.',cohort=case['cohort'])
# Interview case IDs are linked to map case IDs, not added together as independent people.
case_metadata=[
 dict(case_id='I01',alias='участник 1',source='interview',primary='DOC12',related='DOC01:P51-end;DOC06-DOC11',map_case='',note='Данила; части и полная запись одного разговора. Каноническая полная версия DOC12.'),
 dict(case_id='I02',alias='участница 2',source='interview',primary='DOC01:P20-P29',related='',map_case='M01',note='Адель; полевые записи, не отдельная полная расшифровка.'),
 dict(case_id='I03',alias='участница 3',source='interview',primary='DOC01:P30-P42',related='DOC03',map_case='M02',note='Алина; полевые записи и дополнительный фрагмент расшифровки.'),
 dict(case_id='I04',alias='участница 4',source='interview',primary='DOC05',related='DOC01:P43-P51',map_case='M03',note='Ирина; подробная расшифровка и полевые записи.'),
 dict(case_id='I05',alias='участница 5',source='interview',primary='DOC02',related='',map_case='',note='Алёна; расшифровка. Само изображение карты в найденных источниках отсутствует.'),
 dict(case_id='I06',alias='участник 6',source='interview',primary='DOC04',related='',map_case='',note='Владимир; расшифровка. Само изображение карты в найденных источниках отсутствует.'),
]
def docpara(doc,p):return next(v['text'] for v in D[doc]['paragraphs'] if v['p']==p)
def para(case,doc,p,themes,only=None,note='',time='not_specified',skip=()):
 text=docpara(doc,p)
 if doc=='DOC01' and p==51:text=text.split('Респондент 1')[0]
 unit('interview',case,f'{doc}:P{p}',text,themes,only,note,time=time,skip=skip)
def turn(case,doc,t,themes,only=None,note='',time='not_specified'):
 r=T[(doc,t)];unit('interview',case,f'{doc}:P{r["p"]}:T{t}',r['text'],themes,only,note,time=time)
# Field notes: explicitly typed blocks, not a sentiment inferred from a marker colour.
for p,th in [(23,['guest_primary']),(24,['everyday','leisure']),(25,['avoid']),(26,['comfort']),(27,['discomfort'])]:
 para('I02','DOC01',p,th,note='Полевые записи исследовательницы; названия проверены по контексту.')
para('I02','DOC01',29,['tourism_conflict'],only=['rivera'],note='Избегает аквапарк в туристический сезон из-за очередей / многолюдности.',time='tourist_season')
para('I03','DOC01',34,['route_anchor','leisure'],note='Только прямо описанные повседневные и прогулочные перемещения.')
para('I03','DOC01',35,['leisure'])
para('I03','DOC01',36,['avoid','discomfort'])
para('I03','DOC01',37,['guest_alternative'])
para('I03','DOC01',38,['comfort','leisure'])
para('I03','DOC01',39,['tourism_conflict'],only=['baumana','tukay_square'],note='Толпы и ограничения движения во время массовых мероприятий; общие слова не распределены на остальные достопримечательности.')
para('I03','DOC01',40,['guest_alternative'],skip=['baumana'],note='Поимённые рекомендации заведений; негативный список в конце не считается рекомендацией.')
para('I03','DOC03',119,['leisure'],only=['salt','zero','volna'],note='Дополнительный эпизод посещения, не новые участники.')
# Irina: complete transcript confirms key passages from the notes.
para('I04','DOC01',46,['route_anchor'],note='Именованные опоры прямо описанных маршрутов. Дом / место работы не геокодируются.')
para('I04','DOC01',47,['leisure'])
para('I04','DOC01',48,['guest_primary'])
para('I04','DOC01',49,['comfort'])
para('I04','DOC01',50,['discomfort'],only=['central_market','bulak','baumana'])
turn('I04','DOC05',64,['discomfort'],only=['kutuy'],note='Шум и узкая пешеходная зона; оценка относится к улице, а не ко всему району.')
turn('I04','DOC05',65,['comfort'],only=['tovar','dostoevsky','zinin','schmidt'])
turn('I04','DOC05',60,['comfort','leisure'],only=['artcity'],note='Приятный пеший маршрут к спортивному залу; территория ЖК широкая.')
turn('I04','DOC05',90,['avoid','discomfort','tourism_conflict'],only=['baumana'],note='Явно связывает обход улицы со скоплением людей в туристическом пространстве.')
turn('I04','DOC05',91,['discomfort'],only=['left_bulak','right_bulak'],note='Много светофоров, затрудняющих прогулку.')
turn('I04','DOC05',92,['discomfort'],only=['tukay_square'])
# Danila. Speaker numbers change between merged parts: coding relies on the dialogue.
for p,th,ks in [
 (9,['image'],None),(93,['leisure','comfort'],['metro_kozya','lenin_dam']),
 (94,['discomfort'],['lenin_dam']),(95,['leisure'],['millennium']),(96,['comfort'],['millennium']),
 (113,['leisure','comfort'],['uram']),(114,['leisure','discomfort','tourism_crowding'],['kremlin_bank']),
 (115,['discomfort','avoid'],['gorky']),(117,['leisure','discomfort'],['baumana']),
 (118,['leisure'],['profsoyuznaya']),(119,['comfort'],['gorkomet']),
 (139,['everyday'],['kgeu']),(148,['avoid','discomfort'],['avia_district']),
 (162,['guest_primary'],['kystybyy']),(170,['guest_primary'],['mariko']),
 (181,['discomfort'],['krylya']),(182,['image'],['victorypark','uritsky','chempark']),
 (197,['guest_alternative'],['uram','kazanmall']),(208,['guest_alternative','comfort'],['rowcenter']),
 (212,['discomfort'],['st_slaboda']),(235,['comfort'],['kaban']),
 (251,['comfort'],['rivera']),(261,['comfort'],['victorypark']),
 (263,['comfort'],['krylay']),(272,['comfort'],['mega','metro_amet']),
 (273,['discomfort'],['baumana']),(286,['leisure','route_anchor'],['baumana','kaban','profsoyuznaya','blacklake','uram']),
 (329,['discomfort'],['baumana','station']),(341,['discomfort'],['parkhouse','tandem','avia_district'])]:
 para('I01','DOC12',p,th,only=ks,note='Ручная проверка роли говорящего и смысла реплики; упоминание не всегда означает посещение.')
para('I01','DOC12',230,['guest_potential'],only=['kamal_new'],note='Участник явно говорит, что ещё не посещал; не кодируется как фактическое использование.')
# Alyona: only respondent statements are coded, interviewer examples are excluded.
for t,th,ks in [(10,['image'],['bulak','rkb']),(14,['alien'],['gorki_area','azino']),
 (15,['comfort'],['moscow_district','kirov_district']),
 (18,['guest_alternative'],['kaban','st_slaboda']),
 (20,['guest_alternative','leisure'],['lenin_dam']),
 (21,['comfort','leisure'],['krylay']),
 (25,['image'],['bogorod','blacklake','bulak']),
 (28,['own','comfort'],['ekiyat','tukay_square','kremlin']),
 (29,['own','comfort'],['lenin_dam']),
 (35,['comfort'],['lebyazhye']),(37,['discomfort'],['tehnich'])]:
 turn('I05','DOC02',t,th,ks,note='Отдельно выделена реплика участницы; «свой / чужой» — только явная идентификация с городом.',time='historical' if t in (21,35) else 'not_specified')
# Vladimir: current dislikes are separated from nostalgia for lost spaces.
for t,th,ks in [(16,['everyday'],['victorypark']),
 (17,['route_anchor'],['lenin_dam','kremlin']),
 (18,['route_anchor'],['paraskeva']), (19,['everyday'],['redgates']),
 (21,['guest_primary'],['kremlin','dyachenko','tolstoy_house']),
 (23,['guest_alternative'],['oldbeliever','bogorod','sandetsky']),
 (35,['comfort'],['bogatyr','redgates']),
 (36,['comfort'],['chempark','mislav']),
 (36,['discomfort'],['gorky']), (37,['discomfort'],['riverport','station']),
 (38,['comfort','leisure'],['uritsky']), (39,['discomfort'],['privolzhsky','azino']),
 (48,['guest_alternative'],['bigred','marx']), (49,['avoid'],['privolzhsky','azino'])]:
 turn('I06','DOC04',t,th,ks,note='Раздельная кодировка оценки и сценария. Исторические воспоминания не доказывают текущее использование.')
turn('I06','DOC04',44,['no_tourism_conflict'],only=[],note='Участник прямо отрицает раздражение и изменение планов из-за туризма.')
turn('I05','DOC02',42,['no_tourism_conflict'],only=[],note='Участница отрицает избегание мест из-за туристов; пример Баумана произносит интервьюер и не кодируется как её конфликт.')
# Mental-map visual transcription. A label is image/significance evidence, not a route.
maps={
 'M01':('I02','Адель.png','northern/central/southern labels','tandem kgeu metro_kozya chasha circus pyramid kulsharif kremlin tophop hotpot bazaar salt volna zero baumana profsoyuznaya koltso kamal_old kaban petersburg ekiyat metro_sukon metro_amet werk gorky korston mega yuzhny metro_gorki metro_prospect rkb arbusov'.split()),
 'M02':('I03','алина.png','labels across sketch','kirov_district moscow_district avia_district zhilka verh_uslon allreligions alafuzov rivera parkhouse kremlin circus fountain_clock kamal_old kaban tatarstan_st riverport petersburg ekiyat kgasu gorky sovetsky artcity ippodrome mega prospect_street kazanmall privolzhsky'.split()),
 'M03':('I04','ирина.png','labels across sketch','kremlin kazanка rivera gorkhigh tandem blacklake opera lyadsky st_slaboda tinchurin_park kaban kamal_old kamal_new smena station central_market pioneer artcity ippodrome lumumba gvardeisk schmidt kgasu vishnevsky nazar metro_sukon ekiyat kazanmall library mega vozn_tract gorkomet'.replace('kazanка','kazanka').split())}
for mid,(iid,file,region,keys) in maps.items():
 for k in keys:emit('mental_map',mid,'MAP:'+file+'#'+region,P[k]['name'],k,['image'],'Подпись на схематическом рисунке; геокодируется реальный объект, а не положение на бумаге. Связанный участник '+iid,fragment=P[k]['name'])
for k in ('gorky','blacklake','st_slaboda','gorkomet'):
 emit('mental_map','M03','MAP:ирина.png#green_asterisk','обяз. к посещению',k,['guest_primary'],'Зелёная звёздочка проверена по явной легенде рисунка; красная M обозначает метро, не негативную эмоцию.')
# Symbols without a legend are interpreted only when the participant's field notes
# explicitly corroborate the same named object. These are linked materials of one case.
for k in ('kgeu','werk','gorky','koltso','mega','yuzhny','rkb','salt','volna','tophop','hotpot'):
 emit('mental_map','M01','MAP:Адель.png#star;DOC01:P26',docpara('DOC01',26),k,['comfort'],'Звёздочка у названного объекта сопоставлена с явным положительным списком в полевых записях. Это уточнение той же участницы I02, не независимый голос.')
for k in ('bazaar','metro_gorki','metro_prospect'):
 emit('mental_map','M01','MAP:Адель.png#Z;DOC01:P27',docpara('DOC01',27),k,['discomfort'],'Знак Z сопоставлен с отрицательным списком в полевых записях того же случая I02. Дом и личная работа не геокодируются.')
emit('mental_map','M02','MAP:алина.png#heart_ekiyat;DOC01:P38',docpara('DOC01',38),'ekiyat',['comfort'],'Сердце у театра кукол подтверждено положительной оценкой территории в полевых записях I03. Другие цвета и штриховки без однозначной легенды не интерпретируются.')
# Stable evidence IDs, no questionnaire contacts or home coordinates in exports.
for i,e in enumerate(E,1):e['evidence_id']='LE'+str(i).zfill(5)
(W/'coded_local_evidence.json').write_text(json.dumps(E,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'coding_units_audit.json').write_text(json.dumps(U,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'interview_case_registry.json').write_text(json.dumps(case_metadata,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'places_expanded.json').write_text(json.dumps(places,ensure_ascii=False,indent=2),encoding='utf-8')
counts=collections.Counter(e['source_type'] for e in E);print('Evidence records',dict(counts),'named keys',len({e['place_key'] for e in E}))
for typ in counts:
 print(typ,'cases',len({e['case_id'] for e in E if e['source_type']==typ}),'places',len({e['place_key'] for e in E if e['source_type']==typ}))
unmatched=[u for u in U if not u['place_keys']]
(W/'units_without_resolved_names.txt').write_text('\n'.join(u['case_id']+' '+u['locator']+' '+u['quote'] for u in unmatched),encoding='utf-8')
