import collections,csv,hashlib,html,json,math,sys
from pathlib import Path
import fiona
from shapely.geometry import shape,mapping,MultiLineString,MultiPolygon
from shapely.strtree import STRtree
sys.stdout.reconfigure(encoding='utf-8');B=Path(__file__).resolve().parents[1];W=B/'work/local_field_20261027';O=W/'deliverables';O.mkdir(exist_ok=True)
P={p['key']:p for p in json.loads((W/'geocoded_places.json').read_text(encoding='utf-8'))};E=json.loads((W/'coded_local_evidence.json').read_text(encoding='utf-8'))
U=json.loads((W/'coding_units_audit.json').read_text(encoding='utf-8'));cases=json.loads((W/'survey_cases_anonymous.json').read_text(encoding='utf-8'))
G=O/'Локальное_поле_Казань.gpkg'
with fiona.open(W/'source_before_local.gpkg',layer='hex_tourism_counts') as src:hexes=[(dict(f['properties']),shape(f['geometry'])) for f in src]
H=[g for a,g in hexes];tree=STRtree(H);by_id={a['hex_id']:(a,g) for a,g in hexes}
def dump(name,obj):
 (O/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def csvout(name,records,keys=None):
 if keys is None:keys=list(records[0]) if records else ['empty']
 with (O/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.DictWriter(f,fieldnames=keys,delimiter=';',extrasaction='ignore');wr.writeheader()
  for r in records:
   row={}
   for k in keys:
    v=r.get(k)
    if isinstance(v,(dict,list,tuple)):v=json.dumps(v,ensure_ascii=False)
    if isinstance(v,str) and v.startswith(('=','+','-','@')):v="'"+v
    row[k]=v
   wr.writerow(row)
def write_layer(name,geomtype,props,records):
 schema={'geometry':geomtype,'properties':props}
 kwargs={'driver':'GPKG','layer':name,'schema':schema,'encoding':'UTF-8'}
 if geomtype!='None':kwargs['crs']='EPSG:32639'
 with fiona.open(G,'w',**kwargs) as dst:
  for a,g in records:dst.write({'properties':{k:a.get(k) for k in props},'geometry':mapping(g) if g is not None else None})
metrics={
 'respond_n':None,'everyday_n':['everyday'],'familiar_n':['familiar'],'leisure_n':['leisure'],
 'comfort_n':['comfort'],'discomf_n':['discomfort'],'avoid_n':['avoid'],
 'guest_n':['guest_primary','guest_alternative','guest_potential'],
 'crowding_n':['tourism_crowding'],'conflict_n':['tourism_conflict'],
 'sensitive_n':['tourism_sensitive'],'own_n':['own'],'alien_n':['alien']}
N={'survey':73,'interview':6,'mental_map':3};labels={'survey':'Опрос','interview':'Интервью','mental_map':'Ментальные карты'}
geomhex={};out_locations=[]
for k,p in P.items():
 hs=[]
 if p['geometry']:
  g=shape(p['geometry']);assert g.is_valid,(k,g.geom_type)
  if p['status']=='mapped_anchor':
   hs=sorted(hexes[int(i)][0]['hex_id'] for i in tree.query(g,predicate='intersects'))
   if hs:hs=hs[:1]
   else:out_locations.append(k)
  elif p['status']=='mapped_line':
   hs=sorted(hexes[int(i)][0]['hex_id'] for i in tree.query(g,predicate='intersects') if H[int(i)].intersection(g).length>.1)
 p['hex_ids']=hs;geomhex[k]=hs
for e in E:
 p=P[e['place_key']];e.update(geo_status=p['status'],geo_method=p['geo_method'],geo_source=p['geo_source'],geo_confidence=p['confidence'],hex_ids='|'.join(p['hex_ids']))
place_stats=[];hexstats={};groupdata={}
for source in N:
 ee=[e for e in E if e['source_type']==source];perplace=collections.defaultdict(list)
 for e in ee:perplace[e['place_key']].append(e)
 anchors=[];lines=[];areas=[];hex_evidence=collections.defaultdict(list)
 for k,pe in sorted(perplace.items()):
  p=P[k];a={'place_key':k,'place_name':p['name'],'source_type':source,'sample_n':N[source],
   'evidence_n':len(pe),'case_ids':'|'.join(sorted({e['case_id'] for e in pe})),
   'geo_status':p['status'],'geo_method':p['geo_method'],'geo_source':p['geo_source'],
   'geo_note':p['geo_note'],'hex_ids':'|'.join(p['hex_ids'])}
  for field,themes in metrics.items():a[field]=len({e['case_id'] for e in pe if themes is None or set(e['themes'].split('|'))&set(themes)})
  a['repeated']=int(a['respond_n']>=2);a['source_locators']=' | '.join(sorted({e['locator'] for e in pe}));place_stats.append(a)
  if p['geometry']:
   g=shape(p['geometry'])
   if p['status']=='mapped_anchor':anchors.append((a,g))
   elif p['status']=='mapped_line':
    if g.geom_type=='LineString':g=MultiLineString([g])
    lines.append((a,g))
   elif p['status']=='mapped_broad_area':
    if g.geom_type=='Polygon':g=MultiPolygon([g])
    areas.append((a,g))
  for h in p['hex_ids']:hex_evidence[h].extend(pe)
 points_props={'place_key':'str','place_name':'str','source_type':'str','sample_n':'int','evidence_n':'int','repeated':'int',**{f:'int' for f in metrics},'case_ids':'str','geo_status':'str','geo_method':'str','geo_source':'str','geo_note':'str','hex_ids':'str','source_locators':'str'}
 write_layer('local_'+source+'_places','Point',points_props,anchors)
 write_layer('local_'+source+'_lines','MultiLineString',points_props,lines)
 write_layer('local_'+source+'_areas','MultiPolygon',points_props,areas)
 hrows=[]
 for h,he in sorted(hex_evidence.items()):
  a={'hex_id':h,'source_type':source,'sample_n':N[source],
   'places_n':len({e['place_key'] for e in he}),
   'anchor_n':len({e['place_key'] for e in he if e['geo_status']=='mapped_anchor'}),
   'line_n':len({e['place_key'] for e in he if e['geo_status']=='mapped_line'}),
   'pt_resp_n':len({e['case_id'] for e in he if e['geo_status']=='mapped_anchor'}),
   'ln_resp_n':len({e['case_id'] for e in he if e['geo_status']=='mapped_line'}),
   'case_ids':'|'.join(sorted({e['case_id'] for e in he})),
   'place_names':' | '.join(sorted({e['place_name'] for e in he}))}
  for field,themes in metrics.items():a[field]=len({e['case_id'] for e in he if themes is None or set(e['themes'].split('|'))&set(themes)})
  assert 0<a['respond_n']<=N[source];hrows.append((a,by_id[h][1]))
 props={'hex_id':'str','source_type':'str','sample_n':'int','places_n':'int','anchor_n':'int','line_n':'int','pt_resp_n':'int','ln_resp_n':'int',**{f:'int' for f in metrics},'case_ids':'str','place_names':'str'}
 write_layer('local_'+source+'_hex','MultiPolygon',props,[(a,MultiPolygon([g]) if g.geom_type=='Polygon' else g) for a,g in hrows])
 for field in ('leisure_n','everyday_n','comfort_n','discomf_n','avoid_n','guest_n','crowding_n','conflict_n','sensitive_n','own_n','alien_n'):
  selected=[(a,MultiPolygon([g]) if g.geom_type=='Polygon' else g) for a,g in hrows if a[field]>0]
  if selected:write_layer('local_'+source+'_hex__'+field,'MultiPolygon',props,selected)
 csvout(labels[source]+'_гексагоны',[a for a,g in hrows]);csvout(labels[source]+'_места',[a for a in place_stats if a['source_type']==source])
 geostats=collections.Counter(e['geo_status'] for e in ee)
 groupdata[source]={'sample_n':N[source],'coded_records':len(ee),'places_n':len(perplace),'point_places':len(anchors),'linear_places':len(lines),'broad_area_places':len(areas),'positive_hexes':len(hrows),
  'geocoding_records_by_status':dict(geostats),'participants_in_hexes':len({e['case_id'] for e in ee if e['hex_ids']}),
  'theme_participants':{f:len({e['case_id'] for e in ee if themes and set(e['themes'].split('|'))&set(themes)}) for f,themes in metrics.items() if themes},
  'theme_positive_hexes':{f:sum(a[f]>0 for a,g in hrows) for f in metrics}}
 hexstats[source]=[a for a,g in hrows]
e_props={k:'str' for k in ('evidence_id','source_type','case_id','cohort','locator','place_key','place_name','themes','quote','matched_fragment','coding_note','time_context','geo_status','geo_method','geo_source','geo_confidence','hex_ids')}
write_layer('local_coded_evidence','None',e_props,[(e,None) for e in E]);csvout('Реестр_кодированных_упоминаний',E)
unresolved=[e for e in E if not e['hex_ids']]
write_layer('local_geocoding_review','None',e_props,[(e,None) for e in unresolved]);csvout('Геокодирование_проверка_и_крупные_территории',unresolved)
csvout('Все_места_по_источникам',place_stats)
csvout('Аудит_ответов_и_фрагментов',U)
unparsed=[u for u in U if not u['place_keys']]
csvout('Ответы_без_выделенного_названия',unparsed)
write_layer('local_unparsed_units','None',{k:'str' for k in ('source_type','case_id','locator','quote','theme_scope','place_keys','coding_note')},[(u,None) for u in unparsed])
source_rows=json.loads((W/'source_workbooks_extraction.json').read_text(encoding='utf-8'))[0]['sheets'][0]['rows']
for c in cases:
 row=source_rows[c['source_row']-1];c['crowding_answer']=row[52];c['popularity_growth_answer']=row[66]
csvout('Состав_опроса_74_анкеты',cases)
write_layer('local_survey_cases','None',{'respondent_id':'str','source_row':'int','cohort':'str','eligible':'int','crowding_answer':'str','popularity_growth_answer':'str'},[({**r,'eligible':int(r['eligible'])},None) for r in cases])
preferences=[]
for c in cases:
 if not c['eligible']:continue
 row=source_rows[c['source_row']-1];preferences.append({'case_id':c['respondent_id'],'locator':'SURVEY:Sheet!AH'+str(c['source_row'])+':AV'+str(c['source_row']),
  'place_list':row[33],'selected_reasons':' | '.join(str(v) for v in row[34:47] if v),'other_reason':row[47],
  'scope':'Ответ о причинах относится к целому списку. Для нескольких мест не доказывает каждую причину для каждого из них.'})
csvout('Причины_выбора_мест_досуга_уровень_списка',preferences)
write_layer('local_survey_preferences','None',{k:'str' for k in ('case_id','locator','place_list','selected_reasons','other_reason','scope')},[(r,None) for r in preferences])
icases=json.loads((W/'interview_case_registry.json').read_text(encoding='utf-8'));csvout('Состав_интервью_и_связь_с_картами',icases)
conn=json.loads((W/'reported_connections_summary.json').read_text(encoding='utf-8'));ce=json.loads((W/'reported_connection_evidence.json').read_text(encoding='utf-8'))
write_layer('local_reported_connections','None',{k:('int' if k in ('respondents_n','repeated') else 'str') for k in conn[0]},[(r,None) for r in conn]);csvout('Связи_между_местами',conn);csvout('Основания_связей',ce)
codebook=[{'field':f,'meaning':v,'count_rule':'Число разных участников внутри одного источника и ячейки; один человек учитывается один раз в каждом показателе.'} for f,v in {
 'respond_n':'Назвали конкретный объект или улицу, привязанные к ячейке. Не число посетителей и не число повторов слов.',
 'places_n':'Разные именованные места, привязанные к ячейке.',
 'pt_resp_n':'Участники, назвавшие объект с опорной точкой в ячейке.',
 'ln_resp_n':'Участники, назвавшие улицу или береговой объект, геометрия которого пересекает ячейку. Участок посещения не уточнён.',
 'everyday_n':'Частое повседневное использование, прямо указанное в источнике.',
 'familiar_n':'Знакомые / хорошо известные места. Не приравнивается к «своим».',
 'leisure_n':'Прогулки, отдых, встречи, кофе или досуг.',
 'comfort_n':'Явная положительная оценка / комфорт. Ответ о месте досуга сам по себе не является оценкой комфорта.',
 'discomf_n':'Субъективный дискомфорт / неприятные эмоции. Не объективная оценка опасности.',
 'avoid_n':'Избегание, в том числе из-за удалённости, отсутствия дел или транспортных неудобств.',
 'guest_n':'Рекомендации гостям: основные, альтернативные или потенциальные; подтипы сохранены в реестре.',
 'crowding_n':'Указание на переполненность туристами в ответе на соответствующий вопрос.',
 'conflict_n':'Дискомфорт прямо связан с туризмом / туристическим предложением / туристическими толпами.',
 'sensitive_n':'Прямое нежелание повышать популярность места. Это отдельное ограничение, не автоматический запрет.',
 'own_n':'Явная идентификация «своё». Не выводится из частоты посещений.',
 'alien_n':'Явное отчуждение / неидентификация. Не выводится автоматически из отрицательной оценки.'}.items()]
csvout('Словарь_показателей',codebook)
method={
 'date':'2026-10-27','primary_survey':{'total':74,'eligible':73,'current':63,'former':8,'nearby':2,'excluded_never_lived':1},
 'sources':groupdata,'distinct_place_keys':len(P),'geocoding_place_statuses':dict(collections.Counter(p['status'] for p in P.values())),
 'outside_anchor_keys':out_locations,'connection_rows':len(conn),'repeated_connections':sum(r['repeated'] for r in conn),
 'counting_unit':'Distinct people per source/place/theme, and distinct people per source/hex/theme. Repeated files and repeated answers do not add votes.',
 'geocoding':'Named public objects use a documented representative point. Named streets / shoreline use OSM line extents; broad districts are context polygons and are excluded from fine-grid counts. Ambiguity is retained.',
 'hex_interpretation':'A respondent named a geographic object whose representative anchor or named linear extent is associated with the cell. This is not a measurement that the person visited every cell crossed by that street / shoreline.',
 'precision_separation':'pt_resp_n and ln_resp_n retained separately. District-wide and unresolved mentions are not spread over the grid.',
 'overlap':'M01=I02, M02=I03, M03=I04. Six interview cases include three map cases. Survey/interview identity overlap is unknown; no combined participant sum is calculated.',
 'map_symbols':'Irina green asterisks interpreted using explicit recommendation legend. Adel stars/Z and Alina heart at Ekiyat interpreted only for the same named places explicitly confirmed by field notes; these are linked observations of the same interview participant. Other colours / hatching have no inferred emotional meaning.',
 'route_rule':'Only explicit reported sequences. Connections are saved without a fabricated geometry, road path or inferred walking mode. Drawing order is not a movement route.',
 'qualitative_limits':'Dictionary-assisted initial coding plus manually checked contextual overrides and selected interview passages. Full answers and locators retained for researcher review; thematic saturation is not established.',
 'comfort_scope':'Survey reasons for liking a list are retained at list scope. Calm/cozy choices are assigned to a named place only for a single-place answer without enumeration; not to every member of a multi-place list. Direct own/alien evidence remains sparse; low counts are not citywide estimates.',
 'privacy':'No survey contacts, contact consent column or exact home coordinates in exported layers. Public POI names/geometries only for external OSM requests.',
 'no_index':'No local or tourist composite index, normalization, or automatic conflict/veto classification was added.',
 'source_project_sha256':hashlib.sha256((W/'source_before_local.qgz').read_bytes()).hexdigest()}
dump('Методика_и_результаты_локального_поля',method);dump('Справочник_геокодирования',list(P.values()))
source_manifest=[]
for filename in ('source_workbooks_extraction.json','source_docx_extraction.json','source_images_inventory.json'):
 for r in json.loads((W/filename).read_text(encoding='utf-8')):source_manifest.append({k:r[k] for k in ('source_id','path','sha256') if k in r})
csvout('Источники_и_контрольные_суммы',source_manifest,['source_id','path','sha256'])
notes=[{'parameter':k,'value':json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v} for k,v in method.items()]
write_layer('local_method','None',{'parameter':'str','value':'str'},[(r,None) for r in notes])
def esc(x):return html.escape(str(x))
body=['<!doctype html><html lang="ru"><meta charset="utf-8"><title>Локальное поле Казани — НИР-3</title><style>body{font:16px/1.5 Arial;color:#263b41;max-width:1150px;margin:40px auto;padding:0 24px}h1,h2{color:#176c68}table{border-collapse:collapse;width:100%;margin:20px 0}th,td{padding:10px;text-align:left;border:1px solid #cad8d9}th{background:#edf4f2}.note{padding:16px;background:#fff6df}small{color:#50666b}</style><h1>Локальное поле Казани: подготовка пространственных данных</h1><p>27 октября 2026. Первичная кодировка с сохранёнными основаниями и очередью проверки.</p>',
 '<p>Опрос: 74 анкеты, основная группа — <b>73 человека</b>: 63 нынешних жителя, 8 бывших и 2 живущих рядом. Одна анкета человека, который никогда не жил в Казани, сохранена с отметкой исключения. Выгрузки от 14 и 27 октября содержат одинаковые ответы и не суммируются.</p>',
 '<p>Интервью: <b>6 отдельных случаев</b>, включая полевые записи Адель. Части и полная версия интервью Данилы считаются одним случаем. Ментальные карты: <b>3 участника</b>; PNG-копии и фотографии одной карты не увеличивают выборку. Все три участника картирования также представлены в материалах интервью. Эти выборки нельзя складывать как независимых людей.</p>',
 '<h2>Результат по источникам</h2><table><tr><th>Источник</th><th>Участники</th><th>Кодированные записи</th><th>Названные места</th><th>Объекты с точкой</th><th>Линейные места</th><th>Районы-полигоны</th><th>Гексагоны с привязками</th></tr>']
for s,r in groupdata.items():body.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (labels[s],r['sample_n'],r['coded_records'],r['places_n'],r['point_places'],r['linear_places'],r['broad_area_places'],r['positive_hexes']))+'</tr>')
body+=['</table><p>Кодированная запись — связь фрагмента ответа с местом и темой. Это не новый человек, не отдельное посещение и не единица популярности. Количество участников рассчитывается с удалением повторов внутри каждой темы.</p>',
 '<h2>Как читать гексагоны</h2><p>Использована существующая сетка 500 м в EPSG:32639. Названным самостоятельным объектам сопоставлены опорные точки, документированные в справочнике. Для улиц и набережной Нижнего Кабана сохранены реальные линии OSM. В ячейках отдельно записаны <code>pt_resp_n</code> и <code>ln_resp_n</code>. Итог <code>respond_n</code> — разные участники, назвавшие хотя бы один привязанный объект или линейное место; один участник не увеличивает его повторными словами.</p>',
 '<p class="note">Линейная привязка показывает протяжённость названного места. Она не доказывает прогулку или ощущение комфорта на каждом участке улицы. Оценка «Авиастроительного района» не распределяется по всем его гексагонам. Пустая ячейка означает отсутствие привязанных наблюдений в этих материалах, а не отсутствие местной жизни.</p>',
 '<h2>Пять блоков локального поля</h2><ol><li><b>Повторяемость:</b> число разных участников, назвавших место; отдельно выделены повторяющиеся места.</li><li><b>Использование:</b> повседневные места и прогулки / досуг / встречи разделены.</li><li><b>Восприятие:</b> явный комфорт, дискомфорт, избегание, «своё» и «чужое» кодируются раздельно. Знакомство не равно присвоению места. В опросе мало прямых данных о комфорте и идентичности; вопросы о причинах симпатии относятся к списку, а не гарантированно к каждому объекту.</li><li><b>Рекомендации:</b> основные, менее очевидные и потенциальные места сохранены как отдельные коды; на карте доступна общая группа рекомендаций.</li><li><b>Связи:</b> только прямо описанные последовательности, с указанием вида перемещения, если он назван. Совместное перечисление и порядок рисования маршрутом не считаются. Связи сохранены таблицей, без вымышленных прямых дорог.</li></ol>',
 '<h2>Туризм и интересы жителей</h2><p>Переполненность туристами, прямой туристический дискомфорт и нежелание повышать популярность места — три отдельных признака. Общие ответы о том, что туризм иногда мешает, не распространяются на все перечисленные места. Отсутствие жалобы не доказывает отсутствия конфликта. Эти данные пока дают основания для проверки локальной совместимости, а не готовую оценку допустимой нагрузки.</p>',
 '<h2>Что требует проверки</h2><p>В таблице геокодирования сохранены неуточнённые набережные, разные здания театра Камала без указания версии, сети кафе без филиала, широкие территории, внешние направления и объекты без подтверждённой координаты. Их значения не превращены в нули и не включены в мелкую сетку по произвольным точкам. В старых QGIS-проектах ментальных карт не удалось подтвердить сохранённые геометрии; использованы доступные изображения и полевые записи.</p>',
 '<p>Кодировка воспроизводится Python-скриптами и словарём. Это первая содержательная разметка, которую исследовательнице следует просмотреть по таблице оснований. Анализ тематической насыщенности и проверка согласованности независимыми кодировщиками не проводились. Показатели разных источников не сложены в общий индекс.</p>',
 '<h2>Файлы</h2><p>GeoPackage содержит слои трёх источников, сводки по гексагонам, реестр упоминаний, таблицы связей, состав выборки и методику. CSV открываются в Excel с разделителем «;». Контакты опроса и домашние координаты в результаты не включены. Исходные материалы не изменены.</p><small>Геометрии улиц и районов: © OpenStreetMap contributors, ODbL. Для общих с туристским полем объектов использованы ранее проверенные публичные координаты из актуального проекта.</small></html>']
(O/'Локальное_поле_отчет.html').write_text(''.join(body),encoding='utf-8')
dump('Сводка_для_проверки',{'method':method,'layers':fiona.listlayers(G),'evidence_count':len(E)})
print(json.dumps(groupdata,ensure_ascii=False,indent=2));print('OUTPUT',G)
