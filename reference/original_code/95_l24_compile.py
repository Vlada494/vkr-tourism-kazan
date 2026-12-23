"""Сопоставление утверждённых таблиц Л1–Л4 и проверка их трассировки."""
import csv
import json
import re
import sys
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

BASE=Path('outputs/NIR3_LOCAL_STAGE2_3').resolve()
ROOT=Path('work').resolve()
sys.path.insert(0,str(BASE/'04_Код'))
from prepare_l23 import clean,doc_paragraph,match_redaction

METRICS={'L1':'Повседневное использование','AX':'Первый визит','AY':'Гость знаком с городом',
         'BB':'Места скопления туристов','A':'Прямое избегание','E':'Отрицательная оценка / неудобство'}
ALIAS={'QA_79e5fc86d3e2':'itpark'}
NAMES={'baumana':'Улица Баумана','blacklake':'Парк «Чёрное озеро»','gorky':'Парк Горького',
       'kazan_mall':'ТЦ KazanMall','itpark':'ИТ-парк имени Башира Рамеева','kaban':'Озеро Нижний Кабан'}

def csv_rows(name):
    with (BASE/'03_Таблицы'/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))

def obj(path):
    return json.loads(path.read_text('utf-8'))

def split(s):
    return set((s or '').split())

def panel_for(r):
    return {'H+AE+AH':'L1','Q_AX':'AX','Q_AY':'AY','Q_BB':'BB'}.get(r[2])

