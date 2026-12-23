from t2_extract import *
from t2_queue import quality

ROOT=Path('outputs/NIR-3-T2')
EXACT='одна ячейка'
WIDE='территория без точного участка'
UNPLACED='без надёжной геометрии'
UNCERTAIN='неоднозначная идентификация'
OUT='вне Казани'
KEYS=('kremlin','baumana','kulsharif','kaban','kaban_bank','st_slaboda','kremlin_bank','chasha','farmers','gorky')

NEW={
 'gagawa':('Gagawa, KazanMall','гастрономия'), 'hotel_art':('Отель «Арт», ул. Островского','размещение'),
 'bowling_cafe':('Кафе «Боулинг» в FUN24','гастрономия'), 'hotel_gagarin':('Гостиница «Гагарин»','размещение'),
 'granat':('Кафе «Гранат», Спартаковская, 2Б','гастрономия'), 'cardamon':('Кафе «Кардамон»','гастрономия'),
 'hotel_kolvi':('Гостиница «Колви»','размещение'), 'mall_koltso':('Торговый центр «Кольцо»','торговый центр'),
 'kunak':('«Кунак кофе», Старо-Татарская слобода','гастрономия'), 'kystyby':('«Кыстыбый» (филиал не указан)','гастрономия'),
 'chelny_ext':('Набережные Челны','город вне территории'), 'hotel_novinka':('Отель «Новинка», Короленко, 30','размещение'),
 'pelmennaya':('Кафе «Пельменная» (адрес не указан)','гастрономия'), 'hostel_pushkin':('Хостел «Пушкин», ул. Пушкина','размещение'),
 'fatima2':('Гостиница «Фатима-2»','размещение'), 'metro_sukon':('Станция метро «Суконная слобода»','транспорт'),
 'museum_tatar_slaboda':('Музей «Татарская слобода»','музей'), 'tubetey_baumana47':('«Тюбетей», Баумана, 47','гастрономия'),
 'alan_ash':('Кафе «Алан-Аш»','гастрономия'), 'boulevard_kozya':('Бульвар «Козья слобода»','улица / бульвар'),
}
for typ, pairs in {
    'гастрономия':{
        'new_kitchen':'Gastrobar New Kitchen, Петербургская, 44','suyum_cafe':'Столовая «Сююмбике» (филиал не указан)',
        'coyote':'Бар Coyote Ugly','gagawa_koltso':'Gagava в ТРК «Кольцо»','iq_cafe':'Кафе IQ','manufact':'Кафе Manufact, Университетская, 5',
        'rocknrolls':'Ресторан RocknRolls на Баумана','lozhkin':'Бар-музей Васи Ложкина','bakhcha':'Ресторан «Бахча»',
        'burger_king_park':'Burger King, район парка «Континент»','vkusno_waterfront':'«Вкусно — и точка» на набережной (филиал не уточнён)',
        'vkusno_chain':'«Вкусно — и точка» (филиал не указан)','dublin':'Ирландский паб «Дублин»','zhar_svezhar':'«Жар-Свежар» (филиал не указан)',
        'ikea_rest':'Ресторан IKEA в Казани','karavai':'Столовая «Каравай»','kolobok':'Столовая «Колобок»','kystyby_baumana':'«Кыстыбый» на Баумана',
        'maslenitsa':'Блинная «Масленица», Баумана / Мусы Джалиля','nogai_restaurant':'Ресторан «Ногай»','pyatnitsa':'Бар «Пятница»',
        'skazka_cafe':'Кафе «Сказка»','spb_bar':'СПБ бар на Баумана','hottabych':'Кальянная «Старик Хоттабыч»','trinity':'Ирландский паб «Тринити»',
        'chakchak_cafe':'Семейное кафе «Чак-Чак»','chakchak_bakery':'Пекарня «Чак-Чак & Эчпочмак»','chirem':'Ресторан «Чирем»',
    },
    'размещение':{'geografia':'Хостел «География»','don_quixote':'Отель «Дон Кихот»','imereti':'Отель «Имерети»','karat':'Гостиница «Карат»',
        'crystal':'Гостиница «Кристалл»','gorky_hotel':'Отель «Максим Горький»','express_hostel':'Хостел «Экспресс»'},
    'музей':{'vasiliev_museum':'Музей Константина Васильева на Баумана','spirit_warrior':'Музей оружия «Дух воина»',
        'lenin_museum':'Музей Ленина (площадка не уточнена)','lobachevsky_museum':'Музей Н. И. Лобачевского','mishkin':'«Мишкин дом»'},
    'досуг':{'robots_expo':'Выставка «Город роботов»','upside_down':'Аттракцион «Дом вверх дном» (площадка не уточнена)','legenda':'Клуб «Легенда»'},
    'торговля':{'magic_shop':'Магазин «Жуй колдуй»','mega_mall':'ТРК «МЕГА Казань»'},
    'спорт':{'basket':'«Баскет-холл»'},'улица':{'dekabristov':'Улица Декабристов'},'религиозный объект':{'irek':'Мечеть «Ирек»'},
    'за пределами Казани':{'bulgar_museum_ext':'Музей Болгарской цивилизации','bulgar_park_ext':'Природный парк «Булгарский»'},
}.items():
    NEW.update({k:(label,typ) for k,label in pairs.items()})
