from pathlib import Path
import json,gzip,csv,re,sqlite3,shutil
from collections import defaultdict,Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
from shapely.geometry import shape
W=Path(__file__).parent;ROOT=W.parent/'outputs/Туристский_каркас_Казани_уточнённые_участки_2026-12-07';ROOT.mkdir(exist_ok=True);(ROOT/'gis').mkdir(exist_ok=True);(ROOT/'code').mkdir(exist_ok=True);(ROOT/'sources').mkdir(exist_ok=True)
SOURCE=Path('C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205');AUDIT=W.parent/'outputs/Проверка_полноты_туристского_слоя_2026-12-07'
BASE=ROOT/'gis/Kazan_Tourism_Boundary.gpkg'
if BASE.exists():
 assert not (ROOT/'gis/Kazan_Real_Path_Scenarios.gpkg').exists(),'Do not overwrite downstream results'
 BASE.unlink()
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'));tr=QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),p.crs(),p)
def load(file,name):
 l=QgsVectorLayer(str(file)+'|layername='+name,name,'ogr');assert l.isValid();return l
def csvrows(name):
 with open(SOURCE/'tables'/name,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
audit=json.loads((AUDIT/'Полная_проверка_мест.json').read_text(encoding='utf-8'));records={r['place_id']:r for r in audit};pairs=csvrows('07_Пары_отзыв_место.csv');positions=csvrows('02_Позиции_программ.csv');unresolved=json.loads((AUDIT/'Неразрешённые_позиции.json').read_text(encoding='utf-8'))
texts=Path('C:/Users/Vlada/Desktop/вкр/Актуальные материалы ВКР — 02.12.2026/02_Туристские_данные_Т1–Т4/source_M/Таблицы')
with open(texts/'Все_свидетельства_M.csv',encoding='utf-8-sig',newline='') as f:witnesses=list(csv.DictReader(f))
with open(texts/'Реестр_570.csv',encoding='utf-8-sig',newline='') as f:reviews=list(csv.DictReader(f))
assert len(reviews)==570
with gzip.open(W/'named_osm.json.gz','rt',encoding='utf-8') as f:named=json.load(f)
with gzip.open(W/'detail_osm.json.gz','rt',encoding='utf-8') as f:detail=json.load(f)
citylayer=load(SOURCE/'gis/tourism_series.gpkg','kazan_boundary');city=QgsGeometry.unaryUnion([f.geometry() for f in citylayer.getFeatures()]);grid=load(SOURCE/'gis/tourism_updated.gpkg','hex_indicators');hexes={f['hex_id']:f for f in grid.getFeatures()};idx=QgsSpatialIndex(grid.getFeatures());fid_to_hex={f.id():h for h,f in hexes.items()}
geoms={};provenance={};resolution=[]
for key in ['places_points','places_lines','places_areas']:
 for f in load(SOURCE/'gis/tourism_updated.gpkg',key).getFeatures():geoms[f['place_id']]=f.geometry();provenance[f['place_id']]=str(f['geometry_source'])
def osmgeom(items,ids):
 gs=[];urls=[]
 for i in ids:
  x=items[i];g=QgsGeometry();g.fromWkb(shape(x['geometry']).wkb);g.transform(tr)
  if not g.isGeosValid():g=g.makeValid()
  if not g.isEmpty():gs.append(g);urls.append('https://www.openstreetmap.org/'+x['osm_type']+'/'+str(x['osm_id']))
 return QgsGeometry.unaryUnion(gs),urls
def resolve(pid,items,ids,basis):
 g,urls=osmgeom(items,ids);assert not g.isEmpty();geoms[pid]=g;provenance[pid]='; '.join(urls)+'; '+basis;resolution.append({'place_id':pid,'name':records[pid]['name'],'sources':urls,'basis':basis})
named_picks={'amati':[19082],'baryonyx':[3672],'bazaar':[11438],'bereg':[26664],'blue_lakes':[23593,23656],'echpochmak_monument':[11285],'emerald_lake':[22583],'frog_fountain':[2058],'hostel_stereo':[3233],'hotel_art':[25857],'hotel_park_inn':[25520],'ioann':[35567],'lozhkin':[9236],'may_square':[35809],'museum_statehood':[18602],'new_kitchen':[7870],'osm_aa22cf35a61b25':[25190],'osm_b369585fea08af':[8025],'salt':[3981],'shamov':[25556],'tat_estate':[27016],'theatre_mon':[6409],'transfiguration_tower':[34867],'vsetsaritsa':[32178],'white_flowers':[30220],'volna':[10811],'medina':[4183],'ptashka':[5450],'lebyazhye':[22581,31592]}
for pid,ids in named_picks.items():resolve(pid,named,ids,'named OSM object; name/type checked; context/address checked where specified; snapshot 2026-11-03')
for pid,ids in {'mega':[22803],'mon_gumilev':[1412],'galimzyan':[1680],'transfiguration_monastery':[34752],'nogai_rest':[3606]}.items():resolve(pid,named,ids,'named object / stated hosting complex; monument subject verified in OSM tags; historical monastery ruin verified against official heritage record')
detail_picks={'fountain_clock':[898],'hotel_imereti':[16685],'ibis':[10078],'hotel_kolvi':[10439],'manufact':[8503],'omnomnom':[8478],'olymp_market':[10982],'millennium_museum':[7004],'natculture':[7004]}
for pid,ids in detail_picks.items():resolve(pid,detail,ids,'address or artwork attributes verified against source text / cited source; building footprint, not invented coordinates')
resolve('chak_food',detail,[6981],'historic cafe address Baumana 7/10 verified against venue listings and the preserved review context; address building footprint')
resolve('kamal_fountain',detail,list(range(51,59)),'mapped fountain group on the square by the historical Kamal theatre; municipal fountain register https://data.kzn.ru/dataset/185')
records['olymp_market']['name']='Отель «Олимп» (исправлено по исходным цитатам)'
# Objects known only as a site/complex are assigned to the stated parent, retaining the uncertainty.
for pid,parent in [('kamyr','tatderevnya'),('kyr_wheel','krylay'),('tatar_life','tat_estate'),('fire_station','kulsharif'),('das_kolbas','koltso'),('ikea','mega'),('chasha_shore','chasha')]:
 if parent in geoms:
  geoms[pid]=QgsGeometry(geoms[parent]);provenance[pid]=provenance[parent]+'; parent-site geometry from explicit source context; exact sub-object position unknown';resolution.append({'place_id':pid,'name':records[pid]['name'],'sources':[provenance[parent]],'basis':'parent-site reference from source context, not an exact sub-object coordinate'})
for pid,name in [('arakcha_street','Старо-Аракчинская улица'),('street_chetaev','улица Четаева'),('street_musin','улица Мусина'),('yamashev','проспект Ямашева')]:
 ids=[i for i,x in enumerate(named) if x['tags'].get('name')==name and x['tags'].get('highway')]
 if ids:resolve(pid,named,ids,'all OSM way segments bearing the exact street name; not an inferred visiting trace')
# Administrative names are preserved as broad contextual geographies, not promoted to exact cell evidence.
context_only={'arakchino','gorki_area','novosav','vakhitovsky'}
for pid,ids in [('arakchino',[31425,31426]),('gorki_area',[36689]),('novosav',[37597]),('vakhitovsky',[37603])]:resolve(pid,named,ids,'broad administrative/settlement context; no exact visited location; excluded from precise hex frequencies')
# Correct the clearly misidentified Volga geometry using named river axes in the local OSM snapshot.
resolve('volga',named,[30028,34090],'named OSM river axis clipped to the city; general river mention, not an observed boat/walking route')
# Per-review branch assignment: do not attach unspecified chain reviews to an arbitrary branch.
branch_geoms={};branch_basis={}
for pid in ['alan_ash','guse']:
 for r in pairs:
  if r['place_id']!=pid:continue
  quotes=' '.join(w['quote'] for w in witnesses if w['object_id']==pid and w['review_id']==r['review_id']).lower()
  ids=[]
  if pid=='alan_ash' and 'кремл' in quotes:ids=[9772]
  if pid=='guse':
   if 'кабан' in quotes:ids.append(10449)
   if 'мега' in quotes:ids.append(12512)
  if ids:branch_geoms[(pid,r['review_id'])],urls=osmgeom(named,ids);branch_basis[(pid,r['review_id'])]='; '.join(urls)+'; branch specified in the source quotation'
# Fix demonstrable false positives, retaining every original pair and its exclusion reason in the ledger.
false_pairs={};rawpairset={(r['place_id'],r['review_id']) for r in pairs}
for pid,rid in rawpairset:
 if pid in {'azino','soloma'}:false_pairs[(pid,rid)]='false lexical match: V. M. Azin / straw mats, not the named place'
 if pid=='deep_lake':
  quotes=' '.join(w['quote'] for w in witnesses if w['object_id']==pid and w['review_id']==rid).lower().replace('ё','е')
  if not re.search(r'глубок\w*\s+озер\w*|озер\w*\s+[«"]?глубок\w*',quotes):false_pairs[(pid,rid)]='generic adjective shallow/deep (including metro), not Lake Glubokoye'
if any(pid=='deep_lake' and (pid,rid) not in false_pairs for pid,rid in rawpairset):resolve('deep_lake',named,[27306],'named lake geometry; only quotations explicitly naming the lake are retained')
exec((W/'localize_segments.py').read_text(encoding='utf-8'),globals())

def hit_cells(g):
 if not g or g.isEmpty():return []
 if not g.isGeosValid():g=g.makeValid()
 if not g.intersects(city):return []
 out=[]
 for fid in idx.intersects(g.boundingBox()):
  h=fid_to_hex[fid];hg=hexes[h].geometry()
  if not g.intersects(hg):continue
  part=g.intersection(hg)
  if (g.type()==QgsWkbTypes.PointGeometry and not part.isEmpty()) or (g.type()==QgsWkbTypes.LineGeometry and part.length()>.01) or (g.type()==QgsWkbTypes.PolygonGeometry and part.area()>.01):out.append(h)
 if g.type()==QgsWkbTypes.PointGeometry and not g.isMultipart() and len(out)>1:out=[min(out,key=lambda h:g.distance(hexes[h].geometry().centroid()))]
 return sorted(out)
place_hex={pid:hit_cells(g) for pid,g in geoms.items() if pid not in context_only};reviews_byhex=defaultdict(set);commercial_byhex=defaultdict(set);official_byhex=defaultdict(set);ledger=[];hex_links=[];review_by_place=defaultdict(set)
for r in pairs:
 pid,rid=r['place_id'],r['review_id'];key=(pid,rid);g=branch_geoms.get(key,geoms.get(pid));hits=hit_cells(g) if key in branch_geoms else place_hex.get(pid,[])
 reason_local='';source_quotes=[]
 if pid in restricted:
  g,reason_local,source_quotes=decision(pid,rid);hits=hit_cells(g)
 if key in false_pairs:state='excluded_false_match';reason=false_pairs[key];hits=[]
 elif pid in context_only:state='broad_context';reason='named settlement/district, no precise site; retained in context layer';hits=[]
 elif pid in restricted and pid in original_geoms and not original_geoms[pid].intersects(city):state='outside_city';reason='Known named feature lies outside the Kazan city boundary';hits=[]
 elif pid in restricted and not hits:state='unresolved_section';reason=reason_local;hits=[]
 elif pid not in geoms and key not in branch_geoms:state='unresolved_location';reason='no reliable object/branch/address geometry';hits=[]
 elif not hits:state='outside_city';reason='geometry has no positive intersection with city hexes'
 else:state='mapped';reason=reason_local or 'bounded site / exact object geometry'
 if state!='excluded_false_match':review_by_place[pid].add(rid)
 for h in hits:reviews_byhex[h].add(rid)
 ledger.append({'source':'U','source_id':rid,'place_id':pid,'name':records[pid]['name'],'state':state,'reason':reason,'hex_ids':hits,'geometry_source':branch_basis.get(key,provenance.get(pid,'')),'source_quotes':source_quotes})
programledger=[];program_by_place={'К':defaultdict(set),'О':defaultdict(set)}
for i,r in enumerate(positions):
 pid=r['place_id'];hits=place_hex.get(pid,[]);counted=int(r['counted'])==1
 # Program positions for unqualified water surfaces have no exact stop/itinerary.

 if pid in water_ids: hits=[]
 if pid in street_ids and pid not in cores: hits=[]
 state='mapped' if counted and hits else 'view_or_transit_only' if not counted else 'broad_context' if pid in context_only else 'unresolved_location' if pid not in geoms else 'unresolved_section' if pid in restricted else 'outside_city'
 if counted:
  program_by_place[r['source']][pid].add(r['program_id'])
  for h in hits:(commercial_byhex if r['source']=='К' else official_byhex)[h].add(r['program_id'])
 programmed={'source':r['source'],'source_id':r['program_id'],'place_id':pid,'name':r['place'],'state':state,'reason':r['role'],'hex_ids':hits if counted else [],'geometry_source':provenance.get(pid,'')};programledger.append(programmed)
# Resolve explicitly identified formerly unlocalized commercial positions; generic unnamed positions remain in the ledger.
resolved_unresolved=[]
for r in unresolved:
 pid=r['place'];hits=place_hex.get(pid,[])
 if pid in {'transfiguration_tower','may_square','fountain_clock'} and hits:
  program_by_place['К'][pid].add(r['program_id'])
  for h in hits:commercial_byhex[h].add(r['program_id'])
  state='mapped_after_geometry_recovery';resolved_unresolved.append(r)
 else:state='unresolved_position'
 programledger.append({'source':'К','source_id':r['program_id'],'place_id':pid,'name':r['place'],'state':state,'reason':r['reason'],'hex_ids':hits if state.startswith('mapped') else [],'geometry_source':provenance.get(pid,'')})
(ROOT/'Решения_по_исходным_цитатам.json').write_text(json.dumps(spatial_decisions,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(W/'localize_segments.py',ROOT/'code/localize_segments.py')
assert len(ledger)==5169
rows=[];selected=[];onlyO=[]
for h,f in hexes.items():
 k,u,o=len(commercial_byhex[h]),len(reviews_byhex[h]),len(official_byhex[h]);assert k<=26 and u<=570 and o<=33,(h,k,u,o)
 a={'hex_id':h,'K':k,'U':u,'O':o,'selected':int(k>0 or u>0),'status':'tourism' if k or u else 'official_only' if o else 'no_evidence'};rows.append((f.geometry(),a))
 if a['selected']:selected.append((f.geometry(),a))
 elif o:onlyO.append((f.geometry(),a))
fields=[('hex_id',QVariant.String),('K',QVariant.Int),('U',QVariant.Int),('O',QVariant.Int),('selected',QVariant.Int),('status',QVariant.String)]
def save(key,typ,features,fields):
 mem=QgsVectorLayer(typ+'?crs=EPSG:32639',key,'memory');mem.dataProvider().addAttributes([QgsField(n,t) for n,t in fields]);mem.updateFields();fs=[]
 for geom,a in features:
  f=QgsFeature(mem.fields());g=QgsGeometry(geom);g.convertToMultiType();f.setGeometry(g);f.setAttributes([a.get(n) for n,t in fields]);fs.append(f)
 assert mem.dataProvider().addFeatures(fs)[0]
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=key;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if BASE.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 result=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(BASE),p.transformContext(),op);assert result[0]==QgsVectorFileWriter.NoError,result
save('hex_all','MultiPolygon',rows,fields);save('tourism_hex','MultiPolygon',selected,fields);save('official_only_hex','MultiPolygon',onlyO,fields);save('kazan_boundary','MultiPolygon',[(city,{'name':'Казань'})],[('name',QVariant.String)])
sourcefeatures=defaultdict(list)
for pid,g in geoms.items():
 sourcefeatures[g.type()].append((g,{'place_id':pid,'name':records[pid]['name'],'U':len(review_by_place[pid]),'K':len(program_by_place['К'][pid]),'O':len(program_by_place['О'][pid]),'geometry_source':provenance.get(pid,''),'precision':'broad_admin_context' if pid in context_only else records[pid].get('precision',''),'hex_count':len(place_hex.get(pid,[]))}))
f=[('place_id',QVariant.String),('name',QVariant.String),('U',QVariant.Int),('K',QVariant.Int),('O',QVariant.Int),('geometry_source',QVariant.String),('precision',QVariant.String),('hex_count',QVariant.Int)]
for typ,name,wkb in [(QgsWkbTypes.PointGeometry,'all_places_points','MultiPoint'),(QgsWkbTypes.LineGeometry,'all_places_lines','MultiLineString'),(QgsWkbTypes.PolygonGeometry,'all_places_areas','MultiPolygon')]:save(name,wkb,sourcefeatures[typ],f)
db=sqlite3.connect(BASE)
def table(name,records):
 keys=list(records[0]);db.execute('CREATE TABLE '+name+' ('+','.join('"'+k+'" TEXT' for k in keys)+')');db.executemany('INSERT INTO '+name+' VALUES ('+','.join('?' for k in keys)+')',[[json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],(dict,list)) else str(r[k]) for k in keys] for r in records]);db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description,srs_id) VALUES (?,'attributes',?,?,NULL)",(name,name,'Complete source-to-map ledger'))
