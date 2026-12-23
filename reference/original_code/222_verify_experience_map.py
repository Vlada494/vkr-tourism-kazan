import json,csv,sqlite3,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path('outputs/Оценки_туристского_опыта_Казани_2026-12-08');R=Path('outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07');DIST=Path('sites/kazan-tourism/dist');E=json.loads((DIST/'experience-data.json').read_text(encoding='utf-8'));D=json.loads((DIST/'data.json').read_text(encoding='utf-8'))
with open(R/'sources/Реестр_570.csv',encoding='utf-8-sig') as f:reviews={r['id']:r for r in csv.DictReader(f)}
L={(r['source_id'],r['place_id']):r for r in json.loads((R/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'))};ids=[]
for r in E['evidence']:
 t=reviews[r['review_id']]['text'];assert t[r['quote_start']:r['quote_end']]==r['quote'];assert t[r['basis_start']:r['basis_end']]==r['basis'];assert t[r['context_start']:r['context_start']+len(r['context_quote'])]==r['context_quote'];assert r['place_id'] in D['objects'];assert L[(r['review_id'],r['place_id'])]['state']=='mapped';assert r['hex_ids']==L[(r['review_id'],r['place_id'])]['hex_ids'];assert not r['author_verified'];assert r['explained'];ids.append(r['evidence_id'])
assert len(ids)==len(set(ids))==250
points=json.loads((ROOT/'Оценки_туристского_опыта_точки.geojson').read_text(encoding='utf-8'));assert len(points['features'])==57
for f in points['features']:
 p=f['properties'];rows=[r for r in E['evidence'] if r['place_id']==p['place_id']];assert p['n_reviews']==len({r['review_id'] for r in rows})
 for pol,key in [('positive','n_positive'),('negative','n_negative'),('condition','n_condition')]:assert p[key]==len({r['review_id'] for r in rows if r['polarity']==pol})
summary=json.loads((ROOT/'Оценки_по_ячейкам.geojson').read_text(encoding='utf-8'));original={f['properties']['hex_id']:f for f in D['hexes']['features'] if f['properties']['status']!='official_only'};assert len(summary['features'])==352
for f in summary['features']:assert f['geometry']==original[f['properties']['hex_id']]['geometry']
assert hashlib.sha256((DIST/'data.json').read_bytes()).hexdigest()=='3c6b7371ae55e781d5f87ef6e5d67f95a64a2e944d0328737dc259f3abea9e06','Original map data changed'
db=sqlite3.connect(ROOT/'Туристский_опыт_Казань.gpkg');assert db.execute('pragma integrity_check').fetchone()[0]=='ok';assert db.execute('select count(*) from experience_evidence').fetchone()[0]==250;assert db.execute('select count(*) from experience_places').fetchone()[0]==57;assert db.execute('select count(*) from experience_hex_summary').fetchone()[0]==352;db.close()
result={'passed':True,'source_reviews':570,'mapped_units':250,'unique_mapped_reviews':175,'places':57,'literal_quotes_basis_and_context_offsets_verified':True,'localization_matches_agreed_review_place_ledger':True,'original_framework_data_sha256_unchanged':True,'unique_review_counts_verified':True,'geometry_and_352_hexes_unchanged':True,'gpkg_integrity_ok':True,'polarity':dict(Counter(r['polarity'] for r in E['evidence'])),'author_independent_validation':False}
(ROOT/'Проверка_карты_оценок.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
