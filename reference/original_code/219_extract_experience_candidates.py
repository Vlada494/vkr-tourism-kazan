import json,csv,re,hashlib
from pathlib import Path
from collections import defaultdict,Counter
W=Path(__file__).parent;R=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';OUT=W.parent/'outputs/Оценки_туристского_опыта_Казани_2026-12-08'
with open(R/'sources/Реестр_570.csv',encoding='utf-8-sig') as f:reviews=list(csv.DictReader(f))
with open(R/'sources/Все_свидетельства_M.csv',encoding='utf-8-sig') as f:witnesses=list(csv.DictReader(f))
lookup={r['id']:r for r in reviews};ledger=json.loads((R/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'));loc={(r['source_id'],r['place_id']):r for r in ledger}
# Narrow explicit evidence patterns: each pair defines aspect, polarity, and a textual basis.
RULES=[
('beauty','Привлекательность и атмосфера','positive',r'красив\w*|прекрасн\w*|великолепн\w*|живописн\w*|потрясающ\w*|впечатляющ\w*|восхитительн\w*|уютн\w*|атмосферн\w*'),
('beauty','Привлекательность и атмосфера','negative',r'некрасив\w*|безобразн\w*|уродлив\w*|уныл\w*|неуютн\w*'),
('cleanliness','Чистота и состояние','positive',r'чисто|чистот\w*|ухоженн\w*|аккуратн\w*'),
('cleanliness','Чистота и состояние','negative',r'грязн\w*|мусор\w*|разрух\w*|заброшенн\w*|обшарпанн\w*'),
('rest','Отдых, скамейки и укрытия','negative',r'(?:нет|не хватает|мало|отсутств\w*)\s+(?:\w+\s+){0,3}(?:скаме\w*|лавоч\w*|тени|укрыти\w*)|негде (?:присесть|сесть|отдохнуть|спрятаться)|(?:скаме\w*|лавоч\w*)[^.!?]{0,30}(?:нет|не было|мало)|негде укрыться'),
('rest','Отдых, скамейки и укрытия','positive',r'(?:удобн\w*|много|достаточно|есть|установлены)\s+(?:\w+\s+){0,2}(?:скаме\w*|лавоч\w*|лежак\w*)|(?:скаме\w*|лавоч\w*|лежак\w*)[^.!?]{0,35}(?:удобн\w*|отдохнуть|посидеть)'),
('access','Подходы, движение и навигация','negative',r'трудно (?:найти|добираться|добраться|пройти)|сложно (?:найти|добираться|добраться|пройти)|неудобн\w*|неудобств\w*|непонятно.{0,20}(?:идти|найти|пройти)|нет (?:пандус\w*|указател\w*)|закрыт\w* подход\w*|не смогли (?:пройти|попасть)|скользк\w*'),
('access','Подходы, движение и навигация','positive',r'удобн\w* (?:располож\w*|добираться|добраться|подход\w*|переход\w*)|легко (?:найти|добраться|дойти)|доступн\w* для (?:коляс\w*|маломобильн\w*)'),
('queue','Очереди и многолюдность','negative',r'(?:огромн\w*|больш\w*|длинн\w*|долг\w*)\s+очеред\w*|очеред\w*[^.!?]{0,35}(?:час\w*|долг\w*)|толп\w*|слишком много (?:людей|народу)|не протолкнуться|многолюдн\w*'),
('queue','Очереди и многолюдность','positive',r'(?:без|нет|не было)\s+очеред\w*|(?:мало|немного)\s+(?:людей|народу)|немноголюдн\w*'),
('price','Стоимость посещения и услуг','negative',r'дороговат\w*|дорого|завышенн\w* цен(?:а|ы|у|е|ой|ами|ах|ам)?|цен(?:а|ы|у|е|ой|ами|ах|ам)?[^.!?]{0,25}(?:кусаются|высок\w*|завышенн\w*)|не стоит (?:своих|этих) денег'),
('price','Стоимость посещения и услуг','positive',r'недорого|недорог\w*|дешев\w*|приемлем\w* цен(?:а|ы|у|е|ой|ами|ах|ам)?|доступн\w* цен(?:а|ы|у|е|ой|ами|ах|ам)?|цен(?:а|ы|у|е|ой|ами|ах|ам)?[^.!?]{0,20}(?:приемлем\w*|доступн\w*|невысок\w*)'),
('content','Содержание посещения и занятия','positive',r'интересн\w* (?:экспозиц\w*|экскурси\w*|музе\w*|рассказ\w*|мест\w*)|(?:экспозиц\w*|экскурси\w*|музе\w*)[^.!?]{0,30}интересн\w*|познавательн\w*|увлекательн\w*'),
('content','Содержание посещения и занятия','negative',r'скучн\w*|неинтересн\w*|нечего (?:делать|смотреть)|не на что (?:смотреть|посмотреть)|разочарова\w*'),
('food','Питание и обслуживание','positive',r'вкусн\w*|вежлив\w*|доброжелательн\w*|быстро обслуж\w*'),
('food','Питание и обслуживание','negative',r'невкусн\w*|груб\w* персонал\w*|нагруб\w*|хамств\w*|хамил\w*|медленн\w* обслуж\w*'),
('toilet','Туалеты','negative',r'(?:нет|не было|отсутств\w*)\s+(?:\w+\s+){0,2}туалет\w*|туалет\w*[^.!?]{0,25}(?:грязн\w*|закрыт\w*|не нашли)|негде.{0,15}туалет'),
('toilet','Туалеты','positive',r'(?:чист\w*|бесплатн\w*|доступн\w*)\s+туалет\w*|туалет\w*[^.!?]{0,20}(?:чист\w*|бесплатн\w*)'),
('hours','Режим работы и ограничения','negative',r'(?:закрыт\w*|не работал\w*)[^.!?]{0,40}(?:музе\w*|вход\w*|парк\w*|площадк\w*|доступ\w*)|(?:музе\w*|вход\w*|парк\w*|площадк\w*)[^.!?]{0,30}(?:закрыт\w*|не работал\w*)'),
('weather','Погода и сезонные условия','negative',r'сильн\w* ветер|прониз\w* ветер|очень холодно|ужасно холодно|невыносим\w* жар\w*|скользк\w*|обледен\w*'),
]
compiled=[(key,label,pol,re.compile(r'(?<!\w)(?:'+pattern+r')(?!\w)',re.I)) for key,label,pol,pattern in RULES]
byquote=defaultdict(list)
for w in witnesses:byquote[(w['review_id'],int(w['quote_start']),int(w['quote_end']))].append(w)
candidates=[];unassigned=[]
# Also inspect a short paragraph governed by one explicitly named place.
# This supports contextual statements after the place name, without whole-review propagation.
byreview=defaultdict(list)
for w in witnesses:byreview[w['review_id']].append(w)
for rid,r in lookup.items():
 text=r['text']
 for m in re.finditer(r'[^\n]+',text):
  if len(m.group())>1200:continue
  ws=[w for w in byreview[rid] if int(w['start'])<m.end() and int(w['end'])>m.start()]
  if ws and len({w['object_id'] for w in ws})==1:byquote.setdefault((rid,m.start(),m.end()),ws)
for (rid,start,end),ws in sorted(byquote.items()):
 text=lookup[rid]['text'];quote=text[start:end]
 if len(quote)>1200:continue
 # Split only on explicit contrast / semicolons, retaining exact character offsets.
 splits=[0]+[m.end() for m in re.finditer(r';\s*|,?\s+(?:но|однако|зато)\s+',quote,re.I)]+[len(quote)]
 for lo,hi in zip(splits,splits[1:]):
  clause=quote[lo:hi];sl=start+lo;sh=start+hi
  entities={w['object_id'] for w in ws if int(w['start'])<sh and int(w['end'])>sl}
  # A single explicitly named place can govern a following contrast clause in the same sentence.
  inherited=False
  if not entities and len({w['object_id'] for w in ws})==1:entities={ws[0]['object_id']};inherited=True
  if not entities:continue
  matches=[]
  for key,label,pol,rx in compiled:
   for m in rx.finditer(clause):
    # Russian negation and lexical substrings must not invert a matched word.
    prefix=clause[max(0,m.start()-16):m.start()].lower()
    if m.start() and clause[m.start()-1].isalpha():continue
    if pol=='positive' and re.search(r'(?:не|нет|без|ни)\s+(?:очень\s+)?$',prefix):continue
    if pol=='negative' and re.search(r'(?:не|нет|без)\s+$',prefix) and key not in {'rest','toilet','hours'}:continue
    if key=='beauty' and re.search(r'вид\w*|панорам\w*',clause,re.I):key2,label2='views','Виды и панорамы'
    else:key2,label2=key,label
    matches.append({'aspect':key2,'aspect_label':label2,'polarity':pol,'basis':m.group(),'basis_start':sl+m.start(),'basis_end':sl+m.end()})
  if not matches:continue
  c={'review_id':rid,'start':sl,'end':sh,'quote':clause,'sentence_start':start,'sentence_end':end,'sentence':quote,'place_ids':sorted(entities),'inherited_single_place':inherited,'matches':matches,'url':lookup[rid]['url'],'review_title':lookup[rid]['title']}
  c['candidate_id']=hashlib.sha256((rid+':'+str(sl)+':'+str(sh)).encode()).hexdigest()[:14]
  c['mapped_places']=[pid for pid in entities if loc.get((rid,pid),{}).get('state')=='mapped']
  candidates.append(c)
# Collapse overlapping extraction aliases that represent the same original clause.
dedup={}
for c in candidates:
 k=(c['review_id'],c['start'],c['end']);dedup[k]=c
candidates=list(dedup.values())
(OUT/'Кандидаты_оценочных_высказываний.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'Кодировочник_правила.json').write_text(json.dumps([{'aspect':a,'label':b,'polarity':c,'pattern':d} for a,b,c,d in RULES],ensure_ascii=False,indent=2),encoding='utf-8')
single=[c for c in candidates if len(c['place_ids'])==1 and c['mapped_places']]
(W/'experience_single_candidates.json').write_text(json.dumps(single,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'candidates':len(candidates),'single_mapped':len(single),'reviews':len({c['review_id'] for c in candidates}),'aspects':dict(Counter(m['aspect'] for c in single for m in c['matches']))},ensure_ascii=False))
