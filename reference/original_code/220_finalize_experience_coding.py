import json,csv,re,hashlib,shutil
from pathlib import Path
from collections import defaultdict,Counter
W=Path(__file__).parent;OUT=W.parent/'outputs/Оценки_туристского_опыта_Казани_2026-12-08';R=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';DIST=W.parent/'sites/kazan-tourism/dist'
rows=json.loads((OUT/'Оценочные_единицы_кандидаты.json').read_text(encoding='utf-8'));pending=json.loads((OUT/'Оценки_требующие_уточнения.json').read_text(encoding='utf-8'));groups=json.loads((W/'positive_experience_groups.json').read_text(encoding='utf-8'));D=json.loads((DIST/'data.json').read_text(encoding='utf-8'))
with open(R/'sources/Реестр_570.csv',encoding='utf-8-sig') as f:reviews={r['id']:r for r in csv.DictReader(f)}
ledger=json.loads((R/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'));loc={(r['source_id'],r['place_id']):r for r in ledger}
def groupkey(r):return (r['review_id'],r['quote_start'],r['quote_end'],r.get('place_id'))
# Each of the 299 explained-positive sentence groups was read by the assistant;
# unresolved target changes and comparisons are withheld rather than projected onto a nearby landmark.
rejected_groups={3,6,8,14,17,18,20,21,22,26,34,35,36,38,44,49,50,51,52,55,65,72,75,78,81,83,89,91,96,97,99,101,102,103,107,109,110,112,114,118,119,120,121,130,131,136,138,139,145,151,160,161,163,170,173,174,180,182,184,186,194,195,198,207,208,212,213,214,224,227,229,232,233,234,235,241,246,248,250,251,256,263,264,265,268,270,273,276,280,286,291,292,293,295}
reject_keys={groupkey(groups[i][0]) for i in rejected_groups}
recode_keys={groupkey(groups[164][0]):('content','Содержание посещения и занятия'),groupkey(groups[238][0]):('content','Содержание посещения и занятия')}
# Reject clear idioms, comparisons, wrong targets and non-weather properties of an artwork.
reject_units={'31b894060c25813c','3f2d109cd9408187','dbc9d8af45ea4fd2','fc90af2242afa7bf','9dfbe5bf53555796','dd84dbeaea15b722','2d988a6219f99b6f','b68329b36874d78d','877a4a4749be6da3','c7302a56d94c595c','d1ec992ccd31147e','8879081736d276e0'}
accepted=[];withheld=[]
for r in rows:
 if groupkey(r) in reject_keys or r['evidence_id'] in reject_units:
  r['withheld_reason']='После контекстной проверки оценка относится к другому объекту / сравнению / общей характеристике либо выражение не является указанной оценкой';withheld.append(r);continue
 if not r['explained']:
  r['withheld_reason']='Общая реакция без достаточно конкретного аспекта или основания; не нанесена как объяснённая оценка';withheld.append(r);continue
 if groupkey(r) in recode_keys:r['aspect'],r['aspect_label']=recode_keys[groupkey(r)]
 if r['evidence_id']=='0b1098403e299f76':r['polarity']='negative';r['review_note']='Автор прямо пишет «раздражает многолюдностью»'
 if r['evidence_id'] in {'e82d6a1be7360935','25a56372c883a75d'}:r['polarity']='condition';r['review_note']='Описанное ограничение / событие; отрицательная эмоция не приписывается автоматически'
 if r['aspect']=='queue' and r['polarity']=='positive' and not re.search(r'плюс|порад|хочется|понрав|класс|удоб',r['context_quote'],re.I):r['polarity']='condition'
 # Reclassify lexical "увидел"/"видный" as an observation, not a panorama.
 if r['aspect']=='views' and not re.search(r'(?<!\w)(?:вид(?:ы|а|у|ом|ов|ами|ах)?|панорам\w*)(?!\w)',r['quote'],re.I):r['aspect']='beauty';r['aspect_label']='Привлекательность и атмосфера'
 accepted.append(r)
# Additional context-checked evidence. Every explicit target must exist in that review's localization ledger.
manual_targets={
 '93083c8b5f5f1dec':('chasha','Территория у центра семьи «Казан», не вся Казанка'),
 '9866ea9a44149eaa':('chasha','Смотровая площадка центра: ремонтные работы'),
 '395375d647bf687f':('park_millennium','Автор связывает впечатление о парке с жарой'),
 'd109cf53bf61c9fc':('park_millennium','Нехватка тени в парке'),
 '3c4199840c1fab83':('bell_tower','Лестница к смотровой колокольни'),
 '05fa402298157385':('gorky','Покрытие у поющих фонтанов; не вся территория парка'),
 '6d107a78bef357ac':('chasha','Смотровая площадка закрыта на реставрацию'),
 'bdfbe7945361f4a9':('bell_tower','Лестницы на колокольне'),
 'f4353bb15ccd5d75':('chasha_shore','Набережная возле центра семьи, нехватка скамеек'),
 '4209cf9892c11f34':('chasha','Ремонт и закрытая смотровая площадка'),
 '8517edc3cff2b6d0':('kremlin','Лестница неуточнённой смотровой башни внутри Кремля; точная башня не установлена'),
 'f66439e4b624ac3a':('annunciation','Не удалось попасть в Благовещенский собор во время ремонта'),
 '7eb3993cdd2f7d43':('chakchak','Автор сопоставляет стоимость с длительностью и содержанием экскурсии'),
 'f6c61b539ea0924a':('islam_museum','Оценка полной стоимости посещения музея исламской культуры'),
 '20ddd0de69426307':('water_riviera','Очереди и плотность посетителей в аквапарке'),
 '50813c997d45a477':('baumana','Стоимость сладостей в магазинах на улице, не все услуги улицы'),
 '408a8904feceb8f7':('chasha','Стоимость напитков на смотровой площадке'),
 'f14c6797706586bd':('water_riviera','Стоимость посещения и многолюдность'),
 '4d60be376963f2d4':('water_riviera','Очереди на горки'),
 '4208b457863ed19e':('water_riviera','Стоимость посещения'),
 '3a8344c3ddea54b9':('social_museum','Стоимость билета и отсутствие льгот'),
}
for r in pending:
 if r['evidence_id'] not in manual_targets:continue
 pid,note=manual_targets[r['evidence_id']];source=loc.get((r['review_id'],pid))
 if not source or source['state']!='mapped':continue
 text=reviews[r['review_id']]['text'];a=r['quote_start'];b=r['quote_end'];r=dict(r);r.update(place_id=pid,place_name=source['name'],hex_ids=source['hex_ids'],location_state='mapped',explained=True,review_note=note,context_quote=text[max(0,a-600):min(len(text),b+100)],context_start=max(0,a-600),method='explicit source statement; assistant checked expanded context and named target')
 accepted.append(r)
# Price comparison: the quoted Kremlin souvenir prices are higher, not lower.
r=dict(groups[14][0]);r.update(evidence_id=hashlib.sha256((r['evidence_id']+'-negative-comparison').encode()).hexdigest()[:16],polarity='negative',basis='самые дорогие',explained=True,review_note='Сувениры на территории Кремля, а не стоимость всех посещений Кремля');r['basis_start']=reviews[r['review_id']]['text'].find(r['basis'],r['quote_start'],r['quote_end']);r['basis_end']=r['basis_start']+len(r['basis']);accepted.append(r)
# Deduplicate synonymous lexical matches at sentence / aspect / polarity level.
unique={}
for r in accepted:
 key=(r['review_id'],r['quote_start'],r['quote_end'],r['place_id'],r['aspect'],r['polarity'])
 if key not in unique:unique[key]=r
accepted=list(unique.values())
for r in accepted:
 # Context describes what the quotation says, never publication-date-derived visit season.
 text=r['context_quote'];r['seasons']=[name for name,pattern in [('Зима',r'зим\w*|январ\w*|феврал\w*|декабр\w*|новогод\w*'),('Весна',r'весн\w*|марте|апрел\w*|мае|майск\w*'),('Лето',r'летом|летн\w*|июн\w*|июл\w*|август\w*'),('Осень',r'осен\w*|сентябр\w*|октябр\w*|ноябр\w*')] if re.search(r'(?<!\w)(?:'+pattern+r')(?!\w)',text,re.I)]
 r['activities']=[name for name,pattern in [('Прогулка',r'гуля\w*|прогул\w*|прошл\w*|пешеход\w*'),('Осмотр',r'осмотр\w*|посмотр\w*|любова\w*|вид\w*'),('Экскурсия / экспозиция',r'экскурси\w*|экспозиц\w*|экспонат\w*'),('Питание',r'поел\w*|поесть|обед\w*|ужин\w*|блюд\w*|вкусн\w*'),('Подъём / смотровая',r'подъем\w*|подъём\w*|подним\w*|лестниц\w*|смотров\w*'),('Размещение',r'номер\w*|отел\w*|гостиниц\w*|ночев\w*|ночёв\w*')] if re.search(pattern,text,re.I)]
 r['author_verified']=False;r['coding_status']='Кодирование и контекстная проверка ассистентом; независимая авторская проверка не выполнена'
 r['reason_kind']='Явная причинная формулировка в цитате' if re.search(r'из-за|потому что|так как|в связи с|поэтому',r['quote'],re.I) else 'Названный признак / условие; причинность не устанавливается'
 r['geo_scope']='Высказывание об объекте или его части; точка условно представляет объект, не точный путь автора'
 assert r['quote']==reviews[r['review_id']]['text'][r['quote_start']:r['quote_end']]
 assert r['basis_start']>=0 and r['basis']==reviews[r['review_id']]['text'][r['basis_start']:r['basis_end']],r
 assert r['place_id'] in D['objects']
(OUT/'Оценки_для_карты.json').write_text(json.dumps(accepted,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'Отведённые_после_контекстной_проверки.json').write_text(json.dumps(withheld,ensure_ascii=False,indent=2),encoding='utf-8')
used={r['evidence_id'] for r in accepted};pending=[r for r in pending if r['evidence_id'] not in used];(OUT/'Оценки_требующие_уточнения.json').write_text(json.dumps(pending,ensure_ascii=False,indent=2),encoding='utf-8')
meta={'corpus_reviews':570,'mapped_evidence_units':len(accepted),'mapped_unique_reviews':len({r['review_id'] for r in accepted}),'mapped_places':len({r['place_id'] for r in accepted}),'polarity':dict(Counter(r['polarity'] for r in accepted)),'pending_units':len(pending),'withheld_units':len(withheld),'assistant_checked_positive_sentence_groups':299,'author_independent_validation':False,'coverage_note':'Консервативное кодирование явных аспектов; не исчерпывающая ручная разметка всех оценок корпуса; отсутствие кода не означает отсутствие мнения','framework_unchanged':True}
data={'meta':meta,'evidence':accepted,'aspects':dict(sorted({r['aspect']:r['aspect_label'] for r in accepted}.items()))}
(OUT/'Итоги_кодирования.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8');(DIST/'experience-data.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8');(DIST/'experience-data.js').write_text('window.KAZAN_EXPERIENCE='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
print(json.dumps(meta,ensure_ascii=False))
