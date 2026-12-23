from pathlib import Path
import csv,json,sqlite3,shutil
from collections import defaultdict,Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
ROOT=Path(__file__).resolve().parents[1]/'outputs/Проверка_полноты_туристского_слоя_2026-12-07';ROOT.mkdir(exist_ok=True);(ROOT/'gis').mkdir(exist_ok=True);(ROOT/'code').mkdir(exist_ok=True)
SRC=Path('C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205')
FINAL=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07/gis/Kazan_Tourism_Final.gpkg'
def rows(name):
 with open(SRC/'tables'/name,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
places=rows('05_Показатели_мест.csv');pairs=rows('07_Пары_отзыв_место.csv');positions=rows('02_Позиции_программ.csv');hreviews=rows('09_Отзывы_по_ячейкам.csv');hprograms=rows('08_Программы_по_ячейкам.csv');unresolved=rows('03_Неразрешённые_позиции.csv')
review_ids=defaultdict(set);program_ids={'К':defaultdict(set),'О':defaultdict(set)}
for r in pairs:review_ids[r['place_id']].add(r['review_id'])
for r in positions:
 if int(r['counted']) and r['source'] in program_ids:program_ids[r['source']][r['place_id']].add(r['program_id'])
cell_reviews=defaultdict(set)
for r in hreviews:cell_reviews[r['hex_id']].add(r['review_id'])
cell_programs={'К':defaultdict(set),'О':defaultdict(set)}
for r in hprograms:cell_programs[r['source']][r['hex_id']].add(r['program_id'])
app=QgsApplication([],False);app.initQgis()
def load(file,key):
 l=QgsVectorLayer(str(file)+'|layername='+key,key,'ogr');assert l.isValid();return l
allhex=load(FINAL,'hex_percent_metrics');hexes={f['hex_id']:f for f in allhex.getFeatures()};idx=QgsSpatialIndex(allhex.getFeatures());fid_to_hex={f.id():f['hex_id'] for f in hexes.values()}
city=QgsGeometry.unaryUnion([f.geometry() for f in load(FINAL,'kazan_boundary').getFeatures()]);included={h for h,f in hexes.items() if f['included']};intensity={h for h,f in hexes.items() if f['tourism']}
geoms={};types={};geomfields={}
for key in ['places_points','places_lines','places_areas']:
 for f in load(SRC/'gis/tourism_updated.gpkg',key).getFeatures():geoms[f['place_id']]=f.geometry();types[f['place_id']]=key;geomfields[f['place_id']]={n:f[n] for n in f.fields().names()}
audit=[];errors=[];all_pair_place_ids=set(review_ids);registered={r['place_id'] for r in places};missing=sorted(all_pair_place_ids-registered)
for hid,f in hexes.items():
 for field,expected in [('K',len(cell_programs['К'][hid])),('O',len(cell_programs['О'][hid])),('U',len(cell_reviews[hid]))]:
  if int(f[field])!=expected:errors.append({'type':'hex_frequency_mismatch','hex_id':hid,'field':field,'map':int(f[field]),'registry':expected})
for r in places:
 pid=r['place_id'];g=geoms.get(pid);k,u,o=map(int,[r['K'],r['U'],r['O']]);hx=r['hex_id'];uhx=r['U_hex_id'];geometry_hits=[]
 if g and not g.isEmpty():
  for fid in idx.intersects(g.boundingBox()):
   hid=fid_to_hex[fid];hg=hexes[hid].geometry()
   if g.intersects(hg):
    part=g.intersection(hg);positive=(part.area()>.01 if g.type()==QgsWkbTypes.PolygonGeometry else part.length()>.01 if g.type()==QgsWkbTypes.LineGeometry else not part.isEmpty())
    if positive:geometry_hits.append(hid)
 # Assert recorded totals against unique IDs, never by summing cell frequencies.
 for field,expected in [('K',len(program_ids['К'][pid])),('O',len(program_ids['О'][pid])),('U',len(review_ids[pid]))]:
  if int(r[field])!=expected:errors.append({'type':'place_frequency_mismatch','place_id':pid,'field':field,'table':int(r[field]),'registry':expected})
 u_covered=len(review_ids[pid]&cell_reviews.get(uhx,set())) if uhx else 0
 k_covered=len(program_ids['К'][pid]&cell_programs['К'].get(hx,set())) if hx else 0
 o_covered=len(program_ids['О'][pid]&cell_programs['О'].get(hx,set())) if hx else 0
 has_inclusion_evidence=k>0 or u>0
 counted_complete=(not k or k_covered==k) and (not u or u_covered==u)
 if not has_inclusion_evidence:status='official_or_view_only'
 elif g is None or g.isEmpty():status='no_geometry'
 elif not g.intersects(city):status='outside_city_geometry'
 elif counted_complete:status='counted_in_hexes'
 elif (k and k_covered) or (u and u_covered):status='partially_counted_in_hexes'
 else:status='not_counted_in_hexes'
 audit.append(dict(place_id=pid,name=r['name'],K=k,U=u,O=o,K_view=int(r['K_view']),hex_id=hx,U_hex_id=uhx,geometry_type=types.get(pid,'missing'),precision=r['precision'],geometry_source=r['geometry_source'],status=status,review_pairs_counted=u_covered,commercial_programs_counted=k_covered,official_programs_counted=o_covered,review_pairs_unassigned=u-u_covered,commercial_programs_unassigned=k-k_covered,geometry_hexes=len(geometry_hits),geometry_hexes_in_current_boundary=sum(h in included for h in geometry_hits),geometry_hexes_outside_current_boundary=sum(h not in included for h in geometry_hits),geometry_hex_ids=geometry_hits))
catalogdb=sqlite3.connect('file:'+(SRC/'gis/mentions_m.gpkg').as_posix()+'?mode=ro',uri=True);catalogdb.row_factory=sqlite3.Row
catalog={r['object_id']:dict(r) for r in catalogdb.execute('select * from m_catalog')};catalogdb.close()
for pid in missing:
 cat=catalog.get(pid,{});u=len(review_ids[pid]);hx=cat.get('hex_id') or '';covered=len(review_ids[pid]&cell_reviews.get(hx,set())) if hx else 0
 audit.append(dict(place_id=pid,name=cat.get('object',pid),K=len(program_ids['К'].get(pid,set())),U=u,O=len(program_ids['О'].get(pid,set())),K_view=0,hex_id='',U_hex_id=hx,geometry_type='missing',precision=cat.get('precision',''),geometry_source=cat.get('geometry_source',''),status='catalog_without_geometry',review_pairs_counted=covered,commercial_programs_counted=0,official_programs_counted=0,review_pairs_unassigned=u-covered,commercial_programs_unassigned=0,geometry_hexes=0,geometry_hexes_in_current_boundary=0,geometry_hexes_outside_current_boundary=0,geometry_hex_ids=[]))
status=Counter(r['status'] for r in audit);u_status=Counter(r['status'] for r in audit if r['U']>0);k_status=Counter(r['status'] for r in audit if r['K']>0)
mentioned_unmapped=[r for r in audit if r['U']>0 and r['review_pairs_counted']<r['U']];candidate=[r for r in audit if (r['K']>0 or r['U']>0) and r['status'] in {'not_counted_in_hexes','partially_counted_in_hexes'}]
out=ROOT/'gis/Tourism_Completeness_Audit.gpkg'
fields=[(k,QVariant.Int if k in {'K','U','O','K_view','review_pairs_counted','commercial_programs_counted','official_programs_counted','review_pairs_unassigned','commercial_programs_unassigned','geometry_hexes','geometry_hexes_in_current_boundary','geometry_hexes_outside_current_boundary'} else QVariant.String) for k in audit[0] if k!='geometry_hex_ids']
for typ,wkb in [('places_points','MultiPoint'),('places_lines','MultiLineString'),('places_areas','MultiPolygon')]:
 mem=QgsVectorLayer(wkb+'?crs=EPSG:32639',typ,'memory');mem.dataProvider().addAttributes([QgsField(n,t) for n,t in fields]);mem.updateFields();fs=[]
 for r in audit:
  if types.get(r['place_id'])!=typ:continue
  f=QgsFeature(mem.fields());g=QgsGeometry(geoms[r['place_id']]);g.convertToMultiType();f.setGeometry(g);f.setAttributes([r.get(n) for n,t in fields]);fs.append(f)
 assert mem.dataProvider().addFeatures(fs)[0]
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=typ;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if out.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 result=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(out),QgsProject.instance().transformContext(),op);assert result[0]==QgsVectorFileWriter.NoError,result
report={'scope':'all extracted review-place pairs, all registered program positions, all place geometries and final-map cell frequencies; NOT a fresh manual extraction from 570 original review texts','registered_places_with_geometry':len(places),'all_places_in_audit':len(audit),'review_place_pairs':len(pairs),'unique_reviews_with_extracted_places':len({r['review_id'] for r in pairs}),'review_places':len(all_pair_place_ids),'places_missing_from_geometry_registry':missing,'frequency_discrepancies':errors,'all_places_status':dict(status),'review_places_status':dict(u_status),'commercial_places_status':dict(k_status),'unassigned_review_place_pairs':sum(r['review_pairs_unassigned'] for r in audit),'review_places_with_unassigned_pairs':len(mentioned_unmapped),'not_fully_counted_candidates':len(candidate),'unresolved_program_positions':len(unresolved),'top_omissions_by_reviews':sorted(candidate,key=lambda r:-r['U'])[:35],'examples':[r for r in audit if r['place_id'] in ['kaban','kaban_bank','millennium','park_millennium','kazanka','volga']],'counts_are_review_place_pairs_not_unique_visitors':True,'broad_geometry_not_equivalent_to_precise_visited_cells':True}
(ROOT/'Полная_проверка_мест.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'Итоги_проверки.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'Неразрешённые_позиции.json').write_text(json.dumps(unresolved,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
small={k:v for k,v in report.items() if k not in {'examples','top_omissions_by_reviews'}};small['top_omissions']=[{k:r[k] for k in ['place_id','name','K','U','O','status','review_pairs_counted','geometry_hexes','geometry_hexes_outside_current_boundary']} for r in report['top_omissions_by_reviews']];print(json.dumps(small,ensure_ascii=False),flush=True)
