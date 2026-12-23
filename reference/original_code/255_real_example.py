import json,pathlib,sqlite3
c=json.loads(pathlib.Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=pathlib.Path(c['root']);p=pathlib.Path(c['qualified'])/'gis/Kazan_Tourism_Boundary.gpkg';db=sqlite3.connect('file:'+str(p)+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;P={x['id']:x for x in json.loads((r/'Исходники сборки/public_data.json').read_text(encoding='utf-8'))['cells']}
for row in db.execute('select hex_id,K,U,O from hex_all where O>0 and K=0 and U=0 order by hex_id'):
 h=row['hex_id']
 if h in P and not P[h]['inside']:
  rows=[dict(x)for x in db.execute('select * from program_source_ledger')if h in json.loads(x['hex_ids'])];out=dict(cell=dict(row),program_records=rows,public_cell=P[h]);(r/'Проверка/Пример_упоминание_вне_каркаса_ПРИВАТНО.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(dict(row));print([(x['name'],x['source_id'])for x in rows]);break
else:print('NO MATCH')
