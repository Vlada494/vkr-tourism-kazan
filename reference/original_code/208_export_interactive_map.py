from pathlib import Path
import json,csv,random,html,hashlib,re,shutil
from collections import defaultdict,Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
W=Path(__file__).parent
# Reconstruct the already agreed localized geometries without writing or changing the static map.
s=(W/'rebuild_qualified_base.py').read_text(encoding='utf-8');s=s[:s.index('programledger=[]')]
a=s.index('if BASE.exists():');b=s.index('app=QgsApplication',a);s=s[:a]+s[b:]
exec(compile(s,str(W/'rebuild_qualified_base.py'),'exec'),globals())
MAPROOT=ROOT;OUT=W.parent/'outputs/Интерактивная_карта_и_проверка_2026-12-08';OUT.mkdir(exist_ok=True);DIST=W.parent/'sites/kazan-tourism/dist';DIST.mkdir(exist_ok=True)
actual=json.loads((MAPROOT/'Все_упоминания_и_привязки.json').read_text(encoding='utf-8'));programs=json.loads((MAPROOT/'Все_позиции_программ.json').read_text(encoding='utf-8'))
assert {(r['place_id'],r['source_id'],tuple(r['hex_ids']),r['state']) for r in ledger}=={(r['place_id'],r['source_id'],tuple(r['hex_ids']),r['state']) for r in actual},'Reconstructed attribution differs from the final map'
wgs=QgsCoordinateReferenceSystem('EPSG:4326');towgs=QgsCoordinateTransform(p.crs(),wgs,p)
def geo(g):
 gg=QgsGeometry(g);gg.transform(towgs);return json.loads(gg.asJson(6))
def ft(g,props):return {'type':'Feature','geometry':geo(g),'properties':props}
def fc(fs):return {'type':'FeatureCollection','features':fs}
GPKG=MAPROOT/'Карта/gis/Kazan_Tourism_Final.gpkg'
def final(key):return load(GPKG,key)
byhex=defaultdict(lambda:{'K':set(),'U':set(),'O':set(),'places':set()});byplace=defaultdict(lambda:{'K':set(),'U':set(),'O':set(),'hexes':set()});programmeta={}
for row in actual+programs:
 if row['state'] not in {'mapped','mapped_after_geometry_recovery'}:continue
 source='U' if row['source']=='U' else 'K' if row['source']=='К' else 'O';pid=row['place_id'];sid=row['source_id']
 for h in row['hex_ids']:byhex[h][source].add(sid);byhex[h]['places'].add(pid)
 byplace[pid][source].add(sid);byplace[pid]['hexes'].update(row['hex_ids'])
for row in positions:programmeta[row['program_id']]={'title':row['program_id'],'url':row['url'],'source':'K' if row['source']=='К' else 'O'}
# Read actual program names if provided by the original source registry.
for f in (SOURCE/'tables').glob('*.csv'):
 if 'Программ' in f.name or 'программ' in f.name:
  with open(f,encoding='utf-8-sig') as inp:
   for r in csv.DictReader(inp):
    sid=r.get('program_id',r.get('id',''));title=r.get('title',r.get('name',r.get('program','')))
    if sid in programmeta and title:programmeta[sid]['title']=title
reviewmeta={r['id']:{'title':r['title'],'url':r['url'],'site':r['site']} for r in reviews}
hexfeatures=[]
for f in final('hex_percent_metrics').getFeatures():
 if not f['included'] and f['status']!='official_only':continue
 hid=f['hex_id'];a={n:(float(f[n]) if n in ['pct_K','pct_U','pct_O','index_pct'] and not QgsVariantUtils.isNull(f[n]) else None if QgsVariantUtils.isNull(f[n]) else f[n]) for n in ['hex_id','K','U','O','status','index_pct','pct_K','pct_U','pct_O','n_food','n_toilet','n_rest_pts','n_categories']}
 a['places']=sorted(byhex[hid]['places']);a['sources']={k:sorted(byhex[hid][k]) for k in ['K','U','O']};hexfeatures.append(ft(f.geometry(),a))
