import json,pathlib,collections,sys,sqlite3
B=pathlib.Path(r'C:\Users\Vlada\Documents\Codex')
def js(p):return json.loads(p.read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'))
D=js(B/'2026-12-08/new-chat/outputs/Казань_зоны_после_проверки/data.js')
for k in ['chains','bridge_paths']:
 print(k,len(D[k]['features']),[f['properties']for f in D[k]['features']][:2])
for i in ['baumana','uram','blacklake']:
 o=D['objects'][i];v=o['resident_v6'];print(i,'precision',o['precision']);print('evidence',[(e.get('kind'),e.get('quote'))for e in v['evidence']if e.get('kind') not in ['burden','practice']][:18]);print('new',v['new_conflicts'][:1])
print('names',[(i,o['name'])for i,o in D['objects'].items()if any(w in o['name'].lower()for w in ['ершов','нариман','урицк','кремль','чаш','кабан'])])
T=json.loads((B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/data.json').read_text(encoding='utf-8'))
for k in ['programs','reviews','paths']:
 print('tour',k,type(T[k]).__name__,str(T[k])[:400])
print('T object',next(iter(T['objects'].values())))
S=json.loads((B/'2026-12-08/ner-3/outputs/Пространственные_условия_Казани_2026-12-08/Карта/spatial-data.json').read_text(encoding='utf-8'))
print('spresource',S['layers']['okn']['features'][0]['properties']);print('resourceid',list(D['resources'])[:5])
for p in (B/'2026-12-10/google/outputs/Кингисепп_этапы_алгоритма_2026-12-11').rglob('*.geojson'):print('KING',p.relative_to(B),str(json.loads(p.read_text(encoding='utf-8'))['features'][0]['properties'])[:300])
net=sqlite3.connect(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
print('net tables',net.execute('select table_name,srs_id from gpkg_contents').fetchall())
print('road cols',net.execute('pragma table_info(roads_all)').fetchall())
