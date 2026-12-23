import json,sqlite3,random,hashlib
from pathlib import Path
from collections import defaultdict
R=Path('outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07');O=Path('outputs/Интерактивная_карта_и_проверка_2026-12-08');S=Path('sites/kazan-tourism/dist');D=json.loads((S/'data.json').read_text(encoding='utf-8'))
a=json.loads((R/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'));b=json.loads((R/'Все_позиции_программ.json').read_text(encoding='utf-8'))
expected=defaultdict(lambda:{'K':set(),'U':set(),'O':set(),'places':set()});pids=set()
for r in a+b:
 if r['state'] not in {'mapped','mapped_after_geometry_recovery'}:continue
 k='U' if r['source']=='U' else 'K' if r['source']=='К' else 'O';pids.add(r['place_id'])
 for h in r['hex_ids']:expected[h][k].add(r['source_id']);expected[h]['places'].add(r['place_id'])
assert set(D['objects'])==pids and len(pids)==413
for f in D['hexes']['features']:
 p=f['properties'];h=p['hex_id'];e=expected[h]
 for k in ['K','U','O']:assert p[k]==len(e[k]) and set(p['sources'][k])==e[k]
 assert set(p['places'])==e['places'];assert all(pid in D['objects'] for pid in p['places'])
 if p['index_pct'] is not None:assert abs(p['index_pct']-(100*p['K']/26+100*p['U']/570+100*p['O']/33)/3)<1e-9
assert sum(f['properties']['status']=='tourism' for f in D['hexes']['features'])==289
assert sum(f['properties']['status']=='connector' for f in D['hexes']['features'])==63
assert sum(f['properties']['status']=='official_only' for f in D['hexes']['features'])==38
assert len(D['object_geometries']['features'])==len(D['objects'])
assert all(48<=o['marker'][0]<=50 and 55<=o['marker'][1]<=57 for o in D['objects'].values())
assert all(h in {f['properties']['hex_id'] for f in D['hexes']['features']} for o in D['objects'].values() for h in o['hexes'])
sample=json.loads((O/'10_случайных_пар.json').read_text(encoding='utf-8'));selected=random.Random(sample['seed']).sample(sorted(a,key=lambda r:(r['source_id'],r['place_id'])),10)
assert [(x['review_id'],x['place_id']) for x in sample['sample']]==[(x['source_id'],x['place_id']) for x in selected]
assert len({(x['review_id'],x['place_id']) for x in sample['sample']})==10
assert not any('audit' in p.name or 'провер' in p.name.lower() for p in S.rglob('*') if p.is_file())
result={'passed':True,'framework_hexes':352,'official_only_hexes':38,'places':len(pids),'point_markers':sum(len(o.get('markers',[o['marker']])) for o in D['objects'].values()),'cell_counts_and_unique_sources_match_final_ledger':True,'same_formula':True,'all_localized_places_have_geometry_and_marker':True,'random_sample_reproducible':True,'sample_count':10,'sampling_seed':sample['seed'],'audit_absent_from_public_site':True,'interactive_data_sha256':hashlib.sha256((S/'data.json').read_bytes()).hexdigest()}
(O/'Проверка_интерактивной_карты.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
