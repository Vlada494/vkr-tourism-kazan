import json,csv,re,hashlib
from pathlib import Path
from collections import defaultdict,Counter
# Use the documented narrow lexical rules; reconstruct sentence-level attribution independently.
W=Path(__file__).parent;R=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';OUT=W.parent/'outputs/Оценки_туристского_опыта_Казани_2026-12-08'
rules=json.loads((OUT/'Кодировочник_правила.json').read_text(encoding='utf-8'))
with open(R/'sources/Реестр_570.csv',encoding='utf-8-sig') as f:reviews=list(csv.DictReader(f))
with open(R/'sources/Все_свидетельства_M.csv',encoding='utf-8-sig') as f:witnesses=list(csv.DictReader(f))
ledger=json.loads((R/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'));loc={(r['source_id'],r['place_id']):r for r in ledger};byreview=defaultdict(list)
for w in witnesses:byreview[w['review_id']].append(w)
compiled=[(r['aspect'],r['label'],r['polarity'],re.compile(r'(?<!\w)(?:'+r['pattern']+r')(?!\w)',re.I)) for r in rules]
rows=[];pending=[];seen=set()
for review in reviews:
 rid=review['id'];text=review['text'];ws=byreview[rid]
 # Sentence boundaries, preserving exact offsets; don't split a recognized place surface.
 bounds=[0]
 for m in re.finditer(r'\n+|[.!?]+(?=\s|$)',text):
  if not any(int(w['start'])<m.end()<int(w['end']) for w in ws):bounds.append(m.end())
 bounds.append(len(text));bounds=sorted(set(bounds));sentences=[]
 for a,b in zip(bounds,bounds[1:]):
  while a<b and text[a].isspace():a+=1
  while b>a and text[b-1].isspace():b-=1
  if a<b:sentences.append((a,b,text[a:b]))
 for si,(a,b,sentence) in enumerate(sentences):
  if len(sentence)>1200:continue
  entities={w['object_id'] for w in ws if int(w['start'])<b and int(w['end'])>a}
  inherited=False;context=sentence;ctxstart=a
  if not entities and si>0 and re.match(r'(?:там|здесь|очень|он\b|она\b|его\b|ее\b|это\b|при этом|внутри|вход|вокруг|территори|лестниц|билет|цены|стоимость|сотрудник|персонал|однако|но\b|зато)',sentence,re.I):
   pa,pb,ps=sentences[si-1]
   prev={w['object_id'] for w in ws if int(w['start'])<pb and int(w['end'])>pa}
   if len(prev)==1 and a-pb<6 and len(ps)<500 and '\n\n' not in text[pb:a]:entities=prev;inherited=True;ctxstart=pa;context=text[pa:b]
  for aspect,label,pol,rx in compiled:
   for m in rx.finditer(sentence):
    prefix=sentence[max(0,m.start()-35):m.start()].lower();tail=sentence[m.end():m.end()+45].lower();low=sentence.lower().replace('ё','е');polarity=pol;basis=m.group();key=(rid,a+m.start(),a+m.end(),aspect,polarity)
    if key in seen:continue
    seen.add(key)
    if pol=='positive' and re.search(r'(?:не|нет|без|ни)\s+(?:очень\s+)?$',prefix):continue
    if pol=='negative' and re.search(r'(?:не|нет|без)\s+$',prefix) and aspect not in {'rest','toilet','hours'}:continue
    if aspect=='food':
     if re.search(r'вкусно и точк',low):continue
     if re.search(r'вежлив|доброжелательн',basis,re.I) and not re.search(r'персонал|сотрудник|официант|обслужив',low):continue
    if aspect=='rest' and re.search(r'сувенир|торгов|магазин',low):continue
    if aspect=='cleanliness' and pol=='negative':
     if re.search(r'никако\w*|нигде|ни един\w*',prefix) or re.search(r'отсутств|нет|не было|не примет|не замет',tail):polarity='positive'
     if re.search(r'заброш',basis,re.I) and not re.search(r'не понрав|неприят|порт|уныл|ужас|плох|печал',low):polarity='condition'
    if aspect=='queue' and pol=='negative' and re.search(r'толп|многолюд',basis,re.I) and not re.search(r'ужас|не понрав|не подойти|меша|невозмож|слишком|не протолк|не комфорт|некомфорт|неприят|давк|не говоря',low):polarity='condition'
    if aspect=='beauty' and re.search(r'вид\w*|панорам\w*',low):aspect2,label2='views','Виды и панорамы'
    else:aspect2,label2=aspect,label
    # Unexplained general reaction is retained but separated from specific named conditions.
    explained=aspect2 not in {'beauty','content'}
    if aspect2=='beauty':explained=bool(re.search(r'здани|архитект|дом\w*|храм|мечет|собор|подсвет|памятник|скульптур|фонтан|интерьер|фасад|клумб|цвет',low))
    if aspect2=='content':explained=bool(re.search(r'экспонат|экспозиц|экскурси|рассказ|коллекци|аттракцион|истори|проводник|гид|представлен|спектакл',low))
    if aspect2=='content' and re.search(r'разочаров',basis,re.I) and not re.search(r'потому|из-за|так как|\bиз за\b|а именно',low):explained=False
    seasons=[]
    for name,pattern in [('Зима',r'зим\w*|январ\w*|феврал\w*|декабр\w*|новогод\w*'),('Весна',r'весн\w*|марте|апрел\w*|мае|майск\w*'),('Лето',r'летом|летн\w*|июн\w*|июл\w*|август\w*'),('Осень',r'осен\w*|сентябр\w*|октябр\w*|ноябр\w*')]:
     if re.search(r'(?<!\w)(?:'+pattern+r')(?!\w)',context,re.I):seasons.append(name)
    contexts=[name for name,pattern in [('Вечер / ночь',r'вечер|ноч\w*|темн\w* время'),('С детьми',r'ребен|ребён|дет[ьи]|доч[ьи]|сын\w*'),('Дождь',r'дожд\w*'),('Снег / лёд',r'снег\w*|снеж\w*|лед\w*|лёд\w*|скольз\w*'),('Жара',r'жарк\w*|жара|жару'),('Выходные',r'выходн\w*') ] if re.search(pattern,context,re.I)]
    record={'evidence_id':hashlib.sha256((rid+':'+str(a+m.start())+':'+aspect2+':'+polarity).encode()).hexdigest()[:16],'review_id':rid,'quote':sentence,'quote_start':a,'quote_end':b,'context_quote':context,'context_start':ctxstart,'basis':basis,'basis_start':a+m.start(),'basis_end':a+m.end(),'aspect':aspect2,'aspect_label':label2,'polarity':polarity,'explained':explained,'seasons':seasons,'contexts':contexts,'place_ids':sorted(entities),'inherited':inherited,'url':review['url'],'review_title':review['title'],'method':'explicit lexical feature with sentence-level place attribution; conservative automatic coding'}
    if len(entities)==1:
     pid=next(iter(entities));source=loc.get((rid,pid),{});record.update(place_id=pid,place_name=source.get('name',next((w['object'] for w in ws if w['object_id']==pid),pid)),hex_ids=source.get('hex_ids',[]),location_state=source.get('state','no_pair'))
     if source.get('state')=='mapped':rows.append(record)
     else:record['pending_reason']='location_not_confirmed';pending.append(record)
    else:record['pending_reason']='multiple_places_in_sentence' if entities else 'no_explicit_place';pending.append(record)
(OUT/'Оценочные_единицы_кандидаты.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'Оценки_требующие_уточнения.json').write_text(json.dumps(pending,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'mapped_candidate_units':len(rows),'pending_units':len(pending),'unique_mapped_sentences':len({(r['review_id'],r['quote_start'],r['quote_end']) for r in rows}),'mapped_reviews':len({r['review_id'] for r in rows}),'polarity':dict(Counter(r['polarity'] for r in rows))},ensure_ascii=False))
