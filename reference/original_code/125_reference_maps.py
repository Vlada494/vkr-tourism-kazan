from pathlib import Path
import sqlite3, re, json, zipfile
from pypdf import PdfReader
h=Path.home()
p=next((h/'Desktop/вкр').glob('Спецвыпуск*.pdf'))
r=PdfReader(p)
for i in range(291,304):
    print(i+1,' '.join((r.pages[i].extract_text() or '').split())[:1600 if i==299 else 320])
for f in [h/'Documents/Функциональные зоны.gpkg',h/'Documents/магазины1.gpkg']:
    print(f.name)
    with sqlite3.connect(f.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        print(db.execute('select table_name,srs_id,min_x,min_y,max_x,max_y from gpkg_contents').fetchall())
for f in [h/'Documents/Фукциональные зоны.geojson',h/'Documents/stadium.geojson',h/'Documents/university.geojson']:
    g=json.loads(f.read_text(encoding='utf-8'))
    if g.get('features'):
        a=g['features'][0]
        if a['geometry']:
            xy=a['geometry'].get('coordinates')
            while isinstance(xy,list) and isinstance(xy[0],list): xy=xy[0]
            print(f.name,len(g['features']),xy,str(a['properties'])[:500])
