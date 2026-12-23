"""Сверяет QA с анкетами и сохраняет проверенные свидетельства Л2.3."""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT/'04_Код/Источники'
QA=ROOT.parent/'NIR3_LOCAL_STAGE1_QA/Л1_Локальные_данные_QA.xlsx'
ROLES={'A':'Прямое избегание','E':'Отрицательная оценка или неудобство','C':'Контекст ответа'}
REASONS={
    'crowd':'Скопление людей','feel':'Неприятное восприятие среды','built':'Застройка и благоустройство',
    'safe':'Ощущение небезопасности','clean':'Грязь или запах','noise':'Шум, в том числе визуальный',
    'walk':'Пешеходные барьеры','transport':'Транспортные неудобства','access':'Удалённость и трудность поездки',
    'traffic_unspecified':'Трафик без уточнения','road':'Состояние дорог','light':'Освещение',
    'memory':'Неприятные воспоминания и ассоциации','social':'Субъективное восприятие социальной среды',
    'service':'Опыт обслуживания','routine':'Усталость от частых посещений','unspecified':'Причина не раскрыта',
    'need':'Отсутствие потребности или маршрута','unfamiliar':'Место мало знакомо',
}

def clean(value):
    return ' '.join(str(value or '').split())

def match_redaction(raw,edited):
    if raw==edited:
        return True
    parts=re.split(r'(\[[^]]+изъят[^]]*\])',edited)
    return len(parts)>1 and re.fullmatch(''.join('.+?' if i%2 else re.escape(s) for i,s in enumerate(parts)),raw) is not None

def doc_paragraph(path,locator):
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(path) as doc:
        tree=ET.fromstring(doc.read('word/document.xml'))
    paragraphs=tree.findall('w:body/w:p',ns)
    paragraph=paragraphs[int(locator.removeprefix('P'))-1]
    return clean(''.join(n.text or '' for n in paragraph.findall('.//w:t',ns)))

def interview_rows(sheet,roles,sources):
    choices={
      'IV_392706d0fd7a':('Подход к остановке','Дойти до остановки','',
         'Обход и переход через широкую дорогу','мне нужно минут 13. И здесь очень неудобно расположены остановки.'),
      'IV_d584f503dfcd':('Чёрное озеро и подходы','Посидеть, выпить кофе','Тихо','',
         'Тихо и всегда можно спуститься к тому же Черному озеру. Прикольно посидеть, попить кофе.'),
      'IV_c4c1bbb9ee28':('Пешеходный путь без точных границ','Пеший путь','Отделённый пешеходный маршрут',
         'Дискомфорт рядом с дорогой','Ну дискомфорт, потому что здесь как бы дорога такая плотная, то есть не хватает. Но при этом они постарались сделать пешеходный маршрут отделённый.'),
      'IV_2530b0745a48':('Кремлёвская набережная','','','', 'Не знаю, туристы, скопление людей.'),
      'IV_8c0fe8f01b33':('Улица Баумана','Место встречи с друзьями','','Скопление людей',
         'там скопление людей огромное. Но как место встречи с друзьями, куда-нибудь сходить'),
      'IV_999df8cb6f8b':('Улица Баумана','','','Неприятное восприятие',
         'Не люблю Баумана, терпеть не могу больше.'),
      'IV_56a858fe6660':('Набережная Кабана','Предложение прогулки гостю','Благоустройство берегов','',
         'Можно побродить на облагороженной кабане, да, то есть с двух сторон там облагорожено, около кабана.'),
      'IV_dce628752c6e':('Центр Казани в будни','','','',
         'Нет, ну, мое представление, я тоже знаю, что когда я в центр приезжаю, в будни, там людей нет.'),
    }
    result=[]
    keyed={r[0]:r for r in sheet}
    checked={r[0]:r for r in roles}
    for eid,(place,action,quality,impact,fragment) in choices.items():
        row=keyed[eid]
        role=checked[eid][5] if eid in checked else row[8]
        assert role.startswith('Участник'),(eid,role)
        path=Path(sources[row[2]][3])
        assert sha256(path.read_bytes()).hexdigest()==sources[row[2]][5]
        assert clean(fragment) in doc_paragraph(path,row[4]),(eid,row[4],fragment)
        assert clean(fragment) in clean(checked[eid][6] if eid in checked else row[14]),eid
        result.append(dict(id=eid,participant=row[1],source_id=row[2],para=row[4],time=row[6] or '',role=role,
            place=place,action=action,quality=quality,impact=impact,quote=fragment,source=path.as_uri()))
    return result

