"""Verify the exported K1 matrices, traces, links, and workbook."""
from collections import Counter, defaultdict
import csv
from html.parser import HTMLParser
from pathlib import Path
import sqlite3
import sys
from urllib.parse import unquote
from zipfile import ZipFile

from openpyxl import load_workbook

out = Path(sys.argv[1]).resolve()


def rows(name):
    with (out/'Таблицы'/f'{name}.csv').open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files=[]

    def handle_starttag(self, tag, attrs):
        self.files.extend(val for name,val in attrs if name in ('href','src') and not val.startswith('#'))


obj={r['id']:r for r in rows('Объекты')}
grid={r['hex_id']:r for r in rows('Гексагоны')}
references=rows('Объекты_и_ячейки')
trace=rows('ID_по_ячейкам')
assert len(obj)==609 and len(grid)==11572
assert sum(r['type'] in 'ABCD' for r in obj.values())==134
assert sum(r['type'] in 'ABCD' for r in grid.values())==51
assert len({(r['hex_id'],r['metric'],r['entity_id']) for r in trace})==len(trace)
assert all(obj[key]['unit']=='Точка' and obj[key]['hex_id']==r['hex_id'] for r in trace for key in r['objects'].split())
assert all(r['id'] in obj and r['hex_id'] in grid for r in references)
trace_counts=Counter((r['hex_id'],r['metric']) for r in trace)
metrics={r['metric'] for r in trace}|{'L4T'}
for h,r in grid.items():
    for k in metrics:
        assert trace_counts[h,k]==int(r[k] or 0)
    if r['has_anchor']=='0':
        assert r['reach_10']=='' and r['walk_stop_min']==''
assert int(grid['KZN250_C1760_R24742']['M'])==192
assert obj['baumana']['L1_BB']=='11' and obj['baumana']['L4A_BB']=='4'
assert obj['moscow_market']['M']=='0' and obj['metro_dubrav']['M']==''

with sqlite3.connect(out/'Казань_К1.gpkg') as db:
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    assert db.execute('select count(*) from k1_registry').fetchone()==(len(obj),)
    assert db.execute('select count(*) from k1_hex').fetchone()==(len(grid),)
    assert db.execute("select count(*) from k1_hex where point_n>0").fetchone()==(131,)
    assert db.execute("select count(*) from k1_registry where hex_n is not null").fetchone()==(353,)

w=load_workbook(out/'Матрица_К1.xlsx',data_only=True)
workbook_objects={r[0]:r for r in list(w['Объекты'].values)[1:]}
for key, row in workbook_objects.items():
    src=obj[key]
    for col,k in [(5,'O'),(6,'C'),(7,'M'),(8,'L1'),(9,'AX'),(10,'AY'),(11,'BB'),(12,'BP')]:
        assert row[col]==(int(src[k]) if src[k] else None)
assert set(workbook_objects)==set(obj)
assert w['Ячейки с точками'].max_row==132
assert all(len(sheet.tables)==1 for sheet in w)
w.close()

links=Links()
links.feed((out/'Отчёт_К1.html').read_text(encoding='utf-8'))
assert all((out/unquote(s)).is_file() for s in links.files)
with ZipFile(out/'Казань_НИР-3_К1.qgz') as z:
    xml=z.read(next(n for n in z.namelist() if n.endswith('.qgs'))).decode('utf-8')
assert './Казань_К1.gpkg|layername=' in xml and 'К1.1 ·' in xml and 'К1.2 ·' in xml
print(f'{len(obj)} records, {len(grid)} hexagons, {len(trace)} unique hex/indicator/ID records. XLSX and report links match.')
