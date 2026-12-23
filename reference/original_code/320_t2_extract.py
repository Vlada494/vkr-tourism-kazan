import hashlib
import json
from pathlib import Path
import re
import sqlite3
from collections import Counter, defaultdict

SERIES = Path('outputs/NIR-3-revised')
CORPUS = next((SERIES / '04_Источники').glob('*.sqlite'))
GEODATA = SERIES / '01_QGIS/tourism_series.gpkg'
HTML = next(Path('D:/ИТМО/НИР-3').rglob('Отчёт_об_итоговом_корпусе.html'))
WORK = Path('work/t2_full')
WORK.mkdir(exist_ok=True)


def db(path):
    result = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    result.row_factory = sqlite3.Row
    return result


def norm(text):
    return text.casefold().replace('ё', 'е')


def clean(text):
    return ' '.join(text.split())


def rx(s):
    return re.compile(s, re.I)


ACTION = rx(
    r'\b(?:посетил[аи]?|побывал[аи]?|зашел|зашл[аи]|заходил[аи]?|заглянул[аи]?|заглядывал[аи]?|вошел|вошл[аи]|'
    r'забрел[аи]?|забрели|сходил[аи]?|попал[аи]?|попали|добрал(?:ся|ась|ись)|дошел|дошл[аи]|доехал[аи]?|'
    r'пришел|пришл[аи]|приходил[аи]?|прибыл[аи]?|вернул(?:ся|ась|ись)|возвращал(?:ся|ась|ись)|'
    r'(?:по|про)?гулял[аи]?|прошел|прошл[аи]|прошлись|прошелся|проходил[аи]?|бродил[аи]?|побродил[аи]?|'
    r'обошел|обошл[аи]|осмотрел[аи]?|поднял(?:ся|ась|ись)|поднимал(?:ся|ась|ись)|залез(?:ла|ли)?|спустил(?:ся|ась|ись)|'
    r'(?:по)?(?:обедал|ужинал|завтракал|ел|перекусил)[аи]?|'
    r'остановил(?:ся|ась|ись)|заселил(?:ся|ась|ись)|заехал[аи]?|съездил[аи]?|'
    r'(?:ис)?купал(?:ся|ась|ись)|(?:по|про)?катал(?:ся|ась|ись)|ездил[аи]?|ходил[аи]?|'
    r'отдыхал[аи]?|сидел[аи]?|посидел[аи]?|провел[аи]?|провели|провела|'
    r'жили|жил[аи]?|ночевал[аи]?|постоял[аи]?|сфотографировал(?:ся|ась|ись)|'
    r'смотрел[аи]?|слушал[аи]?|покатались|был[аи]?|были|бывал[аи]?)\b'
)
LOCAL_ACTIVITY = rx(r'\b(?:билет\w*|очеред\w*|экспонат\w*|внутри|экскурси\w*|фотографировал\w*|пофоткал\w*|подошл[аи]|подошел|'
    r'вкусн\w*|заселени\w*|на входе|смотров\w*|подъем\w*|подъ[её]м\w*|намаз|покормил\w*|заплатил\w*|'
    r'купил[аи]?|посмотрел[аи]?|снял[аи]?|поели|пили|гуля\w*|подошл\w*)\b')
FIRST = rx(r'\b(?:я|мы|нам|мне|меня|нас|мной|нами|мой|мои|моей|наш\w*|мою|с мужем|с семьей|с детьми)\b')
OTHER = rx(r'\b(?:они|он|она|те|посетители|туристы|путешественники|зрители|гости|петр|пушкин|шаляпин|екатерин\w*|'
    r'император\w*|императриц\w*|писател\w*|предки|приятельниц\w*|рассказывал\w*|говорят|'
    r'подруга|друг|муж|жена|сын|дочь|родители|знаком\w*|экскурсовод|гид)\b')
NEG = rx(r'\b(?:не|ни разу не|так и не|едва не|чуть не)\s*(?:\w+\s+){0,2}$')
UNREAL = rx(r'\b(?:не удалось|не смог\w*|не успел\w*|не получилось|не стали|не стал[аи]?|не смогли|'
    r'хотел\w*|собирал\w*|планировал\w*|мечтал\w*|если|можно было|могли бы|'
    r'надо было|должн\w+ был\w*|придется|рекомендовал\w*|посоветовал\w*)\b')
