import collections,csv,difflib,json,re,sys
from functools import lru_cache
from pathlib import Path
from shapely.geometry import shape,Point,LineString,mapping
from shapely.ops import unary_union,transform,polygonize
from pyproj import Transformer
sys.stdout.reconfigure(encoding='utf-8');W=Path(__file__).resolve().parents[1]/'work/local_field_20261027'
P=json.loads((W/'places_expanded.json').read_text(encoding='utf-8'));E=json.loads((W/'coded_local_evidence.json').read_text(encoding='utf-8'))
used={e['place_key'] for e in E};refs=json.loads((W/'verified_gis_references.json').read_text(encoding='utf-8'))
osm=json.loads((W/'osm_named_public_places.json').read_text(encoding='utf-8'))['elements']
@lru_cache(maxsize=None)
def norm(s):return re.sub(r'[^\w]+',' ',str(s).lower().replace('ё','е')).strip()
@lru_cache(maxsize=None)
def core(s):
 stop={'улица','им','имени','цпкио','парк','сад','республики','татарстан','казанский','казанская','казань','музей','сквер','тц','трк','торговый','центр','государственный','набережная','проспект','переулок'}
 return ' '.join(w for w in norm(s).split() if w not in stop)
to_m=Transformer.from_crs(4326,32639,always_xy=True).transform
source_names={r['attributes'].get('object_name',''):r for r in reversed(refs) if r['table']!='osm_context_streets'}
overrides={
 'kremlin':'Музей-заповедник «Казанский Кремль»','kulsharif':'Мечеть Кул-Шариф','gorky':'Парк им.Горького',
 'kamal_new':'Татарский государственный Академический театр им. Галиасгара Камала',
 'kamal_old':'Татарский государственный Академический театр имени Галиасгара Камала, старое здание',
 'blacklake':'Парк «Чёрное озеро»','library':'Национальная библиотека Республики Татарстан',
 'opera':'Татарский академический государственный театр оперы и балета им. Мусы Джалиля',
 'tinchurin':'Татарский Государственный Театр Драмы и Комедии им. Карима Тинчурина',
 'bogorod':'Казанско-Богородицкий монастырь','oldbeliever':'Собор Покрова Пресвятой Богородицы',
 'paraskeva':'Церковь святой великомученицы Параскевы Пятницы','peterpaul':'Петропавловский собор',
 'ekiyat':'Театр кукол Экият','tukay_square':'Площадь Тукая','koltso':'ТЦ «Кольцо»',
 'station':'Вокзал «Казань-1»','north_station':'Вокзал «Казань-2»',
 'rivera':'Казанская Ривьера (комплекс)','wheel':'Колесо обозрения «Вокруг света»',
 'krylay':'Парк «Кырлай»','arena':'Ак Барс Арена','farmers':'Дворец Земледельцев',
 'syuyumbike':'Башня Сююмбике','tatderevnya':'Национальный комплекс «Туган Авылым»',
 'petzold':'Комплекс пивоваренного завода Петцольда','cирcus':'Казанский государственный цирк',
 'spas_water':'Храм-памятник павшим воинам в честь Нерукотворного Образа Спасителя',
 'korston':'Отель «Корстон»','metro_kozya':'Метро «Козья Слобода»',
 'metro_kreml':'Метро «Кремлевская»','metro_tukay':'Метро «Площадь Тукая»',
 'metro_sukon':'Метро «Суконная слобода»','metro_prospect':'Метро «Проспект Победы»','metro_yashlek':'Метро «Яшьлек»',
 'chempark':'Парк Сосновая Роща','uritsky':'Парк Урицкого','victorypark':'Парк Победы','krylya':'Парк Крылья Советов',
 'skazka':'Кафе «Сказка»','rowcenter':'Центр гребных видов спорта','allreligions':'Храм всех религий',
 'natmuseum':'Национальный музей Республики Татарстан','ippodrome':'Казанский ипподром',
 'ocean':'Казанский океанариум','chack':'Музей чак-чака','zoo':'Казанский зооботсад',
 'central_market':'Центральный рынок','moscow_market':'Московский рынок',
 'gorkomet':'Горкинско-Ометьевский лес','blue_lakes':'Голубые озёра','whiteflowers':'Бульвар Белые цветы',
 'urаm':'Молодежный экстрим-парк «УРАМ»','sandetsky':'Усадьба Сандецкого / Государственный музей изобразительных искусств РТ','itpark':'ИТ-парк им. Башира Рамеева',
}
# Correct visually similar Cyrillic key typos before use.
overrides['circus']=overrides.pop('cирcus');overrides['uram']=overrides.pop('urаm')
osm_overrides=json.loads((W/'geocoding_manual_choices.json').read_text(encoding='utf-8')) if (W/'geocoding_manual_choices.json').exists() else {}
street_groups=collections.defaultdict(list)
for r in refs:
 if r['table']=='osm_context_streets':street_groups[norm(r['attributes']['name'])].append(shape(r['geometry']))
