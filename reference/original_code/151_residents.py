"""Recode resident evidence at the addressable place, preserving the source locators."""
from collections import defaultdict
import re

from model import BASE,K1,L1,L23,QA,QUAL,csv_rows,ref

EVERYDAY='meaningful_everyday_use'
EMOTION='emotional_or_symbolic_significance'
QUALITY='valued_environmental_quality'
PRESERVE='explicit_preservation_preference'
MAP_VALUE='explained_significance_on_mental_map'
REC='direct_recommendation_to_visitors'
MAP_TO_INTERVIEW={'M01':'I02','M02':'I03','M03':'I04'}

# IDs refer to the October qualitative register. Each group was checked against the
# linked transcript or field note. A landmark named as a reference is excluded.
INTERVIEW_CODES={
    EVERYDAY:{649,652,653,655,661,689,690,691,694,695,696,697,698,700,701,704,705,707,708,
              713,714,715,716,717,810,811,812,877,892,894,896,897,899,900,902,921,923,924,940,969},
    EMOTION:{666,667,668,669,670,673,674,675,676,681,682,774,867,868,915,916,941,945,947,948,949,964,965},
    QUALITY:{772,773,775,777,780,784,891,892,895,901,912,936,937,969},
    MAP_VALUE:{2071,2072,2073,2074,2075,2076,2077,2078,2079,2080,2081,2085},
    REC:{642,643,644,645,646,647,648,746,747,749,750,751,752,753,754,755,759,760,761,762,764,
         765,766,767,768,769,904,905,910,911,912,939,956,957,958,959,961,972,973,2067,2068,2069,2070},
}
# Numeric entries above store the three/four-digit suffix after LE01/LE02.
# October IDs are stable, e.g. 688 is LE01688 and 2071 is LE02071.

PLACE_OVERRIDE={
    'LE01688':'water_riviera',
    'LE01671':'koltso',
    'LE01712':'',                 # DDX branch; Art City is recorded separately.
    'LE01729':'',
    'LE01860':'kaban_bank',        # The note explicitly says набережная Кабана.
    'LE01922':'kaban_bank',
}


def clean(text):
    return re.sub(r'\s+',' ',text or '').strip()


