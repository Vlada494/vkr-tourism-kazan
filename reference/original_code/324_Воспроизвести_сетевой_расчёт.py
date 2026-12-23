import sys,pathlib,json,gzip,math,time,warnings
warnings.filterwarnings('ignore',category=DeprecationWarning)
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
import networkx as nx
from pyproj import Transformer
p=pathlib.Path('outputs/Дополнение_анкета_и_пешеходная_сеть/05_Граф_узлы_и_дуги.json.gz')
a=json.loads(gzip.decompress(p.read_bytes())); G=nx.DiGraph(); G.add_nodes_from((v['id'],{'x':v['x'],'y':v['y']})for v in a['nodes']);G.add_weighted_edges_from((v['u'],v['v'],v['length_m']) for v in a['edges']);T=Transformer.from_crs(4326,32639,always_xy=True)
ss=[]
for i,(lon,lat) in enumerate([(49.1510,55.7947),(49.1499,55.8051),(49.1553,55.8200)],1):
 x,y=T.transform(lon,lat); d,n=min((math.hypot(v['x']-x,v['y']-y),v['id'])for v in a['nodes']);ss.append({'id':'S'+str(i),'lon':lon,'lat':lat,'node':n,'snap_m':d})
rs=[]
for s in ss:
 for t in ss:
  if s==t:continue
  try:
   m=nx.shortest_path_length(G,s['node'],t['node'],weight='weight');rs.append({'from':s['id'],'to':t['id'],'network_m':m,'walk_min':(m+s['snap_m']+t['snap_m'])/75})
  except nx.NetworkXNoPath:rs.append({'from':s['id'],'to':t['id'],'reachable':False})
r={'stations':ss,'routes':rs,'method':'Ориентировочные точки, привязка к ближайшему узлу, длины направленного графа / 75 м/мин + прямые связки к узлам; не расчёт от входов. Задержки, ступени и уклон не учтены.'};pathlib.Path('work/aeromost/scenario_network.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(r,ensure_ascii=False))
# A separate multimodal indicator. It never replaces a walking-only zone rule.
from shapely.geometry import shape,Point,box
from shapely.ops import transform
from shapely import STRtree
source=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки/data.js')
D=json.loads(source.read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
pts=[Point(v['x'],v['y'])for v in a['nodes']];tree=STRtree(pts)
xy=[T.transform(s['lon'],s['lat'])for s in ss];clip=box(min(x for x,y in xy)-950,min(y for x,y in xy)-450,max(x for x,y in xy)+950,max(y for x,y in xy)+500)
M=nx.DiGraph();M.add_weighted_edges_from((e['u'],e['v'],e['length_m']/75)for e in a['edges'])
for s in ss:
 M.add_edge(s['node'],s['id'],weight=s['snap_m']/75);M.add_edge(s['id'],s['node'],weight=s['snap_m']/75)
base=[nx.single_source_dijkstra_path_length(M.reverse(copy=False),s['id'],cutoff=35,weight='weight')for s in ss]
for i,s in enumerate(ss):
 for j,t in enumerate(ss):
  if i==j:continue
  ride=12*(1161.07/2854.86 if {i,j}=={0,1} else 1693.79/2854.86 if {i,j}=={1,2} else 1)
  cost=5+ride+(2 if {i,j}=={0,2} else 0)
  M.add_edge(s['id'],t['id'],weight=cost)
after=[nx.single_source_dijkstra_path_length(M.reverse(copy=False),s['id'],cutoff=35,weight='weight')for s in ss]
cells={}
for f in D['hexes']['features']:
 g=transform(T.transform,shape(f['geometry']))
 if not g.intersects(clip):continue
 inds=[int(i)for i in tree.query(g,predicate='intersects')]
 if not inds:
  cells[f['properties']['hex_id']]={'status':'no_graph_node_inside_cell','before':None,'after':None,'gained':None};continue
 idx=min(inds,key=lambda i:pts[i].distance(g.centroid));n=a['nodes'][idx]['id']
 b=[s['id']for j,s in enumerate(ss)if base[j].get(n,999)<=30]
 c=[s['id']for j,s in enumerate(ss)if after[j].get(n,999)<=30]
 cells[f['properties']['hex_id']]={'status':'calculated','node':n,'before':b,'after':c,'gained':sorted(set(c)-set(b))}
res={'threshold_min':30,'onboard_full_min':12,'waiting_each_boarding_min':5,'transfer_through_S2_min':2,'adjacent_ride_times':'12 minutes distributed by project section lengths; scenario assumption, not timetable','indicator':'Достижимость тех же ориентировочных узлов за 30 минут пешком / пешком + канатка; не исходное правило пешеходного потенциала','cells':cells,'calculated_cells':sum(c['status']=='calculated'for c in cells.values()),'improved_cells':sum(bool(c['gained'])for c in cells.values()),'no_anchor_cells':sum(c['status']!='calculated'for c in cells.values())}
pathlib.Path('work/aeromost/access_scenario.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding='utf-8');print('ACCESS',res['calculated_cells'],res['improved_cells'],res['no_anchor_cells'])

