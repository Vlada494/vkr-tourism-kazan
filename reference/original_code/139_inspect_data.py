from pathlib import Path
import csv, sqlite3, collections, sys

ROOT=Path.cwd().parents[1]
OLD=ROOT/'2026-11-12/files-pasted-by-the-user-3/outputs'
TOUR=ROOT/'2026-11-11/python-570-3-html-json-570/outputs/NIR-3-T1-T4'
LOCAL=ROOT/'2026-11-11/files-pasted-by-the-user-3/outputs'
QUAL=ROOT/'2026-10-01/1-2-gis-qgis-kml-geojson/work/local_field_20261027/deliverables'
BASE=OLD/'НИР-3_К1_Пункт6'

def csv_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        first=f.readline()
        f.seek(0)
        return list(csv.DictReader(f,delimiter=';' if first.count(';')>first.count(',') else ','))

def sql(db,query):
    with sqlite3.connect(db) as c:
        c.row_factory=sqlite3.Row
        return [dict(r) for r in c.execute(query)]

def show(tables):
    for db, names in tables:
        print('\n',db.name)
        for name in names:
            fields=sql(db,f'pragma table_info("{name}")')
            if fields:
                fields=[x['name'] for x in fields if x['type'] not in ('POINT','MULTIPOINT','LINESTRING','MULTILINESTRING','MULTIPOLYGON','POLYGON','GEOMETRY','BLOB')]
                columns=','.join(f'"{k}"' for k in fields)
                rows=sql(db,f'SELECT {columns} FROM "{name}" LIMIT 2')
                print(name,sql(db,f'SELECT count(*) n FROM "{name}"')[0]['n'],fields)
                for r in rows:
                    print('  ',{k:(v[:190] if isinstance(v,str) else v) for k,v in r.items()})

if __name__=='__main__':
    if sys.argv[1]=='sql':
        for db in (TOUR/'gis/tourism_series.gpkg',TOUR/'gis/mentions_m.gpkg',BASE/'Казань_К1_Пункт6.gpkg',ROOT/'2026-11-12/new-chat/outputs/NIR3_STAGE5_COMPARISON/Сопоставление.gpkg'):
            print(db.name,[(r['table_name'],r['data_type']) for r in sql(db,'select * from gpkg_contents')])
        show([
            (TOUR/'gis/tourism_series.gpkg',['program_position','f3_link_sources']),
            (TOUR/'gis/mentions_m.gpkg',['m_catalog','m_pair_index','m_places_points','m_places_areas']),
            (BASE/'Казань_К1_Пункт6.gpkg',['k1_point','k1_line','k1_area','heritage_okn','heritage_cultural_sites','heritage_okn_territories','heritage_protection_zones','barrier_points','barrier_lines','t3_routes']),
        ])
    else:
        paths=list((OLD/'НИР-3_К1/Таблицы').glob('*.csv'))
        paths+=list((TOUR/'tables').glob('Т2*.csv'))
        paths+=list((LOCAL/'NIR3_LOCAL_STAGE2_3/03_Таблицы').glob('*.csv'))
        paths += [QUAL/'Реестр_кодированных_упоминаний.csv', LOCAL/'NIR3_LOCAL_STAGE1_QA/Данные/24_Соответствие_ID.csv']
        for path in paths:
            r=csv_rows(path)
            print(path.name,len(r),list(r[0]) if r else '-')
            if r:
                print('  ',{k:v[:125] for k,v in r[0].items() if v})
