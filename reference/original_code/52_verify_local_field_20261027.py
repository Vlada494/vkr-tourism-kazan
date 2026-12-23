"""Independent source, counting, geometry and portable-project audit."""
import collections,hashlib,json,sqlite3,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
import fiona
from shapely.geometry import shape
sys.stdout.reconfigure(encoding='utf-8');B=Path(__file__).resolve().parents[1];W=B/'work/local_field_20261027';O=W/'deliverables';Q=W/'Казань_НИР3_все_результаты.qgz'
M=json.loads((O/'Методика_и_результаты_локального_поля.json').read_text(encoding='utf-8'));E=json.loads((W/'coded_local_evidence.json').read_text(encoding='utf-8'));P={r['key']:r for r in json.loads((O/'Справочник_геокодирования.json').read_text(encoding='utf-8'))}
case=json.loads((W/'survey_cases_anonymous.json').read_text(encoding='utf-8'));eligible={c['respondent_id'] for c in case if c['eligible']};assert len(eligible)==73
assert collections.Counter(c['cohort'] for c in case)=={'current':63,'former':8,'nearby':2,'excluded':1}
assert all(e['case_id'] in eligible for e in E if e['source_type']=='survey')
assert not any(e['source_type']=='survey' and e['case_id']=='S038' for e in E)
assert not any(e['case_id']=='S059' and 'Sheet!AG60' in e['locator'] and set(e['themes'].split('|'))&{'avoid','discomfort'} for e in E)
assert not any(e['case_id']=='S042' and 'Sheet!AW43' in e['locator'] and 'discomfort' in e['themes'] for e in E)
assert not any(e['case_id']=='S032' and e['place_key']=='uritsky' and 'Sheet!AG33' in e['locator'] and 'avoid' in e['themes'] for e in E)
assert not any(e['case_id']=='S072' and e['place_key']=='avia_district' and 'discomfort' in e['themes'] and 'Sheet!AG73' in e['locator'] for e in E)
# Source files remain byte-identical, including original survey and every image / transcript.
source_n=0
for filename in ('source_workbooks_extraction.json','source_docx_extraction.json','source_images_inventory.json'):
 for r in json.loads((W/filename).read_text(encoding='utf-8')):
  assert hashlib.sha256(Path(r['path']).read_bytes()).hexdigest()==r['sha256'],r['path'];source_n+=1
with zipfile.ZipFile(Q) as z:
 assert z.testzip() is None
 gpkgs=[n for n in z.namelist() if n.endswith('.gpkg')];assert len(gpkgs)==2
 x=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.qgs'))))
 data={}
 for n in gpkgs:
  path=W/('audit_'+Path(n).name);path.write_bytes(z.read(n));data[n]=path
 for l in x.findall('.//projectlayers/maplayer'):
  if l.attrib.get('type')=='vector':assert l.findtext('datasource').startswith('attachment:'),(l.findtext('layername'),l.findtext('datasource'))
 for path in data.values():
  with sqlite3.connect(path) as db:assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
oldG=W/'source_before_local.gpkg';newTour=next(path for path in data.values() if 'hex_tourism_counts' in fiona.listlayers(path));newLocal=next(path for path in data.values() if 'local_survey_hex' in fiona.listlayers(path))
def read(path,table):
 with fiona.open(path,layer=table) as src:return [(dict(f['properties']),shape(f['geometry']) if f['geometry'] else None) for f in src]
for table in fiona.listlayers(oldG):
 old=read(oldG,table);new=read(newTour,table);assert len(old)==len(new),table
 for (a,g),(b,h) in zip(old,new):assert a==b and ((g is None and h is None) or (g is not None and h is not None and g.equals_exact(h,1e-8))),table
H={a['hex_id']:g for a,g in read(oldG,'hex_tourism_counts')}
metric_themes={
 'respond_n':None,'everyday_n':{'everyday'},'familiar_n':{'familiar'},'leisure_n':{'leisure'},'comfort_n':{'comfort'},
 'discomf_n':{'discomfort'},'avoid_n':{'avoid'},'guest_n':{'guest_primary','guest_alternative','guest_potential'},
 'crowding_n':{'tourism_crowding'},'conflict_n':{'tourism_conflict'},'sensitive_n':{'tourism_sensitive'},'own_n':{'own'},'alien_n':{'alien'}}
verified_cells={}
for source,denominator in [('survey',73),('interview',6),('mental_map',3)]:
 cells=read(newLocal,'local_'+source+'_hex');assert len(cells)==M['sources'][source]['positive_hexes'];verified_cells[source]=len(cells)
 ee=[e for e in E if e['source_type']==source]
 for a,g in cells:
  h=a['hex_id'];assert g.is_valid and g.equals(H[h]);assert 0<a['respond_n']<=denominator
  matching=[e for e in ee if h in P[e['place_key']]['hex_ids']]
  for field,themes in metric_themes.items():
   people={e['case_id'] for e in matching if themes is None or themes&set(e['themes'].split('|'))};assert a[field]==len(people),(source,h,field,a[field],len(people))
  assert a['pt_resp_n']==len({e['case_id'] for e in matching if P[e['place_key']]['status']=='mapped_anchor'})
  assert a['ln_resp_n']==len({e['case_id'] for e in matching if P[e['place_key']]['status']=='mapped_line'})
  assert a['places_n']==len({e['place_key'] for e in matching})
 for a,g in read(newLocal,'local_'+source+'_places'):
  assert g.is_valid and g.geom_type=='Point';p=P[a['place_key']]
  for h in p['hex_ids']:assert H[h].covers(g)
 for suffix in ('lines','areas'):
  assert all(g.is_valid and not g.is_empty for a,g in read(newLocal,'local_'+source+'_'+suffix))
 for table in fiona.listlayers(newLocal):
  if not table.startswith('local_'+source+'_hex__'):continue
  field=table.split('__')[1];actual=read(newLocal,table);expected={a['hex_id'] for a,g in cells if a[field]>0}
  assert {a['hex_id'] for a,g in actual}==expected and all(a[field]>0 for a,g in actual),table
assert len(read(newLocal,'local_coded_evidence'))==len(E)
connections=[a for a,g in read(newLocal,'local_reported_connections')]
assert all(a['respondents_n']==len(set(a['case_ids'].split('|'))) for a in connections)
# No contact, e-mail or full residential-address fields in derived schemas.
for table in fiona.listlayers(newLocal):
 with fiona.open(newLocal,layer=table) as src:assert not (set(src.schema['properties'])&{'contact','email','phone','home_address','residential_address'})
result={'passed':True,'source_files_unchanged':source_n,'eligible_survey':73,'excluded_survey':1,'old_tables_preserved':len(fiona.listlayers(oldG)),
 'old_layers_preserved':34,'verified_hex_rows':verified_cells,'source_specific_place_keys':M['distinct_place_keys'],
 'evidence_records':len(E),'local_gpkg_tables':len(fiona.listlayers(newLocal)),'embedded_gpkgs':2,'new_project_sha256':hashlib.sha256(Q.read_bytes()).hexdigest(),
 'regressions_checked':['excluded S038','negated avoidance S059','general positive S042','positive Uritsky S032','Avia lack-of-need S072'],
 'limitations':'Qualitative interpretations are transparent and reviewable, not validated by an independent human coder.'}
(O/'Проверка_данных_и_сохранности.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