objectfeatures=[];objects={};missing_geom=[]
for pid,a in sorted(byplace.items()):
 branches=[bg for (bp,br),bg in branch_geoms.items() if bp==pid]
 if pid not in geoms and not branches:missing_geom.append(pid);continue
 g=union_valid(branches) if branches else union_valid(localized_geoms.get(pid,[])) if pid in restricted else geoms[pid]
 # Program-supported bounded sections may not occur in a review.
 if not g and pid in cores:g=cores[pid]
 if not g or g.isEmpty():missing_geom.append(pid);continue
 # Keep the geometry only where this place has an actual source attribution.
 support=QgsGeometry.unaryUnion([hexes[h].geometry() for h in a['hexes'] if h in hexes]);g=g.intersection(support)
 if g.isEmpty():missing_geom.append(pid);continue
 point=g.interpolate(g.length()/2) if g.type()==QgsWkbTypes.LineGeometry else g.pointOnSurface()
 if point.isEmpty():point=g.centroid()
 objects[pid]={'name':records[pid]['name'],'K':sorted(a['K']),'U':sorted(a['U']),'O':sorted(a['O']),'hexes':sorted(a['hexes']),'marker':geo(point)['coordinates'],'linear':g.type()==QgsWkbTypes.LineGeometry,'area':g.type()==QgsWkbTypes.PolygonGeometry,'precision':records[pid].get('precision',''),'source':provenance.get(pid,'')}
 objectfeatures.append(ft(g,{'pid':pid}))
assert not missing_geom,missing_geom
services=[]
for f in final('service_points').getFeatures():
 if f['hex_id'] not in {x['properties']['hex_id'] for x in hexfeatures}:continue
 props={k:None if QgsVariantUtils.isNull(f[k]) else f[k] for k in ['osm_id','osm_url','category','kind','name','access_group','fee','opening_hours','hex_id']};services.append(ft(f.geometry(),props))
water=[ft(f.geometry().simplify(4),{}) for f in final('water').getFeatures()]
city=[ft(f.geometry().simplify(3),{}) for f in final('kazan_boundary').getFeatures()]
boundary=[ft(f.geometry(),{}) for f in final('walk15_extent').getFeatures()]
paths=[ft(f.geometry().simplify(1),{'distance_m':round(float(f['distance_m']))}) for f in final('walk15_paths').getFeatures()]
data={'meta':{'city':'Казань','data_date':'07.12.2026','site_date':'08.12.2026','hex_size':250,'tourism_hexes':289,'connector_hexes':63,'total_hexes':352,'official_only_hexes':38,'formula':'(100К/26 + 100У/570 + 100О/33) / 3','denominators':{'K':26,'U':570,'O':33},'unlocalized_review_pairs':485+24,'object_count':len(objects),'service_count':len(services)},'hexes':fc(hexfeatures),'objects':objects,'object_geometries':fc(objectfeatures),'water':fc(water),'city':fc(city),'boundary':fc(boundary),'paths':fc(paths),'services':fc(services),'reviews':reviewmeta,'programs':programmeta}
(DIST/'data.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8');(OUT/'Состав_интерактивной_карты.json').write_text(json.dumps(data['meta'],ensure_ascii=False,indent=2),encoding='utf-8')
# Separate reproducible simple random sample: no sampling or audit UI is put on the public map.
ordered=sorted(actual,key=lambda r:(r['source_id'],r['place_id']));sample=random.Random(20261208).sample(ordered,10);sampleout=[]
for n,row in enumerate(sample,1):
 rid=row['source_id'];pid=row['place_id'];rev=next(r for r in reviews if r['id']==rid);quotes=[w['quote'] for w in by_witness[(pid,rid)]]
 if not quotes:
  text=rev['text'];name=row['name'];m=re.search(re.escape(name.split('«')[0].strip()),text,re.I)
  quotes=[text[max(0,m.start()-150):m.end()+300] if m else 'Отдельная цитата не сохранена. Проверьте исходный текст по ссылке.']
 sampleout.append({'number':n,'review_id':rid,'place_id':pid,'place':row['name'],'review_title':rev['title'],'url':rev['url'],'quotes':list(dict.fromkeys(quotes)),'state':row['state'],'hex_ids':row['hex_ids'],'basis':row['reason'],'user_result':'','user_comment':''})