STRONG=rx(r'\b(?:посетил[аи]?|побывал[аи]?|сходил[аи]?|заш[её]л|зашл[аи]|заходил[аи]?|заглянул[аи]?|заглядывал[аи]?|'
          r'погулял[аи]?|прогулял(?:ся|ась|ись)|гулял[аи]?|прошлись|бродил[аи]?|поднимал(?:ся|ась|ись)|'
          r'поднял(?:ся|ась|ись)|остановил(?:ся|ась|ись)|дошел|дошл[аи]|доехал[аи]?|вернул(?:ся|ась|ись)|'
          r'спустил(?:ся|ась|ись)|(?:по)?(?:обедал|ужинал|завтракал)[аи]?|посидел[аи]?|съездил[аи]?|'
          r'поехал[аи]?|ездил[аи]?|были|была|был|жили|жила|жил|смотрел[аи]?|приехал[аи]?|'
          r'выш(?:ел|л[аи])|вош(?:ел|л[аи])|посмотрел[аи]?|осмотрел[аи]?|покатал(?:ся|ась|ись))\b')
PREP=rx(r'\b(?:в|во|по|на|до|у|к|внутри|возле|около|от)\b')
DISTRACT=rx(r'\b(?:адрес|рядом с|недалеко от|в шаговой|по пути к|по дороге к|в сторону|мимо|вид на|напротив|из окна|неподалеку от|вблизи|'
            r'на обратном пути из|по направлению|почти|должен|должна|экскурси\w* запланир\w*|рядом наход\w*)\b')
ACTOR=rx(r'\b(?:он|она|они|турист\w*|петр|император\w*|вы|ты|пушкин|екатерина|шаляпин|знаком\w*)\s+(?:\w+\s+){0,2}$')
ROUTE_REPORT=rx(r'\b(?:перв\w*|следующ\w*|последн\w*|наш\w*)\s+(?:\w+\s+){0,2}(?:точк\w*|остановк\w*|пункт\w*|маршрут\w*)\b')
DESTINATION=rx(r'\b(?:после\s+(?:посещени\w*|прогулки|осмотра|экскурсии)\s+(?:по\s+)?|'
               r'закончили\s+осмотр\s+|сходили\s+на\s+экскурсию\s+по\s+)$')


def manual_decisions():
    result={}
    for line in (WORK/'manual.txt').read_text(encoding='utf-8').splitlines():
        for token in line.partition('#')[0].split():
            hit=re.fullmatch(r'(\d+)(?::(\d+))?(\?|!)?(?:=([+\w]+))?',token)
            assert hit,token
            a,b,c,d=hit.groups()
            result[int(a)]=(int(b or 1),c,d)
    return result


