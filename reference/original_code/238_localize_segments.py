# Executed in the rebuild namespace; source-based conservative localization.
from collections import defaultdict
inventory=json.loads((W/'geography_inventory.json').read_text(encoding='utf-8'))
street_ids={x['id'] for x in inventory if x['type']==1 and any(t in x['name'].lower() for t in ['улиц','проспект','шоссе','переулок'])}
water_ids={'kazanka','volga','kaban','sredniy_kaban','upper_kaban','lebyazhye','emerald_lake','deep_lake','blue_lakes','protok_lake','bulak'}
restricted=street_ids|water_ids|{'kaban_bank','kremlin_bank','chasha_shore'}
original_geoms={k:QgsGeometry(g) for k,g in geoms.items()}
by_witness=defaultdict(list)
for w in witnesses:by_witness[(w['object_id'],w['review_id'])].append(w)
review_witness=defaultdict(list)
for w in witnesses:review_witness[w['review_id']].append(w)
spatial_decisions=[];localized_geoms=defaultdict(list)
def norm(s):return re.sub(r'[^а-яa-z0-9/]+',' ',s.lower().replace('ё','е')).strip()
def union_valid(gs):
 gs=[g for g in gs if g and not g.isEmpty()]
 return QgsGeometry.unaryUnion(gs) if gs else None
# Actual named pedestrian sections, not every same-named road.
cores={}
for pid,name in [('baumana','улица Баумана'),('petersburg','Петербургская улица'),('street_nasyri','улица Каюма Насыри')]:
 ids=[i for i,x in enumerate(named) if x['tags'].get('name')==name and x['tags'].get('highway')=='pedestrian']
 gs=[]
 for i in ids:
  g,_=osmgeom(named,[i])
  if g.intersects(original_geoms[pid].buffer(20,4)):gs.append(g)
 cores[pid]=union_valid(gs)
# Retain only the connected historic central component for the short named Kremlin street.
cores['kreml_street']=original_geoms['kreml_street']
# Named waterfronts: mapped pedestrian lines only; no water boundary or river axis.
transport='C:/Users/Vlada/Desktop/вкр/Исходные данные/Транспортный слой/gis/Kazan_Transport.gpkg'
footlayer=load(transport,'walk_candidates');bands={
 'kaban_bank':original_geoms['kaban'].buffer(35,5).difference(original_geoms['kaban'].buffer(-1,4)),
 'kremlin_bank':original_geoms['kremlin_bank'].buffer(35,5),
 'bulak':original_geoms['bulak'].buffer(35,5),
}
waterfront_parts=defaultdict(list)
for f in footlayer.getFeatures():
 t=json.loads(f['tags_json'])
 if t.get('highway') not in {'footway','pedestrian','path','cycleway','steps'}:continue
 if t.get('foot') in {'no','private'} or t.get('access') in {'no','private'}:continue
 g=f.geometry()
 for pid,band in bands.items():
  if g.boundingBox().intersects(band.boundingBox()) and g.intersects(band):
   part=g.intersection(band)
   if part.length()>=5:waterfront_parts[pid].append(part)
for pid,gs in waterfront_parts.items():cores[pid]=union_valid(gs);assert cores[pid] and cores[pid].length()>100
# Chasha shore cannot be replaced by the marriage palace building. Locate the actual adjacent footpaths.
chasha=original_geoms['chasha'];shoreband=original_geoms['kazanka'].buffer(30,4).difference(original_geoms['kazanka'].buffer(-1,4));zone=chasha.buffer(200,8)
cores['chasha_shore']=union_valid([f.geometry().intersection(shoreband).intersection(zone) for f in footlayer.getFeatures(QgsFeatureRequest().setFilterRect(zone.boundingBox())) if json.loads(f['tags_json']).get('highway') in {'footway','pedestrian','path','cycleway'} and f.geometry().intersects(shoreband) and f.geometry().intersects(zone)])
small_lake,_=osmgeom(named,[22581]);small_band=small_lake.buffer(35,5).difference(small_lake.buffer(-1,4))
small_walk=union_valid([f.geometry().intersection(small_band) for f in footlayer.getFeatures(QgsFeatureRequest().setFilterRect(small_band.boundingBox())) if json.loads(f['tags_json']).get('highway') in {'footway','pedestrian','path','cycleway'} and f.geometry().intersects(small_band)])
rope_park,_=osmgeom(named,[31678])
manual_localizations={('lebyazhye','b61a576170cb30ca'):(small_walk,'Full review explicitly identifies Maloye Lebyazhye and waterfront wooden paths; only mapped paths by that lake'),('lebyazhye','5c1c2c8325dd40e2'):(rope_park,'Full review explicitly visits rope park PAUTINA; exact named OSM park, not the entire lake/forest')}
for pid,g in cores.items():
 if g:geoms[pid]=g;provenance[pid]='source-qualified named pedestrian/waterfront feature; OSM walk network snapshot 2026-11-03; original whole street/water geometry not used'
