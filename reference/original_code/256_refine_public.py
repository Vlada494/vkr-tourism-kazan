import json,pathlib
c=json.loads(pathlib.Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=pathlib.Path(c['root']);p=r/'Исходники сборки/public_data.json';d=json.loads(p.read_text(encoding='utf-8'));D=json.loads((pathlib.Path(c['export'])/'05_Редактируемые_материалы/sources/diagnosis_20261210.js').read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'));P={f['properties']['hex_id']:f['properties'] for f in D['hexes']['features']}
for cell in d['cells']:
 q=P[cell['id']];cell['reasons']=list(q.get('potential_role',[]))+list(q.get('restriction_basis',[]))
 if q.get('bridge'):cell['reasons'].append('Расчёт прохода в графе: '+str(q['bridge'].get('path_min'))+' мин. Роль: '+str(q['bridge'].get('role')))
 for chain in q.get('chains',[]):
  if isinstance(chain,dict):cell['reasons'].append('Цепочка по сети: '+str(chain.get('walk_min','время не установлено'))+' мин')
p.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
base=json.loads((r/'Проверка/Эксперименты/baseline.json').read_text(encoding='utf-8'))
for name in ['no_O','no_K','no_U']:
 a=json.loads((r/('Проверка/Эксперименты/'+name+'.json')).read_text(encoding='utf-8'));b=set(base['included_ids']);s=set(a['included_ids']);print(name,a['tourist'],a['connector'],a['fragments'],'retained',len(b&s),'lost',len(b-s),'new',len(s-b),'conn kept',len(set(base['connector_ids'])&set(a['connector_ids'])))
