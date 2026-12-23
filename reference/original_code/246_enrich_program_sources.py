from pathlib import Path
import json
C=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));R=Path(C['root']);p=R/'Исходники сборки/public_data.json';d=json.loads(p.read_text(encoding='utf-8'));T=json.loads((Path(C['export'])/'05_Редактируемые_материалы/sources/tourism_20261207.json').read_text(encoding='utf-8-sig'));cross={x['public_id']:x for x in json.loads((R/'Исходники сборки/Приватные данные/Таблица_соответствий_свидетельств.json').read_text(encoding='utf-8'))}
for o in d['objects'].values():
 for e in o['evidence']:
  x=cross[e['id']]
  if x.get('source') in ['O','K']:
   record=T['programs'].get(x.get('original_source'),{});url=record.get('url','')
   if url.startswith(('https://','http://')):e['url']=url
p.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