(OUT/'10_случайных_пар.json').write_text(json.dumps({'seed':20261208,'population':5169,'method':'simple random sample without replacement; random.Random(seed).sample(sorted pairs,10)','sample':sampleout},ensure_ascii=False,indent=2),encoding='utf-8')
htmlrows=[]
for row in sampleout:
 n=row['number'];state='Учтено на карте' if row['state']=='mapped' else 'Не расширяет границу: конкретный участок не установлен'
 htmlrows.append('<article><h2>'+str(n)+'. '+html.escape(row['place'])+'</h2><p>'+html.escape(row['review_title'])+' · <a target="_blank" rel="noopener" href="'+html.escape(row['url'],quote=True)+'">Открыть исходный отзыв</a></p>'+''.join('<blockquote>'+html.escape(q)+'</blockquote>' for q in row['quotes'])+'<p><b>Наше решение:</b> '+state+'</p><p class="meta">Отзыв '+row['review_id']+' · место '+html.escape(row['place_id'])+'</p><label>Твоя оценка <select data-key="'+str(n)+'-result"><option value="">Пока не проверено</option><option>Верно</option><option>Есть ошибка</option><option>Не могу определить</option></select></label><label>Комментарий<textarea data-key="'+str(n)+'-note" rows="2"></textarea></label></article>')
page="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>10 примеров для ручной проверки</title><style>body{font:17px/1.55 Arial;color:#263b40;background:#f4f6f5;max-width:900px;margin:24px auto;padding:0 18px}article{background:white;padding:22px;margin:18px 0;border:1px solid #d4ded9;border-radius:10px}h1{font-size:26px}h2{font-size:21px}blockquote{border-left:3px solid #829c91;margin:16px 0;padding:8px 18px;background:#f5f7f6}label{display:block;margin-top:14px}select,textarea,button{font:inherit;padding:8px;max-width:100%;box-sizing:border-box}textarea{display:block;width:100%}.meta{font-size:13px;color:#657274}button{cursor:pointer}a{color:#6b3247}@media print{body{background:white}article{break-inside:avoid}button{display:none}}</style><h1>10 случайных пар «отзыв — место»</h1><p>Формулу пересчитывать не нужно. Для каждого примера посмотри, действительно ли в цитате упоминается указанное место и согласна ли ты с нашим решением. При сомнениях открой исходный отзыв. Достаточно выбрать оценку и написать пару слов.</p><p>Это небольшая ручная проверка, а не оценка точности всего массива. Выбрано 10 пар из 5169 без повторений; фиксированное случайное зерно 20261208 позволяет повторить выборку. Ответы сохраняются только в этом браузере.</p><button id="export">Скачать мои ответы</button><button onclick="print()">Распечатать</button>"""+''.join(htmlrows)+"""<script>const key='kazan-review-audit-20261208';let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch{}document.querySelectorAll('[data-key]').forEach(e=>{e.value=saved[e.dataset.key]||'';e.addEventListener('input',()=>{saved[e.dataset.key]=e.value;localStorage.setItem(key,JSON.stringify(saved))})});document.getElementById('export').onclick=()=>{let b=new Blob([JSON.stringify({seed:20261208,checked_at:new Date().toISOString(),answers:saved},null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='Мои_10_проверок.json';a.click();URL.revokeObjectURL(a.href)};</script></html>"""
(OUT/'10_примеров_для_твоей_проверки.html').write_text(page,encoding='utf-8')
(OUT/'10_примеров_для_твоей_проверки.txt').write_text('10 случайных пар, seed=20261208, совокупность=5169.\n\n'+'\n\n'.join(str(r['number'])+'. '+r['place']+'\n'+r['url']+'\n'+'\n'.join(r['quotes'])+'\nРешение: '+r['state']+'\nМоя оценка: ________ Комментарий: ________' for r in sampleout),encoding='utf-8-sig')
print(json.dumps(data['meta'],ensure_ascii=False),flush=True)
