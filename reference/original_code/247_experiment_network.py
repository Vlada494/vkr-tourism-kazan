from pathlib import Path
import json,sqlite3,sys,math
from collections import defaultdict,Counter
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra,minimum_spanning_tree
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
CFG=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"));R=Path(CFG["root"]);Q=Path(CFG["qualified"])
variant=sys.argv[2];out=R/'Проверка/Эксперименты'
(out/(variant+'_ожидание.txt')).write_text({'baseline':'Ожидание: 289 исходных, 63 связующих, 352 всего.','no_O':'Ожидание: исходный отбор не меняется, потому что O не входит в K OR U.','no_K':'Ожидание: исходные ячейки только по U. Связи пересчитываются, их сохранение заранее неизвестно.','no_U':'Ожидание: исходные ячейки только по K. Связи пересчитываются, их сохранение заранее неизвестно.'}[variant],encoding='utf-8')
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
BASE=Q/'gis/Kazan_Tourism_Boundary.gpkg';SOURCE='C:/Users/Vlada/Desktop/вкр/Исходные данные/Транспортный слой/gis/Kazan_Transport.gpkg'
hexes=QgsVectorLayer(str(BASE)+'|layername=hex_all','all','ogr');assert hexes.isValid()
# Reconstruct counts from source ledgers, dropping the excluded group before aggregation.
c=sqlite3.connect('file:'+str(BASE)+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
counts={k:defaultdict(set) for k in ['K','U','O']}
for table in ['review_source_ledger','program_source_ledger']:
 for row in c.execute('select * from '+table):
  row=dict(row);k={'К':'K','О':'O'}.get(row['source'],row['source'])
  if variant=='no_'+k:continue
  for h in json.loads(row['hex_ids']):counts[k][h].add(row['source_id'])
c.close()
allfeatures=list(hexes.getFeatures());selected_ids={f['hex_id'] for f in allfeatures if counts['K'][f['hex_id']] or counts['U'][f['hex_id']]}
if variant=='baseline':
 for f in allfeatures:
  for k in counts:assert len(counts[k][f['hex_id']])==int(f[k]),(f['hex_id'],k)
tf=sorted([f for f in allfeatures if f['hex_id'] in selected_ids],key=lambda f:f['hex_id']);grid={f.id():f for f in allfeatures};gridindex=QgsSpatialIndex();gridindex.addFeatures(list(grid.values()))
created={};summary={};all_metrics={f['hex_id']:{'hex_id':f['hex_id'],'K':len(counts['K'][f['hex_id']]),'U':len(counts['U'][f['hex_id']]),'O':len(counts['O'][f['hex_id']]),'tourism':int(f['hex_id'] in selected_ids)} for f in grid.values()}
def save(*a,**kw):pass
pathfields=[]
anchors=[];network_reports=[];barrier_nodes=set()
barriers=QgsVectorLayer(SOURCE+'|layername=barriers','barriers','ogr')
for f in barriers.getFeatures():
 t=json.loads(f['tags_json']);foot=t.get('foot');access=t.get('access')
 if f['osm_type']=='node' and (foot in {'no','private','permit'} or (access in {'no','private','permit'} and foot not in {'yes','designated','permissive'}) or (t.get('barrier') in {'wall','fence','hedge','retaining_wall'} and foot not in {'yes','designated','permissive'})):barrier_nodes.add(int(f['osm_id']))
for mode,layername in [('walk','walk_candidates')]:
 print('NETWORK',mode,flush=True);roads=QgsVectorLayer(SOURCE+'|layername='+layername,layername,'ogr')
 segments=[];idx=QgsSpatialIndex();xy={};skipped=0
 for f in roads.getFeatures():
  ids=json.loads(f['node_ids']);pts=f.geometry().asPolyline();t=json.loads(f['tags_json'])
  if len(ids)!=len(pts):skipped+=1;continue
  oneway=t.get('oneway:foot','no') if mode=='walk' else t.get('oneway','yes' if t.get('junction')=='roundabout' or t.get('highway')=='motorway' else 'no')
  direction=-1 if oneway in {'-1','reverse'} else 1 if oneway in {'yes','1','true'} else 0
  if mode=='walk' and t.get('conveying') in {'forward','backward'}:direction=1 if t['conveying']=='forward' else -1
  for u,v,a,b in zip(ids,ids[1:],pts,pts[1:]):
   if u==v or (mode=='walk' and (u in barrier_nodes or v in barrier_nodes)):continue
   g=QgsGeometry.fromPolylineXY([a,b]);length=g.length()
   if length<=0.001:continue
   xy[u]=a;xy[v]=b;sid=len(segments);segments.append((u,v,g,direction,length,int(f['osm_id'])));sf=QgsFeature();sf.setId(sid);sf.setGeometry(g);idx.addFeature(sf)
 splits=defaultdict(list);anchor_nodes={};failed=[]
 for i,f in enumerate(tf):
  center=f.geometry().centroid();best=None
  for sid in idx.intersects(f.geometry().boundingBox()):
   g=segments[sid][2];part=g.intersection(f.geometry())
   if part.isEmpty() or part.length()<=.01:continue
   point=part.nearestPoint(center);gap=point.distance(center)
   if best is None or (gap,sid)<(best[0],best[1]):best=(gap,sid,point)
  if best is None:failed.append(f['hex_id']);continue
  gap,sid,point=best;u,v,g,direction,length,way=segments[sid];pos=g.lineLocatePoint(point)
  if pos<.001:nid=u
  elif length-pos<.001:nid=v
  else:nid=-(i+1);xy[nid]=point.asPoint();splits[sid].append((pos,nid))
  anchor_nodes[i]=nid;anchors.append((point,{'hex_id':f['hex_id'],'mode':mode,'center_offset_m':gap,'way_id':str(way),'rule':'nearest network position INSIDE hex; representative, not actual tourist location'}))
 node_ids=list(xy);ni={n:i for i,n in enumerate(node_ids)};arcs={}
 for sid,(u,v,g,direction,length,way) in enumerate(segments):
  parts=[(0,u),*sorted(splits[sid]),(length,v)]
  for (d1,a),(d2,b) in zip(parts,parts[1:]):
   if a==b:continue
   cost=max(d2-d1,.0001)
   for aa,bb in ([(a,b),(b,a)] if direction==0 else [(a,b)] if direction==1 else [(b,a)]):
    key=(ni[aa],ni[bb]);arcs[key]=min(cost,arcs.get(key,float('inf')))
 uv=np.array(list(arcs),dtype=np.int32);graph=csr_matrix((np.array(list(arcs.values())),(uv[:,0],uv[:,1])),shape=(len(ni),len(ni)))
 anchor_keys=sorted(anchor_nodes);vertices=[ni[anchor_nodes[i]] for i in anchor_keys]
 print('DIJKSTRA',mode,len(ni),len(arcs),len(vertices),flush=True)
 terminal=np.full((len(vertices),len(vertices)),np.inf)
 for ti,vertex in enumerate(vertices):
  terminal[ti,:]=dijkstra(graph,directed=True,indices=vertex,limit=1125.0001,return_predecessors=False)[vertices]
  if ti%100==0:print('LIMITED_DISTANCE',ti,len(vertices),flush=True)
 symmetric=np.minimum(terminal,terminal.T);np.fill_diagonal(symmetric,0);symmetric[~np.isfinite(symmetric)]=0
 # Zero-length links between shared anchor vertices receive a tiny selection weight.
 for i in range(len(vertices)):
  for j in range(i+1,len(vertices)):
   if vertices[i]==vertices[j]:symmetric[i,j]=symmetric[j,i]=.0001
 tree=minimum_spanning_tree(csr_matrix(symmetric)).tocoo();pathrows=[];used_segments={};terminal_links=Counter()
 for link,(a,b) in enumerate(zip(tree.row,tree.col),1):
  a,b=int(a),int(b)
  if terminal[b,a]<terminal[a,b]:a,b=b,a
  _,predecessor=dijkstra(graph,directed=True,indices=vertices[a],limit=1125.001,return_predecessors=True)
  target=vertices[b];source=vertices[a];chain=[target]
  while target!=source:
   target=int(predecessor[target]);assert target>=0;chain.append(target)
  chain.reverse();terminal_links[anchor_keys[a]]+=1;terminal_links[anchor_keys[b]]+=1
  if len(chain)<2:continue
  points=[xy[node_ids[v]] for v in chain];geometry=QgsGeometry.fromPolylineXY(points)
  pathrows.append((geometry,{'link_id':link,'from_hex':tf[anchor_keys[a]]['hex_id'],'to_hex':tf[anchor_keys[b]]['hex_id'],'distance_m':float(terminal[a,b]),'mode':mode,'status':'calculated candidate; not observed tourist travel'+('; turn restrictions NOT applied' if mode=='drive' else '')}))
  for u,v in zip(chain,chain[1:]):
   key=(min(u,v),max(u,v));used_segments[key]=QgsGeometry.fromPolylineXY([xy[node_ids[u]],xy[node_ids[v]]])
 save(mode+'_paths',('Пешеходные' if mode=='walk' else 'Автомобильные')+' связи · расчётный сценарий',pathrows,pathfields)
 lengths=defaultdict(float)
 for g in used_segments.values():
  for fid in gridindex.intersects(g.boundingBox()):
   hexgeom=grid[fid].geometry()
   if not g.intersects(hexgeom):continue
   size=g.intersection(hexgeom).length()
   if size>.01:lengths[grid[fid]['hex_id']]+=size
 selected=[];connectors=[]
 for f in grid.values():
  hid=f['hex_id'];base=f['hex_id'] in selected_ids;length=lengths.get(hid,0.);link=length>.01;row={'hex_id':hid,'tourism':int(base),'connector':int(link and not base),'path_m':length,'status':'tourism' if base else 'connector_candidate' if link else 'not_selected'};all_metrics[hid].update({mode+'_m':length,mode+'_connector':int(link and not base),mode+'_included':int(base or link)})
  if base or link:selected.append((f.geometry(),row))
  if link and not base:connectors.append((f.geometry(),row))
 fields=[('hex_id',QVariant.String),('tourism',QVariant.Int),('connector',QVariant.Int),('path_m',QVariant.Double),('status',QVariant.String)]
 save(mode+'_connector_hex',mode+' · связующие ячейки-кандидаты',connectors,fields,'MultiPolygon')
 save(mode+'_scenario_hex',mode+' · туристские и связующие ячейки',selected,fields,'MultiPolygon')
 union=QgsGeometry.unaryUnion([g for g,a in selected]);save(mode+'_scenario_extent',mode+' · граница расчётного сценария',[(union,{'mode':mode,'area_km2':union.area()/1e6})],[('mode',QVariant.String),('area_km2',QVariant.Double)],'MultiPolygon')
 summary[mode]={'network_vertices':len(ni),'directed_arcs':len(arcs),'anchored_hexes':len(vertices),'hexes_without_network_inside':failed,'path_count':len(pathrows),'connector_hexes':len(connectors),'total_scenario_hexes':len(selected),'area_km2':union.area()/1e6,'isolated_anchors':[tf[i]['hex_id'] for i in anchor_keys if terminal_links[i]==0],'ways_skipped_geometry_mismatch':skipped}
 del graph,arcs,segments,idx,xy,uv
 print('MODE_DONE',mode,json.dumps(summary[mode],ensure_ascii=False),flush=True)


kept=[(g,a) for g,a in pathrows if a['distance_m']<=1125+.0001]
route=QgsGeometry.unaryUnion([g for g,a in kept]) if kept else QgsGeometry()
connector=set()
for f in allfeatures:
 if f['hex_id'] not in selected_ids and not route.isEmpty() and route.intersects(f.geometry()) and route.intersection(f.geometry()).length()>.01:connector.add(f['hex_id'])
included=selected_ids|connector
union=QgsGeometry.unaryUnion([f.geometry() for f in allfeatures if f['hex_id'] in included])
result=dict(variant=variant,tourist_ids=sorted(selected_ids),connector_ids=sorted(connector),included_ids=sorted(included),tourist=len(selected_ids),connector=len(connector),total=len(included),retained_links=len(kept),area_km2=union.area()/1e6,fragments=len(union.asMultiPolygon()) if union.isMultipart() else 1,network_summary=summary)
(out/(variant+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(out/(variant+'_граница.geojson')).write_text(json.dumps(dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:32639')),features=[dict(type='Feature',properties=dict(variant=variant),geometry=json.loads(union.asJson()))]),ensure_ascii=False),encoding='utf-8')
print('RESULT',variant,len(selected_ids),len(connector),len(included),flush=True)