def prepare(qa):
    workbook=load_workbook(qa,read_only=True,data_only=True)
    def rows(sheet):
        return list(workbook[sheet].values)[1:]
    sources={r[0]:r for r in rows('01_Источники')}
    source=Path(sources['S01'][3])
    digest=sha256(source.read_bytes()).hexdigest()
    assert digest==sources['S01'][5]
    raw_book=load_workbook(source,read_only=True,data_only=True)
    raw_sheet=raw_book['Sheet']
    raw=list(raw_sheet.values)
    current={r[0] for r in rows('02_Участники') if r[3]=='Нынешние'}
    assert len(current)==63
    questions={r[0]:r for r in rows('03_Вопросы')}
    for col in ('AG','AH','AW'):
        assert clean(raw[0][column_index_from_string(col)-1])==clean(questions['Q_'+col][1])
    statuses={(r[0],r[2]):r for r in rows('14_Ответы_и_статусы') if r[0] in current}
    den={r[1]:list(r[2:]) for r in rows('18_Знаменатели') if r[0]=='Нынешние'}
    geo={r[0]:list(r) for r in rows('20_Геометрии')}
    ev=defaultdict(list)
    for r in rows('04_Опрос_свидетельства'):
        if r[1] in current and r[3] in ('Q_AG','Q_AH','Q_AV','Q_AW'):
            ev[r[4]].append(r)
    cell_answers={}
    for rid in sorted(current):
        idx=int(rid[1:])
        for q in ('AG','AH','AV','AW'):
            c=f'{q}{idx+1}'
            record=statuses[rid,'Q_'+q]
            assert record[3]==c,(rid,c,record)
            literal=clean(raw[idx][column_index_from_string(q)-1])
            redacted=clean(record[5])
            assert match_redaction(literal,redacted),(rid,c)
            cell_answers[c]=dict(cell=c,id=rid,question=q,status=record[4],text=redacted,
                                 source=source.as_uri()+'#Sheet!'+c,evidence=sorted({e[0] for e in ev[c]}))
    themes={r[3]:r for r in rows('06_Опрос_темы') if r[:3]==('Нынешние','Ценимое качество','Q_AI')}
    choices=dict(s.split(' = ',1) for s in questions['Q_AI'][2].split(' | '))
    quality=[]
    for col,label in choices.items():
        index=column_index_from_string(col)-1
        ids=[rid for rid in sorted(current) if clean(raw[int(rid[1:])][index])]
        assert all(clean(raw[int(rid[1:])][index])==clean(label) for rid in ids)
        assert all((col in (statuses[rid,'Q_AI'][6] or '').split(' | '))==(rid in ids) for rid in current)
        if label in themes:
            assert (len(ids),set(ids))==(themes[label][4],set(themes[label][11].split())),col
        else:
            assert col=='AU'
        quality.append(dict(code=col,name=clean(label),n=len(ids),ids=ids,
                            cells=[col+str(int(rid[1:])+1) for rid in ids]))
    assert len({rid for r in quality for rid in r['ids']})==den['Q_AI'][1]==63

    overlaps=[]
    options=dict(s.split(' = ',1) for s in questions['Q_BC'][2].split(' | '))
    for rid in sorted(current):
        idx=int(rid[1:])
        selected=[c for c,v in options.items() if clean(raw[idx][column_index_from_string(c)-1])]
        expected=(statuses[rid,'Q_BC'][6] or '').split(' | ')
        assert selected==[c for c in expected if c],rid
        assert all(clean(raw[idx][column_index_from_string(c)-1])==clean(options[c]) for c in selected)
        if 'BL' in selected and len(selected)>1:
            overlaps.append(dict(id=rid,columns=selected,cells=[f'{c}{idx+1}' for c in selected],
                variants=[clean(options[c]) for c in selected],source=source.as_uri()+f'#Sheet!BL{idx+1}'))
    assert {'R019','R070'}<={r['id'] for r in overlaps}

    reviews=[]
    errors=[]
    for line in (INPUT/'Решения_AG_AW.tsv').read_text('utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        cell,role,pid,causes,excerpt,flag=line.split('|')
        answer=cell_answers[cell]
        assert answer['status']=='Содержательно',cell
        pid='' if pid=='-' else pid
        name=geo[pid][1] if pid else ''
        quote=answer['text'] if excerpt=='=' else clean(excerpt)
        if quote not in answer['text']:
            errors.append((cell,quote,answer['text']))
        evidence=sorted({r[0] for r in ev[cell] if r[8]==(pid or None)})
        codes=causes.split(',') if causes else []
        reviews.append(dict(key=f"L4-{cell}-{len(reviews)+1:03}",cell=cell,id=answer['id'],q=answer['question'],
            role=role,role_name=ROLES[role],pid=pid,name=name,causes=[REASONS[c] for c in codes],quote=quote,
            flags=flag.split(',') if flag else [],qa_ids=evidence,source=answer['source']))
    assert not errors,errors
    substantive={c for c,r in cell_answers.items() if r['status']=='Содержательно' and r['question'] in ('AG','AW')}
    reviewed={r['cell'] for r in reviews}
    assert substantive==reviewed,(sorted(substantive-reviewed),sorted(reviewed-substantive))
    for r in reviews:
        r['qa_context']=cell_answers[r['cell']]['evidence']
    practice=[]
    for pid,cell,action,quality_text,excerpt in [
        ('gorkomet','AV5','Прогулка ребёнка','Ребёнку нравится там гулять','Потому-что сыну нравится там гулять'),
        ('L1_427970b4afde','AH46','Прогулки по центру','','Прогулки по центру'),
        ('korston','AH66','Названы фудмолл и кинотеатр','','фудмолл и кинотеатр в корстоне'),
        ('uritsky','AG33','','Красота парка','изумительно красивому парку Урицкого'),
    ]:
        a=cell_answers[cell]
        assert excerpt in a['text']
        linked=cell_answers['AH5'] if cell=='AV5' else a
        assert cell!='AV5' or linked['text']=='Ометьевский лес'
        practice.append(dict(pid=pid,place=geo[pid][1],action=action,quality=quality_text,impact='',quote=excerpt,
                            id=a['id'],cell=linked['cell']+' + '+cell if cell=='AV5' else cell,
                            evidence=sorted(set(a['evidence']+linked['evidence'])),source=a['source']))
    interviews=interview_rows(rows('07_Интервью'),rows('28_Роли_реплик'),sources)
    relevant={r['pid'] for r in reviews if r['pid']}
    result=dict(qa=str(qa.resolve()),qa_hash=sha256(qa.read_bytes()).hexdigest(),raw=str(source),raw_hash=digest,
        source_gpkg=sources['S17'][3],current=sorted(current),quality=quality,overlaps=overlaps,
        questions={q:questions['Q_'+q][1] for q in ('AG','AH','AI','AW','BC')},
        denominators={q:den['Q_'+q] for q in ('AG','AH','AI','AV','AW','BC')},
        raw_answers=[r for r in cell_answers.values() if r['question'] in ('AG','AW')],
        free_qualities=[r for r in cell_answers.values() if r['question']=='AV' and r['status']=='Содержательно'],
        reviews=reviews,geo={p:geo[p] for p in sorted(relevant)},practice=practice,interviews=interviews)
    (INPUT/'qa_l23.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('AG/AW:',len(substantive),'содержательных ответов,',len(reviews),'проверенных фрагментов.')
    print('Совмещённый выбор BC–BM:',[r['id'] for r in overlaps])
    print('Качества:',[(r['code'],r['n']) for r in quality])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--qa',type=Path,default=QA)
    prepare(parser.parse_args().qa)