def interview_selection(sheet,role_rows,sources):
    choices=[
        ('IV_9a8a0475a732','Рекомендация гостю','Предложение','доехать до станции метро, она ему кажется красивой, там же можно погулять',
         'Станция Аметьево в конспекте связана с архитектурой и прогулкой.'),
        ('IV_b71437ad1561','Прежние практики','Детство и школьные годы','В детстве и школьных годах ходил на секции и гуляла с друзьями в районе дома',
         'Конспект фиксирует локальные практики в прежний период. Грамматическая форма сохранена.'),
        ('IV_006031b6e467','Пешеходное неудобство','По времени конспекта','метро проспект Победы (неудобные выходы, всегда теряется)',
         'Ориентирование внутри станции. Не идентифицирует конкретный переход.'),
        ('IV_66d33f5e1b8a','Популярное место','Сезонная практика по конспекту','в туристический сезон в аквапарк не ходит, так как там наплыв туристов очень много людей',
         'В конспекте описан выбор времени для аквапарка «Ривьера».'),
        ('IV_999df8cb6f8b','Неприятная оценка','По рассказу','Не люблю Баумана, терпеть не могу больше.',
         'Личное отношение к улице. Цитата сама по себе не задаёт режим посещения.'),
        ('IV_f961958dc1ab','Ценимые качества','По времени конспекта','спокойствие: жилые дома, мало машин, хорошие кофейни, кафе, малоэтажная застройка',
         'Связь спокойствия с улицами Волкова и Чехова зафиксирована в конспекте.'),
        ('IV_QA_20e74c73e96c','Прежние практики','Прежний опыт','Я себя вспоминаю, ну, типа лет 18, 19, 20, когда мы гуляли вот так по ночам, спускались по Вишневского через Суконку, через Театр Кукол, к Камалу шли',
         'Ночная прогулка описана как воспоминание.'),
        ('IV_d584f503dfcd','Ценимые качества','Период проживания в Казани','Тихо и всегда можно спуститься к тому же Черному озеру. Прикольно посидеть, попить кофе.',
         'Прежняя прогулочная практика и качества Чёрного озера и подходов.'),
        ('IV_392706d0fd7a','Пешеходное неудобство','Период проживания в Казани','мне нужно минут 13. И здесь очень неудобно расположены остановки.',
         'Личный опыт подхода к остановке. Участок по цитате отдельно не локализуется.'),
        ('IV_ab2d5b4ed14c','Ценимые качества','Период проживания в Казани','идёшь, вода, смотришь на перспективу там Набережной Кремлёвской',
         'Оценка вида на воду.'),
        ('IV_55bc2456cdfa','Собственная практика','Период проживания в Казани','Нет, не пользуюсь вообще, зачем?',
         'Ответ в блоке о Кремлёвской набережной. Относится к практике собеседника.'),
        ('IV_2530b0745a48','Популярное место','Период проживания в Казани','Не знаю, туристы, скопление людей.',
         'Ассоциация с Кремлёвской набережной. Из реплики не следует оценка числа посетителей.'),
        ('IV_8c0fe8f01b33','Популярное место и встречи','Период проживания в Казани','там скопление людей огромное. Но как место встречи с друзьями, куда-нибудь сходить',
         'Одна и та же улица описана как людная и пригодная для встреч.'),
        ('IV_bb0f42e7049f','Рекомендация гостю','Гипотетический сценарий','но это Кремль. Это Кремль в любом случае. Ну и, соответственно, исторические здания какие -то.',
         'Кремль и исторические здания названы в сценарии прогулки с гостем.'),
        ('IV_ea53762a3943','Повседневная география','По времени интервью','как родственники, вот они, три точки. Можно сказать, север, юг, запад.',
         'Семейные связи задают несколько направлений повседневных поездок.'),
        ('IV_8a6419343500','Изменения со временем','Прежний опыт','Мы там сидели, там были заросли, там были скамеечки.',
         'Воспоминание об аллее около Кремля. Сведения об исчезновении места переданы со слов участника.'),
        ('IV_d48326511fac','Повседневная география','По времени интервью','У меня это всегда связано с домом работы.',
         'В этой части интервью участница поясняет свою повседневную географию связью дома и работы.'),
        ('IV_56a858fe6660','Рекомендация гостю','Гипотетический сценарий','Можно побродить на облагороженной кабане, да, то есть с двух сторон там облагорожено, около кабана.',
         'Предложение прогулки у воды.'),
        ('IV_dce628752c6e','Время посещения','Собственные поездки в будни','когда я в центр приезжаю, в будни, там людей нет.',
         'Оговорка относится к будням и личному опыту.'),
        ('IV_3b6b05d0f800','Изменения со временем','Ранний опыт','Вообще я любила гулять вот здесь, где раньше парк был. Между Ленинской и Кировской дамбой.',
         'Прежняя прогулочная практика.'),
        ('IV_480e81db4a37','Отношение к туристам','По времени интервью','Нет, мне интересно. Потому что мне интересно посмотреть, Какие люди приезжают?',
         'Выражает интерес к приезжим.'),
    ]
    result=[]
    keyed={r[0]:r for r in sheet}
    roles={r[0]:r for r in role_rows}
    checked=set()
    for eid,topic,period,phrase,meaning in choices:
        r=keyed[eid]
        role=roles[eid][5] if eid in roles else r[8]
        src=Path(sources[r[2]][3])
        if r[2] not in checked:
            assert sha256(src.read_bytes()).hexdigest()==sources[r[2]][5]
            checked.add(r[2])
        full=doc_paragraph(src,r[4])
        assert clean(phrase) in full,(eid,phrase,full[:400])
        excerpt=roles[eid][6] if eid in roles else r[14]
        assert clean(phrase) in clean(excerpt),eid
        assert role.startswith(('Конспект интервьюера','Участник'))
        result.append(dict(eid=eid,id=r[1],topic=topic,period=period,quote=phrase,meaning=meaning,
            place=r[10],role=role,source_id=r[2],locator=r[4],time=r[6] or '',url=src.as_uri()))
    assert {r['id'] for r in result}=={f'I{i:02}' for i in range(1,7)}
    return result