# Only explicit, local place cues qualify river/lake references. Views do not fill water.
water_cues={
 'kaban':[(r'театр.{0,18}камал|камал.{0,18}театр','kamal_old'),(r'набереж','kaban_bank')],
 'kazanka':[(r'кремл[её]вск.{0,25}набереж|набереж.{0,25}кремл','kremlin_bank'),(r'набереж.{0,30}центр.{0,15}семьи|набереж.{0,30}казан[»"]','chasha_shore')],
 'volga':[(r'речн.{0,12}порт|пошли в порт|у причала.{0,20}теплоход','riverport')],
 'bulak':[(r'прогул|пройти|гуля|вдоль','bulak')],
}
# Explicit landmark aliases are checked against the mentioned street geometry; no whole-review co-occurrence.
aliases={
 'chasha':r'центр.{0,12}семьи|дворец.{0,12}бракосочет|чаша|загс',
 'water_riviera':r'ривьер', 'baryonyx':r'baryonix|барионикс|барион', 'victorypark':r'парк.{0,10}побед',
 'allreligions':r'храм.{0,10}всех.{0,10}религ', 'blacklake':r'парк.{0,12}черн.{0,6}озер|арка.{0,12}влюбл',
 'kamal_old':r'театр.{0,18}камал', 'tatderevnya':r'туган.{0,8}ав[аы]л', 'tat_estate':r'татарск.{0,8}усадьб',
 'kulsharif':r'кул.{0,3}шариф', 'manufact':r'manufact|мануфакт', 'ptashka':r'ранн.{0,5}пташк',
 'hotel_art':r'отел.{0,6}[«"]?арт', 'new_kitchen':r'new kitchen', 'white_flowers':r'белые цвет',
}
# Address lookup in the preserved local OSM extract. Require exact street and house number.
address_index=defaultdict(list)
for i,x in enumerate(detail):
 t=x['tags'];st=norm(t.get('addr:street',''));number=norm(t.get('addr:housenumber',''))
 if st and number:address_index[(st,number)].append(i)
def address_geoms(pid,text):
 name=records[pid]['name'];g=original_geoms.get(pid)
 text=re.sub(r'(\d+)\s+([А-Яа-я])(?=[\s,.)]|$)',r'\1\2',text)
 if not g:return []
 stems=[norm(name)]
 # OSM normalized canonical name is checked via the original exact-name road tags.
 for x in named:
  n=x['tags'].get('name','')
  if norm(n)==norm(name):stems.append(norm(n))
 # Identify house tokens following a street mention; never use unrelated numbers from the review.
 house_numbers=[]
 for m in re.finditer(r'(?:улиц[а-я]*|ул\.|проспект[а-я]*|переул[а-я]*)?\s*([А-Яа-яЁё -]{3,45})[, ]+(?:д(?:ом)?\.?\s*)?(\d+[А-Яа-яA-Za-z]?(?:/\d+[А-Яа-яA-Za-z]?)?)',text):
  raw=norm(m.group(1));num=norm(m.group(2))
  words=[z for z in norm(name).split() if z not in {'улица','проспект','переулок','хусаина','фатыха','николая'}]
  if any(z[:max(4,len(z)-2)] in raw for z in words if len(z)>=4):house_numbers.append(num)
 out=[]
 for m in re.finditer(r'(55\.\d{4,})\s*[,; ]+\s*((?:48|49|50)\.\d{4,})',text):
  ag=QgsGeometry.fromPointXY(QgsPointXY(float(m.group(2)),float(m.group(1))));ag.transform(tr)
  if ag.distance(g)<=100:out.append((ag,'explicit coordinates in original quotation'))
 for (st,num),items in address_index.items():
  if num not in house_numbers:continue
  words=[z for z in norm(name).split() if z not in {'улица','проспект','переулок'}]
  if not any(z[:max(4,len(z)-2)] in st for z in words if len(z)>=4):continue
  for i in items:
   ag,_=osmgeom(detail,[i])
   if ag.distance(g)<=100:out.append((ag,'exact address '+detail[i]['tags'].get('addr:street','')+' '+detail[i]['tags'].get('addr:housenumber','')))
 return out