OBS = rx(r'\b(?:вид на|видом на|видне\w*|издалека|с другого берега|напротив|мимо|снаружи вид\w*|'
    r'увидел\w*|видел\w*|рассмотрел\w*|показал\w*)\b')
FACT = rx(r'\b(?:построен\w*|основан\w*|прожива\w*|пролега\w*|располага\w*|построил\w*|'
    r'расположен\w*|явля\w*|называ\w*|год\w* основания|по легенде|находится|строител\w*)\b')
AFTER = rx(r'\b(?:после (?:посещени\w+|осмотра|экскурсии|прогулки|обеда|ужина|похода|купани\w+)|'
    r'с (?:территории|башни|набережной|площадки)|на (?:входе|выходе|территории|смотровой площадке)|внутри)\b')
LINKED = rx(r'\b(?:там|туда|здесь|оттуда|сюда|внутри|в нем|в ней|из него|из нее|при входе|затем)\b')
HEADING = rx(r'^(?:\d+[.)]\s*|[•●*—–]\s*|📍\s*|(?:день|место)\s+\d+[:.)]?\s*)')
NAMED_SPAN = rx(r'«([^«»\r\n]{3,55})»|"([^"\r\n]{3,55})"|\b(?:музе\w*|парк\w*|сквер\w*|театр\w*|мечет\w*|'
    r'отел\w*|гостиниц\w*|хостел\w*|ресторан\w*|кафе|тц|трк|аквапарк\w*|столов\w*|магазин\w*)'
    r'\s+((?:[А-ЯЁA-Z][а-яёa-z-]{2,}|[A-ZА-ЯЁ]{2,})(?:\s+[А-ЯЁA-Z][а-яёa-z-]{2,}){0,2})')
CLAUSE = rx(r'[!?;]|(?<!\b[а-яa-z])\.(?:\s|$)|,\s*(?=(?:но|зато|потом|затем|далее|однако|кстати|после чего|а\s+мы|я\s+))')
# New search aliases remain separate from identity validation.
ADDITIONS = {
    'st_slaboda': r'стар(?:о|ая\s+|ой\s+|ую\s+)[ -–]?татарск\w*\s+слобод\w*|иске\s+татар\s+бист\w*',
    'kremlin_bank': r'кремлевск\w*\s+наб(?:ережн\w*|\.)|наб(?:ережн\w*|\.)\s+кремл\w*',
    'kaban_bank': r'наб(?:ережн\w*|\.)\s+(?:озер\w*\s+)?(?:нижн\w*\s+)?кабан\w*|(?:нижн\w*\s+)?кабан\w*\s+наб(?:ережн\w*|\.)',
    'gorky': r'(?:цпкио|парк\w*)\s+(?:(?:им\.|имени)\s*)?(?:а\.?\s*м\.?\s*)?горьк\w*',
    'baumana': r'казанск\w*\s+арбат\w*|местн\w*\s+арбат\w*|(?:ул(?:иц\w*)?\.?\s+)?бауман[ауе]\b',
    'chasha': r'центр\w*\s+сем(?:ьи|ей)\s+[«"]?казан[»"]?|казанск\w*\s+чаш\w*',
    'farmers': r'двор(?:ец|ца|цу|цом|це)\s+земледельц\w*',
    'kulsharif': r'к[оу]л(?:ь|л)?[\s–—-]*ш[ае]риф\w*',
    'blacklake': r'(?:парк\w*\s+)?[«"]?черн\w*\s+озер\w*',
    'petersburg': r'(?:улиц\w*\s+)?петербургск\w*\s+(?:улиц\w*|ул\.)|улиц\w*\s+петербургск\w*',
}


def hash_text(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def inputs():
    d = db(CORPUS)
    source = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>',
                                  HTML.read_text(encoding='utf-8-sig'), re.S)[1])
    original = {r['id']: r for r in source if r['status'] == 'included'}
    pubs = {r['id']: dict(r) for r in d.execute("SELECT * FROM publication WHERE source_status='included' ORDER BY id")}
    assert len(source) == 617 and len(original) == len(pubs) == 570 and original.keys() == pubs.keys()
    for k, p in pubs.items():
        raw = original[k]
        assert raw['text'] == p['text'] and raw['site'] == p['site'] and raw['url'] == p['url'], k
        assert hash_text(p['text']) == p['sha256']
    fragments = defaultdict(list)
    for row in d.execute('select * from fragment order by publication_id,ordinal'):
        fragments[row['publication_id']].append(dict(row))
    for k, p in pubs.items():
        assert ''.join(f['text'] for f in fragments[k]) == p['text'], k
    return d, pubs, fragments