def candidate_context(r):
    s=norm(r['fragment'])
    lo,hi=parts(s,r['start'],r['end'])
    return s[lo:r['start']],s[r['end']:hi],s[lo:hi]


def context_rule(r, peers):
    left,right,clause=candidate_context(r)
    low=norm(r['fragment'])
    previous=norm(r['previous'])
    following=norm(r['next'])
    a,b=r['start'],r['end']
    # Completed personal action with a nearby target in the clause.
    for verb in reversed(list(STRONG.finditer(left))):
        gap=left[verb.end():]
        head=left[:verb.start()]
        if len(gap)>72:
            break
        v=verb.group()
        if NEG.search(head[-48:]) or UNREAL.search(head[-65:]) or UNREAL.search(gap) or DISTRACT.search(gap) or OBS.search(gap):
            continue
        if ACTOR.search(head[-60:]) or re.search(r'\b(?:бы\s+|были\s+бы|был\s+бы|если)\b',head[-55:]+v+' '+gap):
            continue
        if re.search(r'[;():.!?]|\b(?:увидел\w*|расположен\w*|находится|по адресу|в районе)\b',gap):
            continue
        if re.match(r'^\s*(?:стоит|находится|построен\w*|был\w* построен\w*|можно|открыли|основан\w*)\b',right) and v in {'был','была','были'}:
            continue
        if re.search(r'\b(?:храме|церкви|мечети|музее|кафе|гостинице)\b.{0,16}\b(?:в|на|около|близ|у)\b',gap) and r['place_id'] in KEYS:
            continue
        plural=bool(v.endswith(('ли','ись')))
        first=bool(FIRST.search(head[-100:]))
        continuing=bool(re.fullmatch(r'\s*(?:(?:также|затем|потом|далее|конечно|еще|дальше|в итоге|в конце|оттуда)\s+)*',head))
        if not (first or plural and continuing or plural and FIRST.search(previous[-200:])):
            continue
        if not (PREP.search(gap) or v.startswith(('посетил','осмотрел')) or r['place_id'] is None and v.startswith(('заш','заход','посетил'))):
            continue
        start=a-len(left)+verb.end()
        other=[p for p in peers if p['place_id'] and p['place_id']!=r['place_id'] and start<=p['start']<a]
        if other:
            if not v.startswith(('посетил','побывал','гулял','погулял','прошлись','осмотрел')):
                continue
            after_other=low[max(p['end'] for p in other):a]
            if not re.fullmatch(r'[\s,–—]*(?:(?:и|также|еще|в|на|по)\s+)*(?:[\w-]{0,14}\s+){0,2}',after_other):
                continue
        elif ',' in gap and not re.fullmatch(r'[\s,:–—]*(?:[\w-]+\s*){0,5}',gap):
            continue
        if v.startswith(('посмотрел','осмотрел','смотрел')) and not re.search(r'\b(?:внутри|пешком|подошл\w*|дошл\w*|зашл\w*|находил\w*|у входа)\b',clause):
            continue
        return 'личное завершённое действие',f'Действие «{v}» относится к этому месту'
    if r['place_id'] and DESTINATION.search(left[-75:]) and not UNREAL.search(left) and (
            FIRST.search(clause) or STRONG.search(right) or FIRST.search(previous[-100:])):
        return 'личное завершённое действие','Посещение названо завершившимся этапом собственной поездки'
    if r['place_id'] and len(low.strip())<=74 and not FACT.search(low) and re.search(r'\b(?:там|здесь|туда|оттуда|внутри|при входе)\b',following[:50]) and (
            FIRST.search(following[:130]) and STRONG.search(following[:160])) and not UNREAL.search(following[:130]) and not OBS.search(following[:100]):
        return 'посещение из соседнего абзаца','Заголовок называет место, а следующий абзац описывает личное действие именно там'
    if r['place_id'] and len(clause)<320 and ROUTE_REPORT.search(clause) and FIRST.search(clause) and (
            STRONG.search(previous[-140:]) or FIRST.search(following[:160]) and LOCAL_ACTIVITY.search(following[:200])) and not UNREAL.search(clause):
        return 'посещение из соседнего абзаца','Названный этап описанного маршрута подкреплён личным опытом в соседнем абзаце'
    return None


