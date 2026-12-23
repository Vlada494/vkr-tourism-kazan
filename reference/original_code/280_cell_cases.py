from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
d=json.loads((root/'05_Редактируемые_материалы/sources/diagnosis_20261210.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
cases=[]
for f in d['hexes']['features']:
 p=f['properties'];obs=[d['objects'][i]for i in p.get('object_ids',[])];tt=[o['name']for o in obs if o['types_v6']['influence']];ll=[o['name']for o in obs if o['types_v6']['local']];both=[o['name']for o in obs if o['types_v6']['influence']and o['types_v6']['local']]
 tourist_only=[o['name']for o in obs if o['types_v6']['influence']and not o['types_v6']['local']]
 local_only=[o['name']for o in obs if o['types_v6']['local']and not o['types_v6']['influence']]
 if tourist_only and local_only:cases.append(dict(hex_id=p['hex_id'],tourist_places=tourist_only,resident_places=local_only,other_common_places=both))
(root/'06_Проверка/Совпадение_разных_мест.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
print(cases[:8]);print('n',len(cases))
