from pathlib import Path
import csv, json, sqlite3, zipfile, re
from collections import Counter
from openpyxl import load_workbook

b = Path.cwd().parent
y = b.parent/'2026-11-11'
l = y/'files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3'
t = y/'python-570-3-html-json-570/outputs/NIR-3-T1-T4'
def db(f):
    conn = sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)
    conn.row_factory = sqlite3.Row
    return conn
def read(f, delimiter=';'):
    with f.open(encoding='utf-8-sig',newline='') as s:
        return list(csv.DictReader(s,delimiter=delimiter))
def get(db,q):
    return [tuple(r) for r in db.execute(q)]

p = db(t/'gis/tourism_series.gpkg')
print('Т1',get(p,'select kind,period,program_status,count(*),count(distinct program_id) from program_position group by 1,2,3'))
print('Т1 статус',get(p,'select kind,period,status,role_in_program,count(*) from program_position group by 1,2,3,4'))
print('Т1 примеры',get(p,"select program_id,period,kind,canonical_name,place_id,status,role_in_program from program_position where place_id in ('kaban','kremlin','kaban_emb','baumana') limit 15"))
m = db(t/'gis/mentions_m.gpkg')
print('Т2 pairs dup',get(m,'select count(*),count(distinct review_id||char(9)||object_id) from m_pair_index'))
print('Т2 geometry',get(m,'select geo_type,precision,count(*),sum(M) from m_catalog group by 1,2'))
print('Т4 статусы',Counter(r['status'] for r in read(t/'tables/Т4_Проверка_привязок_на_карте_проблем.csv',',')))
z = next((b/'3-3-qgis-4-3-1/work/p1_atlas').glob('Казань*.qgz'))
with zipfile.ZipFile(z) as zz:
    for n in zz.namelist():
        if n.endswith('.gpkg') and 'osm_city_context' not in n:
            out=Path.cwd()/'work'/n
            out.write_bytes(zz.read(n))
            d=db(out)
            print(n,get(d,'select table_name,srs_id from gpkg_contents'))
            for table, _ in get(d,'select table_name,srs_id from gpkg_contents'):
                if table.endswith('_250') or table in ['barrier_lines','barrier_points','heritage_okn','heritage_protection_zones','heritage_okn_territories','heritage_historic_settlement','walk_origin_hex']:
                    print(table,' '.join(x[1] for x in get(d,'pragma table_info('+table+')')))
w=load_workbook(y/'files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_4/Л2.4_Свод_и_пересечения.xlsx',read_only=True,data_only=True)
for s in w:
    print(s.title,s.max_row,s.max_column,list(s.values)[:2])

lv=read(l/'03_Таблицы/01_Значения.csv')
le=read(l/'03_Таблицы/12_Л4_Свидетельства_AG_AW.csv')
g={r['ID места']:[r['Название'],r['Тип геометрии'],r['Отображение Л2.2']] for r in reversed(lv) if r['ID места']}
for r in le:
    if r['ID места'] and r['ID места'] not in g:
        g[r['ID места']]=[r['Место'],'',r['Привязка']]
tg={i:[n,t,s] for i,n,t,s in get(p,'select place_id,canonical_name,geometry_type,status from gazetteer')}
mg={i:[n,t,s] for i,n,t,s in get(m,'select object_id,object,geo_type,source_place_id from m_catalog')}
def save(fn,items):
    with (Path.cwd()/'work'/fn).open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,delimiter='\t').writerows([[i,*r] for i,r in items.items()])
save('local.tsv',g); save('tour.tsv',tg); save('mentions.tsv',mg)
print('T1,T2 общие id',len(tg.keys()&mg.keys()), 'local',len(g.keys()&mg.keys()),len(g.keys()&tg.keys()))
print('Л3',[(r['ID места'],r['Название'],r['Участники']) for r in lv if r['Панель']=='BB'])
print('Л4 явная связь',[(r['ID Л4'],r['ID места'],r['Привязка'],r['Дословный фрагмент']) for r in le if r['Связь с туризмом']])
