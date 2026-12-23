import collections,json,sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8');W=Path(__file__).resolve().parents[1]/'work/local_field_20261027'
books=json.loads((W/'source_workbooks_extraction.json').read_text(encoding='utf-8'));rows=books[0]['sheets'][0]['rows']
docs=json.loads((W/'source_docx_with_breaks.json').read_text(encoding='utf-8'));D={d['source_id']:d for d in docs}
P={r['key']:r for r in json.loads((W/'places_expanded.json').read_text(encoding='utf-8'))};routes=[]
def route(source,case,locator,seq,mode,quote,note='',scenario='routine'):
 assert all(k in P for k in seq)
 routes.append(dict(source_type=source,case_id=case,locator=locator,ordered_places=seq,mode=mode,scenario=scenario,quote=quote,note=note,
  geometry_rule='Nonspatial reported relationship only; no invented movement line'))
survey=[
 ('S002',['metro_kozya','metro_kreml','kaban'],'not_specified'),
 ('S012',['shosse','pushkin'],'not_specified'),
 ('S019',['daursk','chernyshev','mislav'],'not_specified'),
 ('S020',['shosse','kommunar'],'not_specified'),('S020',['baumana','profsoyuznaya'],'not_specified'),
 ('S022',['frunze','metro_kozya'],'not_specified'),('S022',['vishnevsky','kalinin'],'not_specified'),('S022',['kremlin','koltso'],'not_specified'),
 ('S026',['frunze','dekabrist','brkasim'],'not_specified'),
 ('S028',['avia_district','festival'],'not_specified'),('S028',['festival','kaban'],'not_specified'),
 ('S037',['univ_prospect','vishnevsky','millennium','amirhan'],'car'),('S037',['metro_dubrav','center'],'metro'),
 ('S040',['karbyshev','kazanmall'],'not_specified'),('S040',['karbyshev','saban'],'not_specified'),
 ('S041',['lenin_dam','bulak','pushkin','bigred'],'not_specified'),
 ('S046',['pavlyuhin','kremlin'],'not_specified'),('S047',['kremlin','baumana','petersburg'],'not_specified'),
 ('S049',['hakim','kremlin'],'walking'),('S049',['gorky','kremlin_bank','kremlin'],'walking'),
 ('S050',['aivaz','tihoretsk','aivaz'],'not_specified'),
 ('S054',['druzhin','tandem'],'not_specified'),('S054',['druzhin','archcollege'],'not_specified'),('S054',['druzhin','chempark'],'not_specified'),
 ('S058',['kazanka_bank','gorky'],'walking'),('S059',['salma','sakharov'],'not_specified'),('S059',['salma','pushkin'],'not_specified'),
 ('S060',['metro_gorki','metro_tukay'],'walking_or_metro'),
 ('S062',['smena','library'],'not_specified'),('S063',['metro_tukay','kaban','st_slaboda'],'not_specified'),
 ('S064',['metro_kozya','metro_kreml'],'not_specified'),
 ('S067',['maksimov','tandem'],'not_specified'),('S067',['kaban','blacklake'],'not_specified'),
 ('S068',['tukay_square','kremlin','blacklake','pushkin','tukay_square'],'not_specified'),
 ('S068',['tukay_square','hermitage_garden','sandetsky','kazanka_bank','library','pushkin','tukay_square'],'not_specified'),
 ('S072',['gorkipark_mall','art_residential'],'tram'),
]
for sid,seq,mode in survey:
 n=int(sid[1:]);route('survey',sid,'SURVEY:Sheet!AF'+str(n+1),seq,mode,str(rows[n][31]),'Последовательность вручную проверена по явной конструкции маршрута; пропущены личные адреса и неустановленные конечные точки.')