def parts(text, a, b):
    start, end = 0, len(text)
    for m in CLAUSE.finditer(text):
        if m.end() <= a:
            start = m.end()
        elif m.start() >= b:
            end = m.start()
            break
    return start, end


def direct_relation(txt, a, b, occupied):
    start, end = parts(txt, a, b)
    local = txt[start:end]
    before = txt[start:a]
    after = txt[b:end]
    for verb in reversed(list(ACTION.finditer(before))):
        gap = before[verb.end():]
        head = before[max(0, verb.start() - 64):verb.start()]
        if len(gap) > 57:
            break
        if NEG.search(head) or UNREAL.search(head[-45:]) or UNREAL.search(gap) or OBS.search(gap):
            continue
        if OTHER.search(head[-34:]) and not FIRST.search(head[-45:]):
            continue
        if any(start + verb.end() <= x < a for x, y in occupied) or re.search(r'[()!?;]|\b(?:откуда|отсюда|мимо|напротив|около|по пути|вид на|по дороге|рядом|пока|после)\b', gap):
            continue
        if re.search(r'[,–—]', gap) or len(re.findall(r'\w+', gap)) > 6:
            continue
        word = verb.group().lower()
        movement = bool(re.match(r'проход|проше|прошл|ездил|ходил|добрал|дош|доехал|подним|обош', word))
        if (movement or word.startswith(('был', 'жил'))) and not re.search(r'\b(?:в|во|на|к|до|по|у|внутри|через)\b', gap):
            continue
        if re.match(r'^(?:построен|расположен|находит|виднел|являет|\s*будет)', after.strip()) and word.startswith('был'):
            continue
        if not FIRST.search(head) and word.endswith(('л','ла','ся','ась')) and not re.match(r'^\s*(?:затем\s+|потом\s+|далее\s+|наконец\s+)?$',head):
            continue
        if movement or re.search(r'\b(?:у|через|до|к)\s*$', gap) or not FIRST.search(head) or FACT.search(local) or OTHER.search(local):
            return 'context', 'Связь действия и места требует проверки контекста'
        return 'strict', f'Собственное действие «{word}» и адресат в одной клаузе'
    return None, None