def compile_data():
    prior=obj(BASE/'04_Код/Источники/qa_l23.json')
    qa=Path(prior['qa'])
    assert sha256(qa.read_bytes()).hexdigest()==prior['qa_hash']
    workbook=load_workbook(qa,read_only=True,data_only=True)
    def rows(sheet): return list(workbook[sheet].values)[1:]
    sources={r[0]:r for r in rows('01_Источники')}
    source=Path(sources['S01'][3])
    assert sha256(source.read_bytes()).hexdigest()==sources['S01'][5]==prior['raw_hash']
    raw=list(load_workbook(source,read_only=True,data_only=True)['Sheet'].values)
    group=[r for r in rows('02_Участники') if r[3]=='Нынешние']
    current={r[0] for r in group}
    assert len(current)==63 and current==set(prior['current'])
    assert current==split(next(r[2] for r in rows('19_Группы_опроса') if r[0]=='Нынешние'))
    statuses={(r[0],r[2]):r for r in rows('14_Ответы_и_статусы') if r[0] in current}
    evidence={r[0]:r for r in rows('04_Опрос_свидетельства')}
    qa_geo={r[0]:r for r in rows('20_Геометрии')}
    types={r[0]:r[3] for r in rows('11_Справочник_мест')}
    denominators={r[1]:r for r in rows('18_Знаменатели') if r[0]=='Нынешние'}
    qa_filter={'L1':'Использование','AX':'Рекомендация впервые','AY':'Рекомендация знакомому с городом',
               'BB':'Туристская многолюдность'}
    ready={(panel_for(r),r[3]):r for r in rows('05_Опрос_места') if r[0]=='Нынешние' and panel_for(r) in qa_filter
           and r[1]==qa_filter[panel_for(r)]}
    matrix=defaultdict(lambda:defaultdict(set))
    draws=defaultdict(lambda:defaultdict(set))
    place_status=defaultdict(lambda:defaultdict(set))
    place_original=defaultdict(set)
    supports=defaultdict(set)
    comments=defaultdict(set)
    trace=[]
    counts=defaultdict(Counter)
    l1_cells=defaultdict(set)

    def raw_value(cell):
        col,n=re.fullmatch(r'([A-Z]+)(\d+)',cell).groups()
        return clean(raw[int(n)-1][column_index_from_string(col)-1])

    def check_text(rid,q,cell):
        r=statuses[rid,'Q_'+q]
        assert r[3]==cell and match_redaction(raw_value(cell),clean(r[5])),(rid,q,cell)
        return clean(r[5])

    csv_l13=csv_rows('01_Значения.csv')
    for r in csv_l13:
        code,pid=r['Панель'],r['ID места']
        key=ALIAS.get(pid,pid)
        row=ready.pop((code,pid))
        ids=split(r['ID анкет'])
        eids=split(r['ID свидетельств'])
        assert ids==split(row[13]) and len(ids)==int(r['Участники'])==row[6]
        assert ids<=current and eids==split(row[14]) and len(eids)==int(r['Свидетельства'])
        assert (int(r['Ответили']),int(r['Группа']))==(row[8],row[7])
        assert ids=={evidence[eid][1] for eid in eids}
        assert split(r['Ячейки S01'])=={evidence[eid][4] for eid in eids}
        place_original[key].add(pid)
        matrix[key][code]|=ids
        place_status[key][code].add(r['Отображение Л2.2'])
        counts[code]['rows']+=1
        counts[code]['evidence']+=len(eids)
        counts[code]['pair_n']+=len(ids)
        if r['Отображение Л2.2']=='Показано':
            draws[key][code]|=ids
            counts[code]['shown_rows']+=1
            counts[code]['shown_evidence']+=len(eids)
        for eid in sorted(eids):
            e=evidence[eid]
            rid,question,cell=e[1],e[3].removeprefix('Q_'),e[4]
            assert e[8]==pid and e[5]==qa_filter[code]
            raw_answer=check_text(rid,question,cell)
            if code=='L1': l1_cells[pid,rid].add(question)
            trace.append(dict(pid=key,original=pid,code=code,id=rid,question=question,cell=cell,
                answer=raw_answer,part=e[7] or '',ids=eid,shown=r['Отображение Л2.2'],
                url=source.as_uri()+'#Sheet!'+cell))
    assert not ready
    assert set(l1_cells)=={(r['ID места'],rid) for r in csv_l13 if r['Панель']=='L1' for rid in split(r['ID анкет'])}

    # Л4 использует проверенные фрагменты Л2.3. Пары с неподтверждённым охватом
    # остаются в аудите. Карта и свод сверяются отдельно.
    stored_review={r['key']:r for r in prior['reviews']}
    by_l4=defaultdict(list)
    l4_rows=csv_rows('12_Л4_Свидетельства_AG_AW.csv')
    for r in l4_rows:
        x=stored_review.pop(r['ID Л4'])
        pid=x['pid']
        assert (x['cell'],x['id'],pid,x['quote'])==(r['Ячейка'],r['ID анкеты'],r['ID места'],r['Дословный фрагмент'])
        assert x['quote'] in check_text(x['id'],x['q'],x['cell'])
        assert split(r['ID свидетельств места QA'])==set(x['qa_ids'])
        assert split(r['Все ID исходного ответа QA'])==set(x['qa_context'])
        x['map_status']=r['Привязка']
        if x['role'] in ('A','E') and pid and not {'scope','shared'}&set(x['flags']):
            key=ALIAS.get(pid,pid)
            by_l4[key,x['id']].append(x)
            place_original[key].add(pid)
    assert not stored_review
    for (pid,rid),items in by_l4.items():
        code='A' if any(x['role']=='A' for x in items) else 'E'
        matrix[pid][code].add(rid)
        for x in items:
            if x['map_status']=='Нанесено': draws[pid][code].add(rid)
            place_status[pid][code].add(x['map_status'])
            for cause in x['causes']:
                comments[pid].add((x['role'],cause,x['id'],x['cell']))
            trace.append(dict(pid=pid,original=x['pid'],code=code,id=rid,question=x['q'],cell=x['cell'],
                answer=check_text(rid,x['q'],x['cell']),part=x['quote'],ids=' '.join([x['key']]+x['qa_ids']),
                shown=x['map_status'],url=x['source'],cause=' | '.join(x['causes']),role=x['role']))
    for r in csv_rows('11_Л4_Значения_и_геометрии.csv'):
        code='A' if r['Роль на карте']=='Прямое избегание' else 'E'
        pid=ALIAS.get(r['ID места'],r['ID места'])
        assert int(r['Участников'])==len(draws[pid][code]) and split(r['ID анкет'])==draws[pid][code]

    # Для одного объекта разрешена только документированная пара ID ИТ-парка.
    geometry=csv_rows('03_Соответствие_геометрии.csv')
    identifiers={r['ID места']:r['ID геометрии'] for r in geometry}
    assert identifiers['itpark']==identifiers['QA_79e5fc86d3e2']=='OSM:relation/13694570'
    for pid,codes in matrix.items():
        assert not codes.get('A',set())&codes.get('E',set())

    candidates=[]
    names={pid:NAMES.get(pid,qa_geo[pid][1]) for pid in matrix}
    for pid,values in matrix.items():
        amounts={code:len(values[code]) for code in METRICS}
        if types[pid] in ('Тип мест','Неопределённый объект'):
            continue
        if qa_geo[pid][3]=='В' and not any('Вне городского охвата' in v for v in place_status[pid].values()):
            continue
        if max(amounts.values())<3 and sum(n>0 for n in amounts.values())<2:
            continue
        candidates.append(dict(pid=pid,name=names[pid],amounts=amounts,aliases=sorted(place_original[pid]),
            counts={code:sorted(values[code]) for code in METRICS},
            draw={code:len(draws[pid][code]) for code in METRICS},
            status={code:sorted(v) for code,v in place_status[pid].items()},
            reasons=[list(v) for v in sorted(comments[pid])]))
    candidates.sort(key=lambda r:(-max(r['amounts'].values()),r['name'].casefold()))
    selected={r['pid'] for r in candidates}
    order={r['pid']:i for i,r in enumerate(candidates)}
    trace=[r for r in trace if r['pid'] in selected]
    trace.sort(key=lambda r:(order[r['pid']],r['id'],list(METRICS).index(r['code']),r['cell'],r['ids']))
    for r in trace:
        supports[r['pid'],r['code'],r['id']].add(r['cell'])

    def intersection(pid,keys,values):
        ids=sorted(set.intersection(*(values[k] for k in keys)))
        cols={k:sorted({s for rid in ids for sub in (('AX','AY') if k=='R' else (k,))
                       for s in supports[pid,sub,rid]},key=lambda x:(re.match('[A-Z]+',x)[0],int(re.search(r'\d+',x)[0]))) for k in keys}
        return dict(pid=pid,name=names[pid],keys=list(keys),counts=[len(values[k]) for k in keys],n=len(ids),ids=ids,cells=cols)

    intersections=[]
    same_people=[]
    for record in candidates:
        pid=record['pid']
        v=matrix[pid]
        active=[m for m in METRICS if v[m]]
        intersections.extend(intersection(pid,keys,v) for keys in combinations(active,2) if set(keys)!={'A','E'})
        for keys in combinations(active,3):
            item=intersection(pid,keys,v)
            if item['n']:
                intersections.append(item)
        if v['AX'] or v['AY']:
            v['R']=v['AX']|v['AY']
            if v['BB']:
                intersections.append(intersection(pid,('R','BB'),v))
        for rid in sorted(set.union(*(v[k] for k in active))):
            keys=[k for k in active if rid in v[k]]
            if len(keys)>=2:
                same_people.append(dict(pid=pid,name=names[pid],id=rid,keys=keys,
                    cells={k:sorted(supports[pid,k,rid]) for k in keys}))

    # Контроль Л3 и Л4 основан на сохранённых контрольных таблицах и фактических ID.
    control=obj(BASE/'03_Таблицы/06_Контроль_расчётов.json')['stats']
    l4=obj(BASE/'03_Таблицы/20_Контроль_Л2.3.json')['coverage_l4']
    context=Counter(r['Панель'] for r in csv_rows('05_Контекст_без_ID_места.csv'))
    audit=[]
    for code in ('L1','AX','AY','BB'):
        s=control[code]
        d=denominators[{'L1':'Q_H+AE+AH','AX':'Q_AX','AY':'Q_AY','BB':'Q_BB'}[code]]
        aggregate={rid for v in draws.values() for rid in v[code]}
        assert len(aggregate)==s['shown_people'] and counts[code]['shown_rows']==s['shown_places']
        assert counts[code]['shown_evidence']==s['shown_evidence'] and context[code]==s['context']
        assert counts[code]['rows']==s['all_places'] and counts[code]['evidence']==s['shown_evidence']+s['unshown_evidence']
        audit.append(dict(code=code,name=METRICS[code],answered=d[3],substantive=d[7],
                          total=s['all_places'],shown=s['shown_places'],missing=s['unshown_places'],people=s['shown_people'],
                          evidence=s['shown_evidence'],missing_evidence=s['unshown_evidence'],context=s['context'],reasons=s['not_mapped']))
    r_map=[r for r in l4_rows if r['Привязка']=='Нанесено']
    assert (len(r_map),len({r['ID анкеты'] for r in r_map}),len({r['ID места'] for r in r_map}))==(
        l4['mapped_rows'],l4['participants'],l4['places'])
    assert len(l4_rows)==sum(l4['by_status'].values())
    assert len(prior['raw_answers'])==126
    for r in prior['raw_answers']:
        assert r['text']==check_text(r['id'],r['question'],r['cell'])
    checks={}
    for q in ('BA','BO'):
        ids={rid for rid in current if raw_value(q+str(int(rid[1:])+1)).casefold() in ('да','скорее да')}
        tab=csv_rows('07_Л3_Варианты_ответов.csv')
        assert ids=={rid for r in tab if r['Вопрос']==q and r['Вариант'] in ('Да','Скорее да') for rid in split(r['ID анкет'])}
        checks[q]=sorted(ids)
    interviews=interview_selection(rows('07_Интервью'),rows('28_Роли_реплик'),sources)
    raw_cells=sorted({r['cell'] for r in trace})
    hist=Counter(len(qs) for qs in l1_cells.values())
    assertions=dict(group=63,reviewed_l13_rows=len(csv_l13),
        l1_pair_n=len(l1_cells),l1_questions={k:v for k,v in sorted(hist.items())},
        l1_people_repeated=len({rid for (_,rid),qs in l1_cells.items() if len(qs)>1}),
        l1_participant_questions=sum(len(q) for q in l1_cells.values()),
        l1_evidence=counts['L1']['evidence'],source_cells=len(raw_cells),
        bauman_repeat={rid:sorted(qs) for (pid,rid),qs in l1_cells.items() if pid=='baumana' and len(qs)>1})
    bundle=dict(places=candidates,intersections=intersections,people=same_people,trace=trace,interviews=interviews,
        audit=audit,l4=l4,checks=checks,assertions=assertions,quality=prior['quality'],
        sample=dict(all_responses=74,group=63,start=min(r[6] for r in group)[:10],end=max(r[6] for r in group)[:10],
                    ages=dict(Counter(r[9] for r in group)),sex=dict(Counter(r[10] for r in group)),
                    born=sum(r[8]=='Живу в Казани с рождения' for r in group)),
        inputs=dict(source=source.as_uri(),qa=qa.as_uri(),source_hash=prior['raw_hash'],qa_hash=prior['qa_hash'],
                    tables=(BASE/'03_Таблицы').as_uri()),metrics={**METRICS,'R':'Хотя бы один сценарий рекомендации'})
    (ROOT/'l24_compiled.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8')
    print(len(candidates),'мест,',len(intersections),'пересечений,',len(trace),'строк источников,',len(interviews),'фрагментов интервью')
    print('Л1',assertions)
    print('Л3',{k:len(v) for k,v in checks.items()})
    print('Свод',[(r['pid'],r['amounts']) for r in candidates[:20]])

if __name__=='__main__':
    compile_data()