def excluded_reason(r):
    left,right,local=candidate_context(r)
    if r['prior'] in ('намерение','несостоявшееся посещение') or UNREAL.search(left[-80:]):
        return 'намерение или несостоявшееся посещение'
    if r['prior'] in ('прохождение / проезд','наблюдение') or OBS.search(left[-65:]) or DISTRACT.search(left[-50:]):
        return 'наблюдение, проезд мимо или ориентир'
    if FACT.search(local) or r['prior']=='справочная информация' or ACTOR.search(left[-55:]):
        return 'справка, описание или чужой опыт'
    if r['prior']=='рекомендация' or re.search(r'\b(?:советую|рекомендую|стоит)\b',local):
        return 'рекомендация без подтверждённого личного действия'
    return 'личное действие с этим местом однозначно не связано'


def supplement(reviews, places, candidates):
    queue=json.loads((WORK/'queue.json').read_text(encoding='utf-8'))
    manual=manual_decisions()
    reviewed_context={int(line.split(' ',1)[0]) for line in (WORK/'pending_review.txt').read_text(encoding='utf-8').splitlines()}
    by_fragment=defaultdict(list)
    for r in candidates:
        by_fragment[r['fragment_id']].append(r)
    audit={}
    accepted=[]
    strict_false={2,6,102,162,201,202,279,354,414,454,469,536,539,597,624,661,675,725,730,785,802,815,872,993,1022,
                  1028,1037,1136,1196,1230,1261,1305,1307,1323,1347,1352,1355,1412,1413,1467,1485,1540,1548,1550,1552}
    for g in queue:
        gid=g['gid']
        rows=g['candidates']
        m=manual.get(gid)
        decision=None
        status='исключено'
        rule='контекстное правило'
        key=g['place'] if g['place'] in places else None
        if m:
            nth,flag,override=m
            chosen=rows[nth-1]
            key=override or key
            rule='ручная проверка'
            if flag=='!':
                decision=excluded_reason(chosen)
            elif flag=='?' or not key:
                status='действие подтверждено, место не определено'
                decision='Личный опыт подтверждается, но из текста нельзя выбрать одно конкретное место'
                key=None
            else:
                status='принято'
                decision='Личное завершённое действие или пребывание подтверждено самим фрагментом либо соседним контекстом'
        elif g['priority']==14 or gid in strict_false or gid in reviewed_context:
            rule='ручная проверка'
            chosen=rows[0]
            decision=excluded_reason(chosen)
        else:
            chosen=rows[0]
            for r in rows:
                res=context_rule(r,by_fragment[r['fragment_id']])
                if not res:
                    continue
                chosen=r
                if key:
                    status='принято'
                else:
                    status='на проверку'
                rule,decision=res
                break
            if decision is None:
                decision=excluded_reason(chosen)
                if g['priority'] in {7,8,9,10} and decision=='личное действие с этим местом однозначно не связано':
                    status='на проверку'
        if status in {'принято','действие подтверждено, место не определено'}:
            accepted.append((chosen,key,rule,decision,gid))
        for r in rows:
            audit[r['evidence_id']]=dict(group_id=gid,priority=g['priority'],selected=int(r==chosen),
                status=status if r==chosen else 'альтернативный фрагмент той же пары',method=rule,
                reason=decision,review_place_id=key)
    corrections={
        'e0cf5ac3aa3f871a:M0001':None,'0436da423abf31ac:M0018':None,'90fea3e2c2e0f117:M0021':None,
        '19048d371855a912:M0004':None,'ece59c87a6721fd6:M0008':None,'1b05c9dd6ccab598:M0008':None,
        'c747d3b7e1f4d089:M0003':None,'71c1f6396b9fd7c5:M0017':'kremlin_bank',
        '0a7306dd8415ade6:M0011':'bell_tower','26f1213a893e0d14:M0012':None,
        '2004e061617827e9:M0004':'water_riviera','29064078e93cb8d5:M0001':'hotel_riviera',
        '29064078e93cb8d5:M0022':'hotel_riviera',
    }
    sample_recovered={
        '4123f4d1244f73e1:M0005':'petersburg','76866e4d869bc9a5:M0043':'baumana','1e2ca88487bca168:M0017':'st_slaboda',
        '3cbf1678491b8f08:M0034':'baumana','ebfbccfc15e563ab:M0036':'allreligions','8394e15e2f28a717:M0018':'island_springs',
        '112e7031b1a3de40:M0007':'kremlin','90fea3e2c2e0f117:M0024':'kazan_mall',
    }
    recall_path=WORK/'recall_decisions.txt'
    recall={}
    if recall_path.exists():
        queue=json.loads((WORK/'recall_keys.json').read_text(encoding='utf-8'))
        recall=dict.fromkeys(eid for eid,key in queue)
        for line in recall_path.read_text(encoding='utf-8').splitlines():
            for token in line.partition('#')[0].split():
                idx,_,replacement=token.partition('=')
                eid,key=queue[int(idx)-1]
                recall[eid]=replacement or key
    for r in candidates:
        if r['evidence_id'] in sample_recovered:
            key=sample_recovered[r['evidence_id']]
            audit[r['evidence_id']]=dict(group_id=None,priority=None,selected=1,status='принято',method='контроль отрицательных решений',
                reason='Контекст подтверждает личное посещение, пропущенное автоматической классификацией',review_place_id=key)
            accepted.append((r,key,'контроль отрицательных решений','Личное посещение подтверждено при контрольной проверке',None))
        if r['decision']=='принято' and r['evidence_id'] not in recall:
            eid=r['evidence_id']
            key=corrections.get(eid,r['place_id'])
            if eid in corrections:
                audit[eid]=dict(group_id=None,priority=None,selected=1,status='принято' if key else 'исключено',
                    method='контрольная ручная сверка',reason='Уточнён адресат действия' if key else excluded_reason(r),review_place_id=key)
            if key:
                accepted.append((r,key,r['mode'] if eid not in corrections else 'контрольная ручная сверка',r['reason'],None))
        if r['evidence_id'] in recall:
            eid=r['evidence_id']
            key=recall[eid]
            audit[eid]=dict(group_id=None,priority=None,selected=1,status='принято' if key else 'исключено',
                method='повторная ручная проверка',reason='Личный опыт относится к месту' if key else excluded_reason(r),review_place_id=key)
            if key:
                accepted.append((r,key,'повторная ручная проверка','Личное посещение подтверждено по контексту во втором проходе',None))
    return accepted,audit,by_fragment


def date_view(r, review):
    return dict(visit_start=r['date_start'],visit_end=r['date_end'],date_basis=r['date_basis'],
        episode_id=r['episode_id'],period=r['old_time_slice'],publication_date=review['publication_date'])


if __name__=='__main__':
    d,reviews,fragments=inputs()
    places={r['place_id']:dict(r) for r in db(GEODATA).execute('select * from gazetteer')}
    rs=json.loads((WORK/'candidates.json').read_text(encoding='utf-8'))
    a,q,_=supplement(reviews,places,rs)
    print(Counter(x[2] for x in a),Counter(x['status'] for x in q.values()))
    cp=Counter((r['publication_id'],key) for r,key,*_ in a if key)
    print(len(cp),len(set(p for p,k in cp)),Counter(k for p,k in cp).most_common(35))
    with (WORK/'inspect_accepted.tsv').open('w',encoding='utf-8') as f:
        for r,k,m,_,i in sorted(a,key=lambda z:(z[1] or '',z[2],z[0]['publication_id'])):
            if i and m!='ручная проверка' or m=='строгое правило':
                f.write(f'{i or r["evidence_id"]}|{k}|{m}|{clean(r["fragment"])[:290]}\n')
