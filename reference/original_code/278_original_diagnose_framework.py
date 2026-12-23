import json,csv,math,sys,shutil,html,hashlib,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
import numpy as np
from shapely.geometry import shape,Polygon,mapping
from shapely.ops import transform,unary_union
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];OLD=R/'outputs/Казань_практики_горожан';OUT=R/'outputs/Казань_диагностика_каркаса';OUT.mkdir(exist_ok=True)
D=json.loads((OLD/'data.js').read_text(encoding='utf-8')[len('window.RESIDENT_ZONES='):-1]);objects=D['objects'];fs=D['hexes']['features']
L=json.loads(Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\files-mentioned-by-the-user-2026\outputs\Карта_локального_слоя_Казани_зоны_2026-12-08\data.json').read_text(encoding='utf-8'));Q={q['id']:q for q in L['survey_questions']};current={r['actor']for r in Q['sample_groups']['records']if r['group']=='Нынешние'}
aliases={sid:pid for pid,o in objects.items()for sid in o.get('source_object_ids',[pid])};aliases.update({'L1_868484cf08b8':'ekiyat','L1_b7332cc7a450':'library','L1_d395caa4c9f7':'chakchak','L1_e8bf93171e55':'tatderevnya','L1_67eded96fb41':'circus','L1_8004899949a1':'zoo'})
unmapped=[]
for r in Q['usual_routes']['records']:
 if r['actor']not in current or not r['answered']or not r['applicable']:continue
 for pl in r['places']:
  pid=aliases.get(pl['id'],pl['id'])
  if pid not in objects:unmapped.append(dict(actor=r['actor'],place=pl['name'],quote=r['text']));continue
  v=objects[pid]['resident_v6'];v['practice_actors'].append(r['actor']);v['evidence'].append(dict(place_id=pid,actor=r['actor'],source='survey',question='usual_routes',kind='practice',quote=r['text'],note='Место прямо названо в привычном маршруте; вся улица не считается точной траекторией человека.'))
for o in objects.values():
 v=o['resident_v6'];v['practice_actors']=sorted(set(v['practice_actors']));v['practice_n']=len(v['practice_actors']);v['practice_N']=len(current);v['practice_share']=v['practice_n']/len(current)
 o['types_previous']=o['types_v6'].copy();o['types_v6']=dict(influence=any(o.get(k)for k in ['O','K','U']),local=v['practice_n']>=2 or bool(v['value_actors']or v['protect_actors']),conflict=bool(v['tension_n']or v['review_n']))
 o['experience_context']=[]
E=json.loads(Path(r'C:\Users\Vlada\Documents\Codex\2026-12-05\new-chat-3\sites\kazan-tourism\dist\experience-data.json').read_text(encoding='utf-8'))
for e in E['evidence']:
 pid=aliases.get(e['place_id'],e['place_id'])
 if pid in objects:objects[pid]['experience_context'].append(dict(kind=e['aspect'],polarity=e['polarity'],quote=e['quote'],url=e['url'],review_id=e['review_id']))
comparison=[]
for f in fs:
 p=f['properties'];before=p['zone_status'].copy();p['previous_status']=before;p['signal_types']=[];obs=[objects[i]for i in p['object_ids']];p['local_priority']=any(o['types_v6']['local']for o in obs);p['connector_role']=p['in_framework']and p.get('status')=='connector'
 p['zone_status']={k:'none'for k in before}
 for k in ['influence','local','conflict']:
  if any(o['types_v6'][k]for o in obs):p['zone_status'][k]='confirmed'
 p['potential_role']=[]
 if p['connector_role']:p['potential_role'].append('Существующая расчётная связь каркаса; не доказательство фактического туристского потока')
 if not p['in_framework']and not p['local_priority']:
  if p['resource_ids']:p['potential_role'].append('Внешний ресурс: доступность и готовность указаны отдельно')
  if p.get('bridge')and p['bridge']['valid']:p['potential_role'].append('Возможность короткой связи между участками каркаса')
  if p.get('chains'):p['potential_role'].append('Внешняя цепочка связи: полное время приведено в карточке')
 if p['potential_role']:p['zone_status']['potential']='confirmed'
 p['restriction_basis']=[]
 if (p.get('water_pct')or 0)>=50:p['restriction_basis'].append('Вода не менее половины ячейки: ограничение сплошной сухопутной связи')
 if p.get('network_break')is True:p['restriction_basis'].append('Путь до каркаса не найден в используемом графе; полноту сети нужно проверить')
 if p['restriction_basis']:p['zone_status']['restriction']='confirmed'
 p['planning_rule']='Сохранять зафиксированные местные практики и значимые качества; в этом проекте новые туристские аттракторы и увеличение потока не предлагаются'if p['local_priority']else'Оценивать решения по доступности, сервисам и описанным помехам; отсутствие жалоб не доказывает совместимость'
 p['zone_types']=[k for k,s in p['zone_status'].items()if s=='confirmed'];p['confirmed_types']=p['zone_types'].copy();p['preliminary_types']=[]
 p['local_object_ids']=[o['id']for o in obs if o['types_v6']['local']];p['conflict_object_ids']=[o['id']for o in obs if o['types_v6']['conflict']]
 p['thresholds']=dict(tourist_any_source_min=1,practice_people_min=2,direct_value_or_protection_min=1,tension_min=1,practice_den=len(current),water_cover_min_pct=50)
 p['diagnostic_advantages']=[label for k,label in [('food','В реестре найдено питание до 10 минут'),('wc','В реестре найден туалет с открытым доступом до 10 минут'),('rest','В реестре найдено место отдыха до 10 минут'),('stop','Остановка доступна до 10 минут')]if p.get('service_availability',{}).get(k)is True]
 p['diagnostic_needs']=[label for k,label in [('food','Проверить обеспечение питанием: в реестре не найдено до 10 минут'),('wc','Проверить туалет: в реестре не найден открытый до 10 минут'),('rest','Проверить места отдыха: в реестре не найдено до 10 минут'),('stop','Проверить связь с остановкой: расчёт превышает 10 минут')]if p.get('service_availability',{}).get(k)is False]
 if p.get('approach_difficulty'):p['diagnostic_needs'].append('Проверить подход: лестницы либо магистраль без зарегистрированного перехода')
 comparison.append(dict(hex_id=p['hex_id'],in_framework=p['in_framework'],before=before,after=p['zone_status']))
# The old grid and fixed geometry are preserved; sectors continue to have equal area.
tm=Transformer.from_crs(4326,32639,always_xy=True).transform;ll=Transformer.from_crs(32639,4326,always_xy=True).transform
src=(R/'work/rezone_residents.py').read_text(encoding='utf-8');exec(src[src.index('def sectors('):src.index('for f in features:\n p=f[\'properties\'];p[\'zone_parts\']')])
for f in fs:
 p=f['properties'];p['zone_parts']=sectors(f,p['zone_types']);p['confirmed_parts']=p['zone_parts'];default=p['zone_types'].copy()
 if not p['in_framework']and 'potential'in default and not p['resource_ids']and not(p.get('bridge')and p['bridge']['valid'])and p['chains']and all(c['walk_min']>15 for c in p['chains']):default.remove('potential')
 p['default_parts']=sectors(f,default)
D['meta'].update(labels=dict(influence='Туристское использование и восприятие',potential='Связи каркаса и потенциал улучшения',local='Практики и значимые места горожан',conflict='Нагрузка и напряжения',restriction='Ограничения пешей доступности'),practice_cut=2/67,review_cut=1,total_cells=len(fs),version='Диагностика всего существующего каркаса')
core=[f['properties']for f in fs if f['properties']['in_framework']];assert len(core)==352
assert all(p['zone_types']for p in core)
coverage=dict(before=sum(any(s in ['confirmed','preliminary','preliminary_chain']for s in p['previous_status'].values())for p in core),after=sum(bool(p['zone_types'])for p in core),total=352)
counts={k:dict(core=sum(k in p['zone_types']for p in core),all=sum(k in f['properties']['zone_types']for f in fs))for k in D['meta']['labels']};D['coverage']=coverage;D['counts']=counts
sens=[]
for reviews in [1,2,3,5,11]:
 for practice in [1,2,3,4]:
  for tension in [1,2,3]:
   sets={k:set()for k in D['meta']['labels']}
   for p in core:
    obs=[objects[i]for i in p['object_ids']]
    if any(o['O']or o['K']or len(o['U']or[])>=reviews for o in obs):sets['influence'].add(p['hex_id'])
    if any(o['resident_v6']['practice_n']>=practice or o['resident_v6']['value_actors']or o['resident_v6']['protect_actors']for o in obs):sets['local'].add(p['hex_id'])
    if any(o['resident_v6']['tension_n']>=tension or o['resident_v6']['review_n']>=tension for o in obs):sets['conflict'].add(p['hex_id'])
    for k in ['potential','restriction']:
     if k in p['zone_types']:sets[k].add(p['hex_id'])
   sens.append(dict(min_reviews=reviews,min_practice=practice,min_tension=tension,**{k:len(v)for k,v in sets.items()},covered=len(set.union(*sets.values()))))
def csvout(name,rows):
 if not rows:return
 with (OUT/name).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows([{k:json.dumps(v,ensure_ascii=False)if isinstance(v,(dict,list))else v for k,v in row.items()}for row in rows])
csvout('Гексагоны.csv',[dict(hex_id=p['hex_id'],in_framework=p['in_framework'],zones=p['zone_types'],object_ids=p['object_ids'],connection=p['potential_role'],advantages=p['diagnostic_advantages'],needs=p['diagnostic_needs'],services=p['service_availability'],restrictions=p['restriction_basis'],planning=p['planning_rule'])for p in(f['properties']for f in fs)])
csvout('Объекты_и_доли.csv',[dict(id=i,name=o['name'],official=len(o['O'])if o['O']is not None else None,commercial=len(o['K'])if o['K']is not None else None,reviews=len(o['U'])if o['U']is not None else None,practice=o['resident_v6']['practice_n'],practice_N=67,practice_share=o['resident_v6']['practice_share'],tension=o['resident_v6']['tension_n'],tension_N=67,tension_share=o['resident_v6']['tension_share'],negative_reviews=o['resident_v6']['review_n'],negative_share=None,zones=o['types_v6'])for i,o in objects.items()])
csvout('Чувствительность.csv',sens);csvout('Старая_и_новая_принадлежность.csv',comparison);csvout('Маршруты_без_точной_привязки.csv',unmapped)
(OUT/'data.js').write_text('window.RESIDENT_ZONES='+json.dumps(D,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
(OUT/'Гексагоны.geojson').write_text(json.dumps(D['hexes'],ensure_ascii=False),encoding='utf-8');(OUT/'Граница.geojson').write_text(json.dumps(D['boundary'],ensure_ascii=False),encoding='utf-8')
for name in ['index.html','style.css']:shutil.copy2(OLD/name,OUT/name)
shutil.copytree(OLD/'vendor',OUT/'vendor',dirs_exist_ok=True)
app=(OLD/'app.js').read_text(encoding='utf-8');app='\n'.join(line for line in app.splitlines()if not line.strip().startswith("$('legend').innerHTML+="))
app=app.replace("dashArray:pp.some(q=>p.zone_status[q.zone]!=='confirmed')?'3 3':null","dashArray:null").replace("dashArray:'4 4'","dashArray:null").replace("dashArray:'3 6'","dashArray:null").replace("dashArray:'6 3'","dashArray:null")
app=app.replace('— сейчас 4 человека','— сейчас 2 человека').replace('Порог выраженности:','Порог повторяемости:').replace('Рекомендации гостям не отменяют местную значимость.','В показатель практик теперь включены и привычные маршруты. Рекомендации гостям не отменяют местную значимость.').replace('; порог ${fmt(D.meta.review_cut,0)}','; достаточно одного любого источника').replace('За границей каркаса','За границей каркаса — контекст диагностики')
app=app.replace("if(p.signal_types.length)h+=", "if(false)h+=")
extra="""h+='<h3>Преимущества по используемым данным</h3>'+(p.diagnostic_advantages.length?p.diagnostic_advantages.map(x=>'<p>'+esc(x)+'</p>').join(''):'<p>Преимущества по этим показателям не подтверждены; это не доказывает их отсутствия.</p>')+'<h3>Потребности проверки и улучшения</h3>'+(p.diagnostic_needs.length?p.diagnostic_needs.map(x=>'<p>'+esc(x)+'</p>').join(''):'<p>Расчётных дефицитов по этим показателям не выделено; неизвестные значения проверяются отдельно.</p>');if(p.potential_role.length)h+='<h3>Роль связи / потенциала</h3>'+p.potential_role.map(x=>'<p>'+esc(x)+'</p>').join('');"""
app=app.replace("h+='<h3>Места и основания</h3>'",extra+"\n h+='<h3>Места и основания</h3>'")
app=app.replace("function parts(p){return", "function parts(p){if(!p.in_framework&&!$('outside').checked)return [];return")
app=app.replace("const p=f.properties,pp=parts(p);", "const p=f.properties,pp=parts(p);if(!p.in_framework&&!$('outside').checked)continue;")
app=app.replace("const p=f.properties;$('detail').hidden=false;", "const p=f.properties;if(!p.in_framework&&!$('outside').checked){$('outside').checked=true;render();}$('detail').hidden=false;")
app=app.replace("['mode','signals','heritage','links','numbers']", "['mode','outside','signals','heritage','links','numbers']")
experience="""<details><summary>Другие условия посещения и положительные качества</summary>${o.experience_context.map(e=>'<p class="note">'+esc(e.kind)+' · '+esc(e.polarity==='negative'?'Описанная проблема':'Положительное качество')+'</p><blockquote>'+esc(e.quote)+'</blockquote><a href="'+esc(e.url)+'" target="_blank" rel="noopener">Исходный отзыв</a>').join('')||'<p>Отобранных оценочных фрагментов нет.</p>'}<p class="note">Это выборочные свидетельства; их доля в полном корпусе и актуальность для нынешнего состояния не установлены.</p></details>"""
app=app.replace('<details><summary>Другие городские проблемы',experience+'<details><summary>Другие городские проблемы')
(OUT/'app.js').write_text(app,encoding='utf-8')
index=(OUT/'index.html').read_text(encoding='utf-8');index=index.replace('<title>Казань · практики горожан</title>','<title>Казань · диагностика всего каркаса</title>').replace('Сохранение местных практик · версия 10.12.2026','Диагностика всего существующего каркаса · 10.12.2026')
index=index.replace('<label><input id="signals" type="checkbox" checked> Единичные сигналы — пунктиром</label>','<input id="signals" type="checkbox" hidden>')
index=index.replace('<input id="signals" type="checkbox" hidden>','<label><input id="outside" type="checkbox"> Внешний контекст и кандидаты</label><input id="signals" type="checkbox" hidden>')
index=index.replace('Зоны и короткие кандидаты','Все основания и короткие внешние связи').replace('Только основные зоны','Все назначенные зоны').replace('Пять пересекающихся зон','Пять признаков территории').replace('Выраженные практики','Практики').replace('Охра — приоритет сохранения местного использования в этом проекте','Охра — зафиксированное местное использование или значимость; приоритет сохранения в этом проекте')
index=index.replace('<p class="note">Равные сектора','<p class="note"><b>294 ячейки с объектными источниками; остальные 58 — расчётные связи. Все 352 ячейки каркаса имеют диагностическую характеристику.</b></p><p class="note">Равные сектора')
(OUT/'index.html').write_text(index,encoding='utf-8')
def table(headers,rows):return '<div class="scroll"><table><tr>'+''.join('<th>'+html.escape(str(x))+'</th>'for x in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x if x is not None else'неизвестно'))+'</td>'for x in row)+'</tr>'for row in rows)+'</table></div>'
rules=[['Туристское использование и восприятие','Минимум одно включение в официальный или коммерческий маршрут ИЛИ минимум один отзыв с упоминанием места.','Наличие источника не означает высокий поток; число источников и характер упоминания показаны отдельно.'],['Практики и значимые места горожан','Минимум два нынешних жителя называют место в повседневных местах или привычных маршрутах: сейчас около 3% из 67. Либо есть прямо привязанное высказывание о ценности / просьба не усиливать популярность.','Это зарегистрированная практика или ценностное свидетельство, не оценка любви всех жителей. Одна просьба о сохранении подписывается как одна.'],['Нагрузка и напряжения','Минимум одно прямо привязанное сообщение об избыточной туристской нагрузке, негативном скоплении, очереди, тесноте или помехе.','Одно сообщение не называется массовой проблемой; отдельно показаны авторы, источники и конкретный механизм. Общие неприятные впечатления без связи с нагрузкой не превращены в конфликт.'],['Связи каркаса и потенциал улучшения','Внутри границы — участок, уже включённый в исходный каркас как расчётная связь. Снаружи — документированный ресурс или рассчитанная возможность связи с отдельно указанными условиями.','Расчётная связь не приравнена к наблюдению туристского движения. При приоритете местных практик новые внешние туристские предложения не формируются.'],['Ограничения пешей доступности','Вода занимает не менее половины ячейки либо путь до каркаса не найден в используемом графе.','Два основания различаются в карточке; отсутствие пути может быть связано с неполнотой сети. Охранный статус — отдельный контекст проверки преобразований, не запрет посещения.']]
body='<h1>Диагностика существующего туристского каркаса</h1><p>Пять признаков отражают присутствие использования, местные практики, описанные помехи, роль связей и ограничения. Интенсивность и количество подтверждений не смешаны с самим наличием признака. Пунктирных категорий нет.</p><nav><a href="index.html">Карта</a> · <a href="Гексагоны.csv">Все показатели</a> · <a href="Чувствительность.csv">Чувствительность</a> · <a href="../Казань_практики_горожан/index.html">Предыдущая версия</a></nav>'
body+='<h2>Правила назначения</h2>'+table(['Признак','Условие','Что это позволяет утверждать'],rules)
body+='<h2>Охват исходного каркаса</h2><p>Граница из 352 ячеек и их геометрии сохранены. В прежней версии хотя бы одна зона была выделена в 153 ячейках (43,5%). При правиле наличия любого объектного источника выделены 294 ячейки (83,5%); 58 остальных имеют исходную роль расчётных связей. Поэтому все 352 ячейки получили характеристику на основании данных о месте либо исходной структуре каркаса. Это не подгонка всех ячеек под туристскую посещаемость: прямые свидетельства и расчётная функция различаются.</p>'
body+='<h2>Число ячеек</h2>'+table(['Признак','В границе из 352','Во всём расчётном наборе'],[[D['meta']['labels'][k],v['core'],v['all']]for k,v in counts.items()])+'<p>Признаки пересекаются; числа не складываются. Внешние цепочки не расширяют фиксированную границу. Расчётный набор содержит 867 ячеек; за его пределами зоны не назначались.</p>'
body+='<h2>Почему выбран низкий порог туристского присутствия</h2>'+table(['Минимум отзывов при альтернативе любому маршруту','Ячеек туристского присутствия','Доля каркаса'],[[n,next(s['influence']for s in sens if s['min_reviews']==n),f"{100*next(s['influence']for s in sens if s['min_reviews']==n)/352:.1f}%"]for n in [1,2,3,5,11]])+'<p>Цель — выявить наличие туристского использования и восприятия, включая самостоятельные посещения. Для этого одно документированное упоминание является основанием присутствия; верхние перцентили пригодны для выделения выраженности, но скрывают слабые и специализированные участки при использовании как фильтра входа.</p>'
body+='<h2>Что изменено в практике горожан</h2><p>К вопросам о частых, известных и досуговых местах добавлены привычные маршруты. Один человек считается один раз на место. Булак теперь имеет два упоминания маршрута и попадает в местные практики. Неточные названия и траектории не перенесены автоматически на соседние места. Порог двух ответов — минимальная повторяемость; прямые просьбы о сохранении сохраняют собственный смысл и число авторов.</p><p>Новая зона не называется «выраженной»: изменение названия соответствует изменению измеряемого явления. В карточках остаются абсолютные числа и доли упоминаний среди 67 участников. Проценты не являются долями всех горожан или всех пользователей места. Отзывы и интервью с анкетами не суммируются.</p>'
body+='<h2>Преимущества и потребности каждой ячейки</h2><p>Для всех ячеек в карточке показаны доступность питания, туалета с открытым доступом, отдыха и остановки, расчётные затруднения подхода и условия преобразований. Истинное значение означает найденный в реестре сервис в расчётном бюджете 10 минут; ложное — сервис в реестре не найден в этом бюджете; неизвестное не подменяется дефицитом. Положительные и отрицательные фрагменты отзывов показаны дополнительно; их выборочный характер и неустановленная актуальность отмечены.</p>'
body+=table(['Показатель в 352 ячейках','Найдено / выполняется','Рассчитано','Неизвестно'],[[name,sum(p['service_availability'][k]is True for p in core),sum(p['service_availability'][k]is not None for p in core),sum(p['service_availability'][k]is None for p in core)]for k,name in [('food','Питание до 10 минут'),('wc','Открытый туалет до 10 минут'),('rest','Отдых до 10 минут'),('stop','Остановка до 10 минут')]])
body+='<h2>Проверка порогов</h2><p>Сопоставлены 60 комбинаций: минимум 1/2/3/5/11 отзывов, 1/2/3/4 упоминания практик и 1/2/3 сигнала напряжения. Полная таблица сохранена в CSV. Выбранные пороги — авторские операциональные правила, не нормативы из литературы. Полный охват достигается благодаря учёту исходных связующих участков, а не утверждению об одинаковой полноте наблюдений.</p>'
body+='<h2>Источники и преемственность с НИР</h2><p>Разделение практики, ценности, восприятия и предпочтений изменений опирается на источники, ранее разобранные в НИР-1 и НИР-2, и исследования картирования опыта жителей. Библиография и пояснения к каждому источнику сохранены в <a href="../Казань_практики_горожан/Методика.html">методическом отчёте предыдущей версии</a>; числовые правила предыдущего отчёта заменены правилами этой страницы.</p><p><a href="https://publications.hse.ru/books/94383138">А.В. Стрельникова — пространственные практики и жизненные траектории</a>; <a href="https://publications.hse.ru/pubs/share/direct/456951612.pdf">Ваньке, Полухина, Стрельникова — сочетание полевых методов</a>; <a href="https://participatorymapping.org/wp-content/publications/japg_review.pdf">Браун и Кюття — раздельное картирование практик, опыта, ценностей и предпочтений</a>. Ни один из этих источников не требует равных площадей зон или не даёт готовых порогов для Казани.</p>'
body+='<h2>Оставшиеся ограничения данных</h2><p>Не все названия имеют самостоятельную проверенную геометрию: Право-Булачная улица и ЖК УНО требуют отдельного сопоставления. Упоминание «нового зоопарка» в исходной кодировке находится в общей записи зооботанического сада; без перепроверки оно не переносится между площадками. Доли негативных отзывов и фактическая пропускная способность не установлены. Эти вопросы не скрыты полной цветовой классификацией.</p><p>Равные сектора показывают только принадлежность к нескольким признакам; положение сектора не локализует явление внутри ячейки. Общее высказывание о парке не становится отдельным независимым ответом на каждый его гексагон.</p>'
body+='<h2>Файлы</h2>'+''.join('<p><a href="'+n+'">'+n+'</a></p>'for n in ['Гексагоны.csv','Объекты_и_доли.csv','Чувствительность.csv','Старая_и_новая_принадлежность.csv','Маршруты_без_точной_привязки.csv','Проверка.json'])
css='body{max-width:1180px;margin:32px auto;padding:24px;font:16px/1.65 Arial;color:#253c49;background:#f8faf8}h1{font-size:29px}h2{font-size:22px;margin-top:38px}a{color:#2c6679}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;background:white;font-size:13px}th,td{padding:12px;text-align:left;vertical-align:top;border-bottom:1px solid #dfe6e3}th{background:#edf1ee}'
(OUT/'Методика.html').write_text('<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Диагностика всего каркаса — правила</title><style>'+css+'</style>'+body+'</html>',encoding='utf-8')
# Export checks and a portable map. The old map remains unchanged.
assert D['boundary']==json.loads((OLD/'Граница.geojson').read_text(encoding='utf-8'))
for f in fs:
 p=f['properties'];assert not p['signal_types'];g=transform(tm,shape(f['geometry']))
 for field in ['zone_parts','default_parts']:
  parts=p[field]
  if not parts:continue
  geometries=[transform(tm,shape(x['geometry']))for x in parts];assert abs(unary_union(geometries).area-g.area)<.01;assert all(abs(gg.area-g.area/len(parts))<.01 for gg in geometries)