def discover():
    d, pubs, by_pub = inputs()
    g = db(GEODATA)
    places = {r['place_id']: dict(r) for r in g.execute('select * from gazetteer')}
    refs = {r['evidence_id']: dict(r) for r in g.execute('select * from mention_register')}
    old = defaultdict(list)
    for r in d.execute('select * from evidence order by start_cp'):
        old[r['fragment_id']].append(dict(r))
    prior_audit = {r['evidence_id']: dict(r) for r in g.execute('select * from rev_visit_audit')}
    extra = {k:rx(r'(?<!\w)(?:'+v+r')(?!\w)') for k,v in ADDITIONS.items()}
    candidates = []
    groups = defaultdict(list)
    diagnostics = Counter()
    for pid, fragments in by_pub.items():
        for i, f in enumerate(fragments):
            text = f['text']
            low = norm(text)
            start = f['start_cp']
            rows = []
            for e in old[f['id']]:
                m = refs[e['id']]
                rows.append(dict(evidence_id=e['id'], episode_id=e['episode_id'], start=e['start_cp']-start, end=e['end_cp']-start,
                    place_id=m['place_id'], original=e['original_name'], prior=m['behavior'], status=m['status'], date_start=m['date_start'],
                    date_end=m['date_end'], old_time_slice=m['time_slice'], date_basis=m['date_basis'], ambiguity=m['ambiguity']))
            for key, patt in extra.items():
                for match in patt.finditer(low):
                    a, b = match.span()
                    if any(r['start'] < b and a < r['end'] for r in rows):
                        continue
                    rows.append(dict(evidence_id=f"{f['id']}:A{a:04d}",episode_id=None,start=a,end=b,place_id=key,original=text[a:b],
                        prior='дополнительный вариант',status=places[key]['status'],date_start=None,date_end=None,old_time_slice=None,
                        date_basis=None,ambiguity=''))
            if ACTION.search(low) or AFTER.search(low) or FIRST.search(low) and LOCAL_ACTIVITY.search(low):
                for m in NAMED_SPAN.finditer(text):
                    n=next(j for j in (1,2,3) if m.group(j) is not None)
                    a,b=m.span(n)
                    name=m.group(n)
                    if not name[0].isupper() or len(re.findall(r'\w+',name))>6 or any(r['start']<b and a<r['end'] for r in rows):
                        continue
                    rows.append(dict(evidence_id=f"{f['id']}:N{a:04d}",episode_id=None,start=a,end=b,place_id=None,original=name,
                        prior='дополнительное название',status='пространственных сведений недостаточно',date_start=None,date_end=None,
                        old_time_slice=None,date_basis=None,ambiguity='название вне словаря'))
            named=[(r['start'],r['end']) for r in rows if r['place_id']]
            prev=fragments[i-1]['text'] if i else ''
            nxt=fragments[i+1]['text'] if i+1<len(fragments) else ''
            prev2=fragments[i-2]['text'] if i>1 else ''
            nxt2=fragments[i+2]['text'] if i+2<len(fragments) else ''
            for r in rows:
                a, b = r['start'], r['end']
                if not (0 <= a < b <= len(text)):
                    continue
                place = r['place_id']
                local_start,local_end = parts(low,a,b)
                local=low[local_start:local_end]
                relation,basis = direct_relation(low,a,b,named)
                old_check = prior_audit.get(r['evidence_id'])
                prev_short = norm(prev)
                next_short = norm(nxt)
                previous_ref = len(prev)<245 and bool(ACTION.search(prev_short) or AFTER.search(prev_short)) and (
                    bool(re.search(r'[:\-–—]\s*$',prev_short)) or len(text.strip())<45 and bool(re.search(r'\b(?:следующ\w+|затем|дальше|наконец|остановк\w+|пункт\w+|мест\w+|посетил\w+|побывал\w+)\b',prev_short)))
                next_ref = bool(LINKED.search(next_short[:80]) and (ACTION.search(next_short[:210]) or FIRST.search(next_short[:180]) and LOCAL_ACTIVITY.search(next_short[:200])))
                local_after = bool(AFTER.search(local) and len(local) < 250)
                possible = bool(relation or r['prior']=='посещение' or old_check or local_after
                    or r['prior']=='прохождение / проезд' and place in {'baumana','petersburg','kreml_street','kremlin_bank','kaban_bank','millennium','bulak','kazanmillennium'}
                    or previous_ref or next_ref
                    or (FIRST.search(local) and LOCAL_ACTIVITY.search(local) and len(local)<260 and place)
                    or (r['prior'] not in ('справочная информация','наблюдение','намерение','рекомендация','несостоявшееся посещение') and ACTION.search(local)
                         and not (OBS.search(local[:max(0,a-local_start)]) and not FIRST.search(local))))
                if old_check and not old_check['in_visits']:
                    mode='прошлая проверка'
                    decision='отклонено'
                    basis=old_check['reason']
                elif old_check and old_check['in_visits']:
                    mode='прошлая проверка'
                    decision='принято'
                    basis=old_check['reason']
                elif not possible:
                    mode='правила отбора'
                    decision='отклонено'
                    basis='В локальном контексте отсутствует положительное свидетельство о посещении этого места'
                elif relation=='strict' and place and r['status'] not in ('неоднозначно','пространственных сведений недостаточно') and not (
                     UNREAL.search(local) or OBS.search(local) or r['prior'] in ('рекомендация','наблюдение','несостоявшееся посещение','намерение')
                     or len({x for x,y in named if local_start<=x<local_end})>1):
                    mode='строгое правило'
                    decision='принято'
                else:
                    mode='контекстная сверка'
                    decision='проверить'
                    basis=basis or 'Неоднозначная атрибуция действия или места'
                rec=dict(r, publication_id=pid,fragment_id=f['id'],start_cp=start+a,end_cp=start+b,
                    mode=mode,decision=decision,reason=basis,fragment=text,previous=prev,next=nxt,previous2=prev2,next2=nxt2)
                candidates.append(rec)
                group=(pid,place or '?'+norm(r['original']))
                groups[group].append(rec)
                diagnostics[decision]+=1
    print('verified',len(pubs),sum(len(p['text']) for p in pubs.values()),sum(map(len,by_pub.values())))
    print(diagnostics,'groups',len(groups),'manual',sum(any(x['decision']=='проверить' for x in rs) for rs in groups.values()))
    return pubs, places, candidates, groups


if __name__ == '__main__':
    _,_,candidates,_=discover()
    (WORK/'candidates.json').write_text(json.dumps(candidates,ensure_ascii=False),encoding='utf-8')