# Cache the per-place address table instead of scanning named OSM repeatedly.
def decision(pid,rid):
 rows=by_witness.get((pid,rid),[]);accepted=[];details=[]
 if (pid,rid)==('osm_07a4b5f0d1becf','306d5232ffd9b827'):
  reason='Bicycle itinerary names Vishnevskogo among several streets; exact entrance/exit and visited section cannot be established; no whole street or unrelated bridge endpoint assigned'
  spatial_decisions.extend([{'review_id':rid,'place_id':pid,'quote':w['quote'],'quote_start':w['quote_start'],'quote_end':w['quote_end'],'decision':'context_only','basis':reason} for w in rows])
  return None,reason,[w['quote'] for w in rows]

 for w in rows:
  q=w['quote'];low=q.lower().replace('ё','е');gs=[];reason='general mention: no unambiguous visited section'
  negative=bool(re.search(r'не (?:были|посетили|удалось|успели)|не хватило|могли бы|если бы|истори[яич]|в \d{3,4} году|впадает|карстов|соединен|состоит из|делится на|переименова|расположен[а-я]* на берегах|город.{0,35}на берег',low))
  scenic=bool(re.search(r'вид[а-я]*.{0,55}(?:на (?:рек|волг|казанк|озер)|с высот)|смотров|видна|видне|панорам',low))
  if pid in water_ids:
   if not negative and not scenic:
    for pattern,target in water_cues.get(pid,[]):
     if re.search(pattern,low) and target in geoms:
      # Only explicit embankment/shore activity qualifies an unspecified lake/river reference.
      gs.append(geoms[target]);reason='explicit local waterfront / landmark in source quotation: '+target
   if not gs:reason='water reference: view, geographical context, unlocated shore or unspecified water itinerary; no water cells assigned'
  elif pid in {'kaban_bank','kremlin_bank','chasha_shore'}:
   if not negative and not (scenic and not re.search(r'набереж|прогул|гуля|посет',low)):
    gs=[cores[pid]] if cores.get(pid) else [];reason='specific named waterfront, real mapped pedestrian paths; not the water outline'
  elif pid in street_ids:
   if not negative:
    if pid in cores and not re.search(r'вид с|видна|истори|адрес|отел|гостиниц|хостел|квартир',low):
     gs=[cores[pid]];reason='named bounded pedestrian/historic visitor street section'
    else:
     for ag,why in address_geoms(pid,q):gs.append(ag);reason=why
     # Same-sentence annotated places must actually lie along this street.
     for other in review_witness.get(rid,[]):
      target=other['object_id']
      if target in restricted or target in context_only or target not in geoms:continue
      if int(other['start'])<int(w['quote_end']) and int(other['end'])>int(w['quote_start']):
       ag=geoms[target]
       if ag.distance(original_geoms[pid])<=100 and ag.area()<150000:
        local=original_geoms[pid].intersection(ag.buffer(20,4))
        if local.length()>.1:gs.append(local)
        reason='explicit place in same quotation, along named street: '+target
     for target,pattern in aliases.items():
      if target in geoms and re.search(pattern,low) and geoms[target].distance(original_geoms[pid])<=100:
       local=original_geoms[pid].intersection(geoms[target].buffer(20,4))
       if local.length()>.1:gs.append(local)
       reason='explicit named landmark along street: '+target
     if pid=='prospect_street' and re.search(r'(?:станци|останов|метро).{0,20}проспект|проспект.{0,20}(?:станци|останов|метро)',low) and 'metro_prospect' in geoms:gs.append(geoms['metro_prospect']);reason='Prospekt Pobedy refers to the metro/transport stop, not the entire avenue'
  gs=[g for g in gs if g and not g.isEmpty()]
  for g in gs:accepted.append(g)
  details.append({'review_id':rid,'place_id':pid,'quote':q,'quote_start':w['quote_start'],'quote_end':w['quote_end'],'decision':'localized' if gs else 'context_only','basis':reason})
 spatial_decisions.extend(details)
 g=union_valid(accepted)
 if (pid,rid) in manual_localizations:
  g,basis=manual_localizations[(pid,rid)]
  spatial_decisions.append({'review_id':rid,'place_id':pid,'quote':' | '.join(w['quote'] for w in rows),'quote_start':'','quote_end':'','decision':'localized_full_review_context','basis':basis})
 if g:localized_geoms[pid].append(g)
 return g,(' | '.join(sorted({d['basis'] for d in details if d['decision']=='localized'})) if g else 'No precise section established from the preserved source quotation'),[d['quote'] for d in details]
