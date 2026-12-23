from inspect_data import *
from collections import Counter
from urllib.parse import unquote
import json

k1=OLD/'НИР-3_К1/Таблицы'
l23=LOCAL/'NIR3_LOCAL_STAGE2_3/03_Таблицы'
l1=LOCAL/'NIR3_LOCAL_STAGE1/Данные'
qa=LOCAL/'NIR3_LOCAL_STAGE1_QA/Данные'
q=TOUR/'gis/tourism_series.gpkg'
b=BASE/'Казань_К1_Пункт6.gpkg'
ev=csv_rows(k1/'Свидетельства.csv')
ob=csv_rows(k1/'Объекты.csv')
qr=csv_rows(QUAL/'Реестр_кодированных_упоминаний.csv')
print('sql statuses')
for db, query in [
    (q,'select distinct behavior,status,ambiguity from mention_register'),
    (q,"select program_id,program_title,status,role_in_program,canonical_name,original_name from program_position where period='актуальный снимок' and (status in ('неоднозначно','пространственных сведений недостаточно') or role_in_program='состав не установлен')"),
    (q,'select link_id,source_type,source_id,description from f3_link_sources'),
    (b,'select category,source_status,count(*) n from heritage_okn group by 1,2'),
    (b,"select distinct category,subtype,foot,access,wheelchair,ramp from barrier_points where category='gate' and (foot in ('no','private') or access in ('no','private'))"),
    (b,'select * from legal_regimes limit 1'),
]:
    rows=sql(db,query)
    for x in rows[:42]:
        print(x)
print('FOCUS')
focus=[]
for r in ob:
    if any(s in r['name'].lower() for s in ('баумана','горкинско','швейцар','ля́дск','лядск','ривьера','смена','алафузов','миллениум','тукая','черное озеро','чёрное озеро')):
        print(r['id'],r['name'],r['unit'],r['geo_status'],r['scope'],r['geometry_detail'],r['source_ids'],[r[k] for k in ('O','C','M','L1','AX','AY','L4P')])
        focus.append(r['id'])
raw={r['ID свидетельства']:r for r in csv_rows(qa/'04_Опрос_свидетельства.csv')}
for metric in ('L1','AX','AY','BP'):
    print(metric)
    for e in [e for e in ev if e['metric']==metric and e['id'] and e['status'] in ('кодировано Л2.3','прямое пожелание')][:15]:
        r=raw.get(e['evidence_id'],{})
        print(e['id'],e['entity_id'],e['detail'],e['excerpt'],*[r.get(k) for k in ('Исходный фрагмент','Занятие','Качество / причина','Проверка')])
print('Interview local labels')
for x in csv_rows(l1/'07_Интервью.csv'):
    if x['Место / область'] and (x['Туризм'] or any(k in x['Место / область'].lower() for k in ('бауман','швейц','горкин','лядск','ривьер'))):
        print(*(x[k] for k in ('ID фрагмента','ID интервью','Роль','Категория','Место / область','Смысл','Туризм','Исходный фрагмент')))
print('Map readings w textual support')
for x in csv_rows(qa/'Элементы_Подтверждённое_чтение.csv'):
    if x['Текстовая опора'] not in ('','—'):
        print(*(x[k] for k in ('ID элемента','ID карты','ID интервью','На листе','Текстовая опора','ID места при совпадении')))
print('Survey full statuses')
for x in csv_rows(l1/'14_Ответы_и_статусы.csv'):
    if x['ID анкеты']=='R066' and x['Вопрос'] in ('Q_AG','Q_AW','Q_BB','Q_AH','Q_AX','Q_AY','Q_H','Q_AE'):
        print(x)