def collect(units, aliases, sources):
    events=csv_rows(K1/'Свидетельства.csv')
    raw={r['ID свидетельства']:r for r in csv_rows(QA/'04_Опрос_свидетельства.csv')}
    answers={(r['ID анкеты'],r['Вопрос']):r for r in csv_rows(L1/'14_Ответы_и_статусы.csv')}
    local=[]
    conflict=[]
    risks=[]
    sensitivity=defaultdict(list)
    support=defaultdict(set)
    opposition=defaultdict(set)

    def code(object_id, participant, eid, source, excerpt, decision, codes=(), locator='', reason=''):
        u=units.get(object_id)
        if u:
            u.resident_seen.add(participant)
        if decision==1 and u:
            if REC in codes:
                u.add('REC',participant,eid,source,excerpt,reason,code=REC)
                support[object_id].add(eid)
            local_codes=[c for c in codes if c!=REC]
            if local_codes:
                u.add('L',participant,eid,source,excerpt,reason,code=' | '.join(local_codes))
        local.append(dict(object_id=object_id,participant_id=participant,evidence_id=eid,source=source,
                          locator=locator,code=' | '.join(codes),decision=decision,excerpt=clean(excerpt),reason=reason))

    for e in events:
        metric=e['metric']
        object_id=aliases.get(e['id'],e['id'])
        if not object_id or object_id not in units:
            continue
        if metric not in ('L1','AX','AY','BB','BP','L4A','L4E','L4I','L4N','L4P','L4T'):
            continue
        if e['status'] in ('кодировано Л2.3','учтено','прямое пожелание'):
            units[object_id].resident_seen.add(e['entity_id'])
        if metric not in ('L1','AX','AY','BP','L4P'):
            continue
        identifier=e['evidence_id']
        evidence=raw.get(identifier,{})
        excerpt=evidence.get('Исходный фрагмент') or e['excerpt']
        locator=evidence.get('Ячейка S01') or e['detail'].split(' · ')[0].split(' | ')[0]
        codes=()
        reason=''
        if e['status'] not in ('кодировано Л2.3','прямое пожелание'):
            reason='Референт или смысл ответа не установлен в сверке Л1.1/Л2.3.'
        elif metric=='L1':
            if locator.startswith(('AE','AH','H')) and not units[object_id].scope:
                if evidence.get('Исходное название','').lower() not in ('по делам','не знаю','везде'):
                    codes=(EVERYDAY,)
                    reason='Место названо в ответе о частом использовании, посещении или обычном досуге.'
            if not codes:
                reason='Общее название или ответ без подтверждённой роли именованного места.'
        elif metric in ('AX','AY'):
            if not units[object_id].scope:
                codes=(REC,)
                reason='Место названо в ответе о показе города впервые или при повторном знакомстве.'
            else:
                reason='Указана широкая область без однозначного адресата рекомендации.'
        elif metric=='BP':
            codes=(PRESERVE,)
            reason='Прямой ответ на вопрос о местах, которые участник хочет уберечь от роста популярности.'
            opposition[object_id].add(identifier)
            sensitivity[object_id].append(identifier)
        else:
            fields=e['detail'].split(' | ')
            if len(fields)>=3 and fields[-1].strip(' —'):
                codes=(QUALITY,) if 'нравится там гулять' not in excerpt.lower() else (EVERYDAY,QUALITY)
                reason='Ценное качество или занятие прямо связано с местом в паре ответов Л4.'
            else:
                reason='В связанной паре не выделено ценимое качество.'
        code(object_id,e['entity_id'],identifier,e['source'],excerpt,int(bool(codes)),codes,locator,reason)

    qual_path=QUAL/'Реестр_кодированных_упоминаний.csv'
    qual={r['evidence_id']:r for r in csv_rows(qual_path) if r['source_type']!='survey'}
    for eid,r in qual.items():
        key=PLACE_OVERRIDE.get(eid,aliases.get(r['place_key'],r['place_key']))
        participant=MAP_TO_INTERVIEW.get(r['case_id'],r['case_id'])
        num=int(eid[2:])
        selector=num if num>=2000 else num-1000
        codes=tuple(c for c,ids in INTERVIEW_CODES.items() if selector in ids)
        accepted=int(bool(codes) and bool(key in units and not units[key].scope))
        reason='Адресная реплика о практике, качествах или прямом приглашении.' if accepted else (
            'Референт недостаточно определён.' if not key or key not in units or units[key].scope else
            'Упоминание ориентира, общая оценка, реплика интервьюера или действие относится к соседнему объекту.')
        locator=r['locator']
        source=ref(qual_path,eid)
        doc=re.search(r'DOC\d+',locator)
        if doc and doc[0] in sources:
            source+=' | '+ref(sources[doc[0]],locator)
        code(key,participant,eid,source,r['quote'],accepted,codes if accepted else (),locator,reason)
    # The core passage from the survey is kept together. The answer explicitly
    # identifies Bauman Street, the avoided area and unsolicited excursions.
    # "Around Koltso" has no independently defined affected geometry.
    ag66=answers['R066','Q_AG']['Ответ с изъятием личных данных']
    assert 'навязчивых экскурсий' in ag66 and 'Баумана' in ag66
    riv=qual['LE01688']
    ir=qual['LE01878']
    def conflict_row(key, participant, eid, source, excerpt, tourism, interest, place, relation, why, status):
        decision=1 if all(x==1 for x in (place,tourism,interest,relation)) else 0 if 0 in (place,tourism,interest,relation) else None
        u=units.get(key)
        if u:
            u.resident_seen.add(participant)
        if decision==1 and u:
            u.add('N_CONFLICT',participant,eid,source,excerpt,why)
            sensitivity[key].append(eid)
        elif decision is None and u:
            u.uncertain.setdefault('N_CONFLICT','Есть адресная жалоба с неустановленной причинной связью с туризмом.')
        conflict.append(dict(affected_object_id=key,participant_id=participant,evidence_id=eid,
                             source=source,excerpt=clean(excerpt),resident_source=1,identified_place=place,
                             identified_tourism_activity=tourism,identified_local_interest_or_practice=interest,
                             explicit_negative_relationship=relation,CONFLICT_EVIDENCE=decision,
                             evidence_scale='whole_object' if u and u.is_extended else 'unknown',
                             localization_precision='unspecified_segment' if u and u.is_extended else 'unresolved',
                             evidence_form=status,reason=why))

    conflict_row('baumana','R066','L4-AG67-117+118',ref(L1/'14_Ответы_и_статусы.csv','R066/AG67'),
                 ag66,1,1,1,1,'Единый ответ связывает избегание улицы с причинами, среди которых шум от зазывал и навязчивых экскурсий. Участок улицы не назван.','анкета')
    conflict_row('water_riviera','I02','LE01688',ref(sources['DOC01'],'P29'),riv['quote'],1,1,1,1,
                 'В полевой записи прямо указано, что житель избегает аквапарка в туристический сезон из-за наплыва туристов.','конспект интервью')
    conflict_row('baumana','I04','LE01878',ref(sources['DOC05'],'P4:T90'),ir['quote'],None,1,1,None,
                 'Вопрос сформулирован о туристских местах. Участница говорит о скоплении людей, шуме и обходе. Состав толпы и вклад туристского использования прямо не установлены.','расшифровка интервью')
    conflict_row('baumana','I03','LE01789',ref(sources['DOC01'],'P39'),qual['LE01789']['quote'],None,1,1,None,
                 'Перекрытия при событийном туризме описаны для центра. Причина избегания Баумана — многолюдность без указания её состава.','конспект интервью')
    conflict_row('baumana','I01','LE01920',ref(sources['DOC12'],'P273'),qual['LE01920']['quote'],1,1,None,None,
                 'Неприятная оценка дана территории между Кремлём и Баумана. Точные границы и механизм влияния не названы.','расшифровка интервью')
    sensitivity['baumana'].extend(('LE01878','LE01789'))
    for i,r in enumerate(csv_rows(L23/'12_Л4_Свидетельства_AG_AW.csv'),2):
        key=aliases.get(r['ID места'],r['ID места'])
        if r['ID Л4'] in ('L4-AG67-117','L4-AG67-118'):
            continue
        if key!='baumana' and not r['Связь с туризмом'] and not any(
                s in r['Дословный фрагмент'].lower() for s in ('турист','экскурс','перекрыт')):
            continue
        if r['ID Л4']=='L4-AG67-116':
            why='Район у Кольца назван в том же ответе. Контур зоны действия причины для этого адресата не установлен.'
            place,tour,relation=None,1,1
        else:
            why='Жалоба проверена. Туристское использование как причина для этого адресата не установлено.'
            place,tour,relation=(1 if key in units else None),0,0
        conflict_row(key,r['ID анкеты'],r['ID Л4'],ref(L23/'12_Л4_Свидетельства_AG_AW.csv',i),
                     r['Дословный фрагмент'],tour,1,place,relation,why,'анкета')
    for e in events:
        if e['metric']=='T4N' and e['id']=='chasha' and e['entity_id'] in ('33ab32260d23ed69','fc3426812c09a5b6'):
            conflict.append(dict(affected_object_id='chasha',participant_id='',evidence_id=e['evidence_id'],source=e['source'],
                excerpt=e['excerpt'],resident_source=0,identified_place=1,identified_tourism_activity=1,
                identified_local_interest_or_practice=0,explicit_negative_relationship=0,CONFLICT_EVIDENCE=0,
                evidence_scale='whole_object',localization_precision='unspecified_segment',evidence_form='отзыв Т4',
                reason='Эпизод описывает препятствие посетителю. Интерес или практика жителя в источнике отсутствует.'))

    prior={r['id']:r for r in csv_rows(BASE/'Таблицы/Потенциал_проверка_случаев.csv')}
    for key,u in units.items():
        r=u.result
        has_scenario=key in prior or bool(u.ids('O') or u.ids('C') or u.ids('V'))
        r['SCENARIO']=1 if has_scenario else None
        r['SENSITIVITY']=1 if sensitivity[key] else None
        r['sensitivity_ids']=' '.join(dict.fromkeys(sensitivity[key]))
        r['INCOMPATIBILITY']=None
        r['OVERLAP']=None
        if not has_scenario:
            u.uncertain['SCENARIO']='Конкретное туристское использование или проектный сценарий по этой единице не зафиксирован.'
        if not sensitivity[key]:
            u.uncertain['SENSITIVITY']='Чувствительность к этому использованию адресно не проверена.'
        u.uncertain['INCOMPATIBILITY']='Не установлен механизм, связывающий конкретное использование и местную практику.'
        u.uncertain['OVERLAP']='Участок и существенные условия совпадения не проверены для пары сценарий–свидетельство.'
        r['scenario_status']='описан' if key in prior else 'пока не описан'
        r['scenario_id']=f'K1.5:{key}' if key in prior else ''
        r['scenario_description']=prior.get(key,{}).get('scenario','')
        r['readiness']='недостаточно данных'
        r['readiness_reason']=prior.get(key,{}).get('conditions','')
        r['local_compatibility']='недостаточно данных'
        r['scenario_excluded']=None
        if key=='lyadsky' and opposition[key]:
            r['local_compatibility']='противоречие выявлено'
            r['compatibility_reason']='Для составляющей с популяризацией есть пожелание сохранить место от роста известности. Допустимость конкретных работ и изменение потока не установлены.'
        if key=='smena' and support[key]:
            r['local_compatibility']='поддержка выявлена'
            r['compatibility_reason']='Есть рекомендация культурной площадки гостям. Часы, вход и применимость к конкретной программе требуют проверки.'

    # An observed episode may also establish risk for a documented recurring use,
    # but the test still requires a particular recurring activity and its overlap.
    for key,eid,interest,activity in [
        ('baumana','L4-AG67-117+118','Избегание улицы из-за шума зазывал и навязчивых экскурсий.','Экскурсионное использование улицы Баумана по Т1'),
        ('water_riviera','LE01688','В туристический сезон житель избегает посещения аквапарка из-за наплыва.','Посещение аквапарка «Ривьера» в туристический сезон'),
        ('lyadsky',next(iter(sorted(opposition['lyadsky'])),''),'Пожелание ограничить рост популярности сада.','Сценарий интерпретации сада из прежнего К1.5'),
    ]:
        u=units[key]
        scenario_id=f'K1.5:{key}' if key=='lyadsky' else f'USE:{key}'
        if key=='baumana':
            checks=(1,1,1,None)
            basis='Улица названа в обоих источниках. В Т1 раскрыта экскурсионная позиция, но в анкете участок и условия работы зазывал не указаны. Нужна привязка механизма к конкретной практике предложения.'
        elif key=='water_riviera':
            checks=(1,1,1,1)
            basis='Один аквапарк и один период — туристический сезон. Сезон прямо назван в полевой записи DOC01:P29 вместе с туристским наплывом и отказом от посещения. Внутренняя часть комплекса не определена.'
        else:
            checks=(1,1,None,None)
            basis='Сад определён. В прежнем сценарии не установлено, как интерпретация повлияет на поток, в какой части сада и в какое время.'
        scenario=dict(zip(('SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP'),checks))
        u.result.update(scenario)
        u.result['risk_scenario_id']=scenario_id
        u.result['risk_local_evidence_id']=eid
        u.result['risk_spatial_and_temporal_basis']=basis
        for field in ('INCOMPATIBILITY','OVERLAP'):
            if scenario[field] is None:
                u.uncertain[field]=basis
        scenario_source=' | '.join(dict.fromkeys(e['source'] for e in u.evidence['C'])) if key=='baumana' else (
            ref(sources['DOC01'],'P29') if key=='water_riviera' else
            ref(BASE/'Таблицы/Потенциал_проверка_случаев.csv','lyadsky'))
        risks.append(dict(scenario_id=scenario_id,local_evidence_id=eid,affected_object_id=key,
                          scenario_description=activity,incompatibility_description=interest,
                          spatial_and_temporal_basis=basis,**scenario,
                          scenario_source=scenario_source))
        if checks==(1,1,1,1):
            u.add('RISK',scenario_id,eid,risks[-1]['scenario_source'],interest,basis)
    return local,conflict,risks