assert objects['bulak']['resident_v6']['practice_n']==2
for i in ['station','zoo','zambezi','left_bulak','bulak']:assert objects[i]['types_v6']['influence']
(OUT/'Проверка.json').write_text(json.dumps(dict(boundary_preserved=True,equal_area_sectors=True,no_dashed_signal_contours=True,coverage=coverage,counts=counts,case_objects_verified=True,unique_people_per_place=True),ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,OUT/'Расчёт_и_публикация.py')
standalone=index.replace('<link rel="stylesheet" href="vendor/leaflet.css">','<style>'+(OUT/'vendor/leaflet.css').read_text(encoding='utf-8')+'</style>').replace('<link rel="stylesheet" href="style.css">','<style>'+(OUT/'style.css').read_text(encoding='utf-8')+'</style>')
for n in ['vendor/leaflet.js','data.js','app.js']:standalone=standalone.replace('<script src="'+n+'"></script>','<script>'+(OUT/n).read_text(encoding='utf-8').replace('</script','<\\/script')+'</script>')
(OUT/'Казань_диагностика_каркаса.html').write_text(standalone,encoding='utf-8')
shutil.copytree(OLD,OUT/'Предыдущая_версия',dirs_exist_ok=True)
# The bibliography link is local in the portable bundle.
report=OUT/'Методика.html';report.write_text(report.read_text(encoding='utf-8').replace('../Казань_практики_горожан/Методика.html','Предыдущая_версия/Методика.html').replace('../Казань_практики_горожан/index.html','Предыдущая_версия/index.html'),encoding='utf-8')
with zipfile.ZipFile(R/'outputs/Казань_диагностика_каркаса_комплект.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in OUT.rglob('*'):
  if f.is_file():z.write(f,Path(OUT.name)/f.relative_to(OUT))
print(json.dumps(dict(coverage=coverage,counts=counts,bulak_practice=objects['bulak']['resident_v6']['practice_n']),ensure_ascii=False))
