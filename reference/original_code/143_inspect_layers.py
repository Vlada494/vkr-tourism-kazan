from inspect_data import *
from collections import Counter
from pathlib import Path
import zipfile

def manifest():
    p=ROOT/'2026-11-12/3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
    z=zipfile.ZipFile(p)
    q=zipfile.ZipFile(__import__('io').BytesIO(z.read(z.namelist()[0])))
    import xml.etree.ElementTree as e
    root=e.fromstring(q.read(next(n for n in q.namelist() if n.endswith('.qgs'))))
    print('p1–p4 datasets')
    for d in sorted({n.text.split('|')[0] for n in root.findall('.//datasource') if n.text}):
        p=Path(d.replace('\\','/'))
        print(d, p.exists())
        if p.is_file() and p.suffix=='.gpkg':
            print(' ',[r['table_name'] for r in sql(p,'select * from gpkg_contents')])

if __name__=='__main__':
    manifest()
    b=BASE/'Казань_К1_Пункт6.gpkg'
    q=TOUR/'gis/tourism_series.gpkg'
    for r in sql(b,"select key,doc,restriction from legal_regimes"):
        print('REG',r['key'],r['doc'][:38],r['restriction'].replace('\r',' ').replace('\n',' ')[:175])
    for table in ('f3_archive_routes','f3_node_audit','gazetteer','qa_unresolved_evidence'):
        show([(q,[table])])
    for r in sql(q,"select link_id,source_url from f3_link_sources where link_id like 'O34%'"):
        print('archive',r)
    print('M observations',Counter((r['status'],bool(r['place_id']),bool(r['ambiguity'])) for r in sql(q,'select status,place_id,ambiguity from mention_register')))
    print('coords',sql(b,'select table_name,srs_id from gpkg_geometry_columns'))