def ip(case,doc,p,seq,mode,scenario='routine',note=''):
 text=next(v['text'] for v in D[doc]['paragraphs'] if v['p']==p);locator=f'{doc}:P{p}'
 if doc in ('DOC02','DOC04'):
  tt=json.loads((W/'interview_turns.json').read_text(encoding='utf-8'));chosen=[t for t in tt if t['source_id']==doc and t['turn'] in ([28,29] if doc=='DOC02' else [17,18])];text='\n'.join(t['text'] for t in chosen);locator+=':T'+','.join(str(t['turn']) for t in chosen)
 route('interview',case,locator,seq,mode,text,note,scenario)
ip('I01','DOC12',93,['metro_kozya','lenin_dam','kremlin'],'walking','walk')
ip('I01','DOC12',96,['chistopol','rivera','millennium'],'walking','walk')
ip('I01','DOC12',286,['baumana','kaban'],'walking','walk')
ip('I01','DOC12',286,['baumana','profsoyuznaya','blacklake','uram'],'walking','walk','Одна из проговорённых альтернатив, не обязательная траектория всех прогулок.')
ip('I03','DOC01',34,['chekhov_market','kgasu','petersburg','koltso','kamal_old','left_bulak','kfu'],'walking')
ip('I03','DOC01',34,['gorky','millennium','kazanka_bank','gorky'],'walking','walk')
ip('I03','DOC01',34,['vishnevsky','ekiyat'],'walking','walk')
ip('I03','DOC01',34,['riverport','kamal_old'],'walking','walk')
ip('I03','DOC01',37,['arsk_cemetery','gorky','kazanka_bank','kremlin','petersburg','volkov','chekhov','kgasu'],'walking','guest_recommendation')
ip('I04','DOC01',46,['ippodrome','lumumba','korston','opera','kamal_old','st_slaboda','tukay_st'],'public_transport_and_walking')
ip('I04','DOC01',46,['kgasu','zelenaya','aivaz','lyadsky','korston'],'walking','walk')
ip('I05','DOC02',4,['ekiyat','tukay_square','kremlin','lenin_dam'],'car','arrival','Фрагмент 22:13–23:47: значимая последовательность возвращения в город, не повседневный пеший маршрут.')
ip('I06','DOC04',4,['lenin_dam','kremlin','paraskeva'],'not_specified','routine','Фрагмент 07:45–08:40; не соединять все ориентиры, перечисленные при рисовании.')
# Retain actual map relation evidence separately only when an annotated connection can be checked with the notes.
route('mental_map','M01','MAP:Адель.png#metro_line',['metro_prospect','metro_gorki','metro_amet','metro_sukon','metro_tukay','metro_kreml','metro_kozya'],'metro','Схематическая линия метро на рисунке, сопоставленная с подписями станций.','Схема транспортного ориентирования; не доказательство поездки по всей линии.','schematic_orientation')
edges=[]
for i,r in enumerate(routes,1):
 r['route_id']='LR'+str(i).zfill(3)
 for j,(a,b) in enumerate(zip(r['ordered_places'],r['ordered_places'][1:]),1):
  if a==b:continue
  edges.append({**{k:r[k] for k in ('route_id','source_type','case_id','locator','mode','scenario','quote','note')},'edge_order':j,'from_key':a,'to_key':b,'from_name':P[a]['name'],'to_name':P[b]['name']})
group=collections.defaultdict(list)
for e in edges:
 if e['scenario']=='schematic_orientation':continue
 a,b=sorted([e['from_key'],e['to_key']]);group[(e['source_type'],a,b)].append(e)
summary=[]
for (s,a,b),ee in sorted(group.items()):
 ids=sorted({e['case_id'] for e in ee});summary.append(dict(source_type=s,from_key=a,to_key=b,from_name=P[a]['name'],to_name=P[b]['name'],respondents_n=len(ids),case_ids='|'.join(ids),route_ids='|'.join(sorted({e['route_id'] for e in ee})),repeated=int(len(ids)>=2)))
for name,value in [('reported_routes',routes),('reported_connection_evidence',edges),('reported_connections_summary',summary)]:
 (W/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
print('Reported sequences',len(routes),'edges',len(edges),'unique source-specific links',len(summary),'repeated',sum(r['repeated'] for r in summary))