table('review_source_ledger',ledger);table('program_source_ledger',programledger);table('geometry_recovery',resolution)
db.commit();assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close()
(ROOT/'Все_упоминания_и_привязки.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'Все_позиции_программ.json').write_text(json.dumps(programledger,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'Восстановленные_геометрии.json').write_text(json.dumps(resolution,ensure_ascii=False,indent=2),encoding='utf-8')
report={'source_review_place_pairs':len(pairs),'source_reviews':len(reviews),'source_review_places':len({r['place_id'] for r in pairs}),'review_pair_status':dict(Counter(r['state'] for r in ledger)),'program_position_status':dict(Counter(r['state'] for r in programledger)),'recovered_place_geometries':len(resolution),'source_objects_with_geometry':len(geoms),'tourism_hexes':len(selected),'official_only_hexes':len(onlyO),'false_matches_removed':[{'place_id':pid,'review_id':rid,'reason':reason} for (pid,rid),reason in false_pairs.items()],'geometry_model':'source-qualified sections; no whole-river/lake geometry; streets restricted to exact addresses, explicit local landmarks or named bounded pedestrian sections; unresolved sections retained without cell attribution','broad_administrative_context_not_spread_over_all_district_cells':sorted(context_only),'branches_unlocalized_are_not_invented':True,'unresolved_pairs':[r for r in ledger if r['state']=='unresolved_location']}
(ROOT/'Итоги_полного_учёта.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for n in ['07_Пары_отзыв_место.csv','02_Позиции_программ.csv','03_Неразрешённые_позиции.csv']:shutil.copy2(SOURCE/'tables'/n,ROOT/'sources'/n)
for n in ['Реестр_570.csv','Все_свидетельства_M.csv']:shutil.copy2(texts/n,ROOT/'sources'/n)
shutil.copy2(W/'named_osm.json.gz',ROOT/'sources/named_osm.json.gz');shutil.copy2(W/'detail_osm.json.gz',ROOT/'sources/detail_osm.json.gz');shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
print(json.dumps({k:v for k,v in report.items() if k not in {'unresolved_pairs','false_matches_removed'}},ensure_ascii=False),flush=True)
