from inspect_data import *
from collections import Counter

k1=OLD/'НИР-3_К1/Таблицы'
l23=LOCAL/'NIR3_LOCAL_STAGE2_3/03_Таблицы'
q=TOUR/'gis/tourism_series.gpkg'
ev=csv_rows(k1/'Свидетельства.csv')
ob=csv_rows(k1/'Объекты.csv')
qr=csv_rows(QUAL/'Реестр_кодированных_упоминаний.csv')
print('objects',Counter((x['unit'],x['geo_status'],bool(x['scope'])) for x in ob))
print('events',Counter((x['metric'],x['status']) for x in ev))
for m in ['O','C','M','L1','AX','AY','BP','L4P','L4T']:
    print(m,[x for x in ev if x['metric']==m][:1])
print('QUAL',Counter((x['source_type'],x['case_id']) for x in qr if x['source_type']!='survey'))
print('qual places',Counter((x['source_type'],x['geo_status']) for x in qr))
show([(q,['t2_confirmed_visits','t2_evidence','t2_places','mention_register','f3_links','f3_routes','program_checks']),
      (QUAL/'Локальное_поле_Казань.gpkg',['local_interview_places','local_mental_map_places'])])
for x in sql(q,"select kind,period,status,role_in_program,count(*) n from program_position group by 1,2,3,4"):
    print(x)
for p in list((LOCAL/'NIR3_LOCAL_STAGE1_QA/Данные').glob('*.csv'))+list((LOCAL/'NIR3_LOCAL_STAGE1/Данные').glob('*.csv')):
    print('local file',p.name, len(csv_rows(p)), list(csv_rows(p)[0]) if csv_rows(p) else [])
for x in csv_rows(l23/'12_Л4_Свидетельства_AG_AW.csv'):
    if x['Связь с туризмом'] or 'баумана' in x['Дословный фрагмент'].lower() or 'турист' in x['Дословный фрагмент'].lower():
        print('conf', *(x[k] for k in ('ID Л4','ID анкеты','ID места','Место','Причины','Дословный фрагмент','Связь с туризмом')))
for x in qr:
    if x['source_type']=='interview' and ('tourism_conflict' in x['themes'] or any(y in x['quote'].lower() for y in ('турист','экскурс'))):
        print('iq',*(x[k] for k in ('evidence_id','case_id','locator','place_key','themes','quote')))