if (W/'osm_city_named_streets.json').exists():
 street_groups=collections.defaultdict(list)
 for v in json.loads((W/'osm_city_named_streets.json').read_text(encoding='utf-8'))['elements']:
  pts=[(t['lon'],t['lat']) for t in v.get('geometry',[]) if t]
  if len(pts)>1:street_groups[norm(v['tags']['name'])].append(transform(to_m,LineString(pts)))
water=json.loads((W/'osm_local_linear_geometries.json').read_text(encoding='utf-8'))['elements'] if (W/'osm_local_linear_geometries.json').exists() else []
def score(q,name):
 a=norm(q);b=norm(name)
 if not a or not b:return 0
 if a==b:return 1.0
 if core(a)==core(b) and core(a):return .97
 if a in b or b in a:return .88-.003*abs(len(a)-len(b))
 return difflib.SequenceMatcher(None,core(a),core(b)).ratio()*.83
results=[];candidates=[]
for p in P:
 if p['key'] not in used:continue
 k=p['key'];r=dict(p);r.update(geometry=None,status='unresolved',geo_source='',geo_method='',geo_note='',confidence='unresolved')
 if p['kind']=='outside':r.update(status='outside_city',geo_note='Внешнее направление сохранено, в сетку Казани не включается.');results.append(r);continue
 if p['kind'] in ('ambiguous','broad'):
  r.update(status='broad_territory' if p['kind']=='broad' else 'needs_clarification',geo_note='Нет однозначной точной пространственной привязки для расчёта по 500-метровой сетке.')
  if p['kind']=='broad':
   for v in water:
    if v['type']=='relation' and norm(v.get('tags',{}).get('name',''))==norm(p['lookup']) and v.get('tags',{}).get('boundary')=='administrative':
     lines=[LineString([(n['lon'],n['lat']) for n in m['geometry'] if n]) for m in v.get('members',[]) if m.get('type')=='way' and m.get('role')=='outer' and len(m.get('geometry',[]))>1]
     polys=list(polygonize(unary_union(lines)))
     if polys:r.update(geometry=mapping(transform(to_m,unary_union(polys))),status='mapped_broad_area',geo_source='https://www.openstreetmap.org/relation/'+str(v['id']),geo_method='osm_administrative_polygon',confidence='whole_district_only',geo_note='Упомянут район целиком. Полигон служит контекстом; оценка не переносится во все гексагоны района.')
  results.append(r);continue
 if p['kind']=='linear':
  scores=sorted([(score(p['lookup'],n),n) for n in street_groups],reverse=True)
  if scores and scores[0][0]<.96:
   suffix=core(p['lookup']).split()[-1:]
   compatible=[n for n in street_groups if suffix and suffix[0] in core(n).split()]
   if len(compatible)==1:scores=[(1.,compatible[0])]
  if scores and scores[0][0]>=.96:
   ns=[n for v,n in scores if v>=.96];geom=unary_union([g for n in ns for g in street_groups[n]])
   r.update(geometry=mapping(geom),status='mapped_line',geo_source='OpenStreetMap: saved osm_context_streets; '+', '.join(ns),geo_method='named_street_segments_union',confidence='named_line_extent',geo_note='Геометрия названной улицы. Ответ не доказывает использование каждого её участка; линейные упоминания учитываются отдельно от точечных.')
  elif k in ('kaban','bulak','millennium','lenin_dam','kirov_dam','kremlin_bank','hakim_bank'):
   patterns={'kaban':r'нижний кабан|озеро кабан','bulak':r'^булак$','millennium':r'миллениум','lenin_dam':r'кремлевская дамба','kirov_dam':r'кировская дамба','kremlin_bank':r'^кремлевская набережная$','hakim_bank':r'набережная.*хакима'}
   segments=[];ids=[]
   for v in water:
    if not re.search(patterns[k],norm(v.get('tags',{}).get('name',''))):continue
    parts=[v] if v['type']=='way' else [m for m in v.get('members',[]) if m.get('type')=='way' and m.get('role')=='outer']
    for part in parts:
     pts=[(n['lon'],n['lat']) for n in part.get('geometry',[]) if n]
     if len(pts)>1:segments.append(transform(to_m,LineString(pts)));ids.append(v['type']+'/'+str(v['id']))
   if segments:r.update(geometry=mapping(unary_union(segments)),status='mapped_line',geo_source='https://www.openstreetmap.org/'+ids[0],geo_method='osm_named_geometry',confidence='named_line_extent',geo_note='Контур / линейная геометрия названного места из OSM; не фактическая траектория участника. '+', '.join(ids))
  if not r['geometry']:r['geo_note']='Линейное место не подменяется произвольной точкой; требуется уточнить участок или геометрию.'
  results.append(r);continue
 # Reuse exactly identified public tourist objects; otherwise review OSM named candidates.
 ref=None
 if k=='lebyazhye':
  v=next((v for v in water if v['type']=='way' and v['id']==699814741),None)
  if v:
   pts=[(n['lon'],n['lat']) for n in v['geometry'] if n];from shapely.geometry import Polygon
   pt=transform(to_m,Polygon(pts)).representative_point()
   r.update(geometry=mapping(pt),status='mapped_anchor',geo_source='https://www.openstreetmap.org/way/699814741',geo_method='named_lake_representative_anchor',confidence='named_object_anchor',geo_note='Опорная точка Большого Лебяжьего для названного озёрно-паркового комплекса. Не точное место прогулки; масштаб комплекса шире ячейки.')
   results.append(r);continue
 if k in overrides:
  ref=source_names.get(overrides[k])
 if ref is None:
  rr=sorted([(score(p['lookup'],name),name) for name in source_names],reverse=True)
  if rr and rr[0][0]>=.97:ref=source_names[rr[0][1]]
 if ref is not None:
  a=ref['attributes'];r.update(geometry=ref['geometry'],status='mapped_anchor',geo_source=a.get('source_urls') or a.get('coordinate_source') or 'Verified project '+ref['table'],geo_method='reuse_verified_same_public_object',confidence='named_object_anchor',geo_note='Опорная точка именованного объекта из проверенного туристского слоя. Для протяжённого объекта это не точное место пребывания человека.')
 else:
  cc=[]
  for v in osm:
   tags=v.get('tags',{});names=[tags.get(n,'') for n in ('name','name:ru','alt_name','official_name','short_name')];s=max(score(p['lookup'],n) for n in names)
   if s<.55:continue
   if tags.get('shop')=='mall':s+=.01
   if tags.get('amenity') in ('university','hospital') or tags.get('leisure') in ('park','garden','nature_reserve'):s+=.009
   if k.startswith('metro_') and tags.get('station')=='subway':s+=.02
   cc.append((s,v))
  cc.sort(key=lambda q:(-q[0],q[1]['type'],q[1]['id']))
  chosen=None
  if k in osm_overrides:
   chosen=next((v for v in osm if v['type']+'/'+str(v['id'])==osm_overrides[k]),None);assert chosen,(k,osm_overrides[k])
  for s,v in cc[:4]:
   tags=v.get('tags',{});candidates.append({'place_key':k,'requested':p['name'],'score':round(s,3),'osm':v['type']+'/'+str(v['id']),'name':tags.get('name'),'category':';'.join(n+'='+tags[n] for n in ('amenity','shop','leisure','tourism','railway','station') if n in tags),'address':' '.join(tags.get(n,'') for n in ('addr:street','addr:housenumber')),'center':v.get('center',{'lon':v.get('lon'),'lat':v.get('lat')})})
  if chosen:
   center=chosen.get('center',chosen);lon,lat=center.get('lon'),center.get('lat');assert lon and lat
   r.update(geometry=mapping(transform(to_m,Point(lon,lat))),status='mapped_anchor',geo_source='https://www.openstreetmap.org/'+osm_overrides[k],geo_method='reviewed_osm_named_public_object',confidence='named_object_anchor',geo_note='Опорная точка объекта OSM; выбор проверен по имени, типу и положению. Не координаты респондента.')
  else:r['geo_note']='Кандидаты OSM требуют выбора; координата до проверки не назначена.'
 results.append(r)
(W/'geocoded_places.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'geocoding_candidates.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding='utf-8')
print('Geocoding statuses',dict(collections.Counter(r['status'] for r in results)))
for c in candidates:
 if next(r for r in results if r['key']==c['place_key'])['status']!='mapped_anchor':print(c['place_key'],c['osm'],c['name'],c['category'],c['address'],c['center'])
