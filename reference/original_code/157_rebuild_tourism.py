"""Обновление туристской серии без обращения к данным опроса. QGIS 3.40."""
from pathlib import Path
from collections import defaultdict,Counter
import os,sys,json,csv,sqlite3,shutil,hashlib,argparse
ROOT=Path(__file__).resolve().parents[1]
PACKAGED=Path(__file__).parent.name=='code'
args=argparse.ArgumentParser();args.add_argument('--source',type=Path,default=ROOT if PACKAGED else Path('C:/Users/Vlada/Desktop/вкр/Актуальные материалы ВКР — 02.12.2026/02_Туристские_данные_Т1–Т4'));args.add_argument('--output',type=Path,default=ROOT.parent/(ROOT.name+'_rebuilt') if PACKAGED else ROOT/'outputs/tourism_20261204');a=args.parse_args()
SRC=a.source.resolve();OUT=a.output.resolve()
assert SRC!=OUT,'Исходная серия должна сохраняться отдельно от выпуска'
INPUTS=ROOT/'sources' if PACKAGED else ROOT/'work/market_audit'
DEFS=ROOT/'sources/new_program_stops.json' if PACKAGED else ROOT/'work/new_program_stops.json'
AUDIT=INPUTS/'review_audit_20261202_03.json' if PACKAGED else INPUTS/'registry.json'
EXTRAGEO=ROOT/'sources/extra_geometries.json' if PACKAGED else ROOT/'work/extra_geometries.json'
for d in ['gis','tables','maps/png','maps/pdf','code','sources']: (OUT/d).mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(SRC/'code'))
from qgis.core import *
from qgis.PyQt.QtCore import QVariant,Qt
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase,QFontMetrics
from maps_m import sheet,txt,rect,stroke,frame,fill,dot,line_symbol,show,thematic,north,overview_indicator,labels
from spatial_m import dest_layer,load
from series_layout import linked_scale

def csvwrite(name,rows,fields=None):
 rows=list(rows)
 if fields is None:fields=list(rows[0]) if rows else []
 with (OUT/'tables'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
def csvread(path):
 with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def ro(path):
 c=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c
def qstr(v):return str(v) if v is not None and not QgsVariantUtils.isNull(v) else ''

app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for name in ['arial.ttf','arialbd.ttf','ariali.ttf']:
 QFontDatabase.addApplicationFont(str(Path('C:/Windows/Fonts')/name))
assert QFontMetrics(QFont('Arial')).inFont('К'), 'Не загружен шрифт с кириллицей'
p=QgsProject.instance();assert p.read(str(SRC/'gis/Kazan_NIR3_T1-T4_v2.qgz'))
old_layouts=list(p.layoutManager().layouts())
oldT2=next(l for l in old_layouts if l.name().startswith('02'))
oldOverview=oldT2.itemById('m2_overview');oldDetail=oldT2.itemById('m2_detail')
background_names={'Граница Казани · только контур','Основные дороги · обзор','Основные дороги · фрагменты','Второстепенные улицы · обзор','Второстепенные улицы · фрагменты','Пешеходные дорожки','Застройка','Реки и каналы · оси','Вода · полные полигоны','Жилые и промышленные кварталы','Природные территории'}
citybg=[l for l in oldOverview.layers() if l.name() in background_names]
detailbg=[l for l in oldDetail.layers() if l.name() in background_names]
assert any('Вода' in l.name() for l in citybg)
# Только локальные исходники. Файлы копируются, исходная серия не редактируется.
files=['tourism_series.gpkg','mentions_m.gpkg','t4_theme_v2.gpkg','t2_corrections.gpkg','osm_full_context.gpkg','osm_t1_context.gpkg']
for name in files:
 target=OUT/'gis'/name
 if not target.exists():shutil.copy2(SRC/'gis'/name,target)
for l in p.mapLayers().values():
 raw=l.source();srcpath=raw.split('|')[0];name=Path(srcpath).name
 if name in files:
  l.setDataSource(str(OUT/'gis'/name)+raw[len(srcpath):],l.name(),l.providerType())
assert all(l.isValid() for l in p.mapLayers().values())

geo={};names={};prec={};geometry_source={};basehex={};geotype={}
for tab in ['places_points','places_lines','places_areas']:
 l=load(OUT/'gis/tourism_series.gpkg',tab)
 for f in l.getFeatures():
  id=qstr(f['place_id']);names[id]=qstr(f['canonical_name']);prec[id]=qstr(f['precision']);geometry_source[id]=qstr(f['geometry_source']);basehex[id]=qstr(f['hex_id']);geo[id]=QgsGeometry(f.geometry());geotype[id]=geo[id].type()
catalog={}
with ro(OUT/'gis/mentions_m.gpkg') as c:
 catalog={r['object_id']:dict(r) for r in c.execute('select * from m_catalog')}
 pairs={(r['object_id'],r['review_id']) for r in c.execute('select object_id,review_id from m_pair_index')}
 old_hex={r['hex_id']:dict(r) for r in c.execute('select hex_id,M,O,C from m_hex')}
 old_Uh=defaultdict(set)
 for r in c.execute('select hex_id,review_id from m_hex_reviews'):old_Uh[r['hex_id']].add(r['review_id'])
for tab in ['m_places_points','m_places_lines','m_places_areas']:
 for f in load(OUT/'gis/mentions_m.gpkg',tab).getFeatures():
  id=qstr(f['object_id']);geo[id]=QgsGeometry(f.geometry());names[id]=qstr(f['object']);prec[id]=qstr(f['precision']);geometry_source[id]=qstr(f['geometry_source']);basehex[id]=qstr(f['hex_id']);geotype[id]=geo[id].type()
transform=QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),QgsCoordinateReferenceSystem('EPSG:32639'),p)
for row in json.loads(EXTRAGEO.read_text(encoding='utf-8')):
 id=row['place_id'];g=QgsGeometry.fromPointXY(QgsPointXY(row['lon'],row['lat']));g.transform(transform)
 geo[id]=g;names[id]=row['name'];prec[id]=row['precision'];geometry_source[id]=row['url']+'; снимок '+row['snapshot'];basehex[id]='';geotype[id]=g.type()
# Применяем сохранённые проверенные исправления на уровне пар, затем считаем заново.
corrections=csvread(SRC/'tables/Т2_Свидетельства_поправок.csv')
for r in corrections:
 pair=(r['object_id'],r['review_id'])
 if r['object_id']=='food_buyan':pairs.discard(pair)
 else:pairs.add(pair)
catalog.pop('food_buyan',None)
church='KZN_OFF_b7257cd933c9'
catalog[church]={'object_id':church,'object':names[church],'hex_id':basehex[church],'kind':'temple','precision':prec[church]}
Uobj=defaultdict(set)
for id,r in pairs:Uobj[id].add(r)
assert len(Uobj)==348
Uhexfor={id:r.get('hex_id','') for id,r in catalog.items()}

registry=json.loads(AUDIT.read_text(encoding='utf-8'))
excluded_geo={'T27015','T46848','T61315'}
accepted={r['id']:r for r in registry if r['status']=='Проходит' and r['id'] not in excluded_geo}
assert len(accepted)==26
newdefs=json.loads(DEFS.read_text(encoding='utf-8'))
with ro(OUT/'gis/tourism_series.gpkg') as c:positions=[dict(r) for r in c.execute("select * from program_position where period='актуальный снимок'")]
Oobj=defaultdict(set);Kobj=defaultdict(set);Kview=defaultdict(set);offerrows=[];unresolved=[]
active_roles={'stop','area','line','stop_optional_detail'}
for r in positions:
 id=r['place_id'];pid=r['program_id'];role=r['role_in_program'];isO=pid.startswith('O')
 if isO:
  if id and r['status'] in ['привязано','широкая география'] and id in geo:Oobj[id].add(pid)
 elif pid not in accepted:continue
 elif not id or id not in geo or role=='состав не установлен':
  unresolved.append({'program_id':pid,'place':r['original_name'],'reason':'Исходная позиция не локализована или состав не установлен','url':r['source_url']});continue
 elif any(x in role for x in ['проезд','из окна','панорама']):Kview[id].add(pid)
 else:Kobj[id].add(pid)
 if isO or pid in accepted:
  offerrows.append({'program_id':pid,'source':'О' if isO else 'К','place_id':id,'place':r['canonical_name'],'role':role,'counted':int((pid in Oobj[id]) if isO else (pid in Kobj[id])),'url':r['source_url'],'basis':'Сохранённая разметка исходной программы'})
for pid,roles in newdefs.items():
 assert pid in accepted
 for role,ids in roles.items():
  for id in ids:
   if role=='unresolved' or id not in geo:
    unresolved.append({'program_id':pid,'place':id,'reason':'Неоднозначное название или нет проверенной геометрии','url':accepted[pid]['url']});continue
   counted=role in active_roles
   if counted:Kobj[id].add(pid)
   elif role in ['view','broad_view','transit','optional']:Kview[id].add(pid)
   offerrows.append({'program_id':pid,'source':'К','place_id':id,'place':names[id],'role':role,'counted':int(counted),'url':accepted[pid]['url'],'basis':'Проверка опубликованного описания 04.12.2026'})

grid=load(OUT/'gis/tourism_series.gpkg','hex_reference');boundary=load(OUT/'gis/tourism_series.gpkg','kazan_boundary')
gridgeos={qstr(f['hex_id']):QgsGeometry(f.geometry()) for f in grid.getFeatures()};byfid={f.id():qstr(f['hex_id']) for f in grid.getFeatures()};index=QgsSpatialIndex(grid.getFeatures())
city=QgsGeometry.unaryUnion([f.geometry() for f in boundary.getFeatures()])
hexfor={};wide=set()
for id in set(Uobj)|set(Oobj)|set(Kobj)|set(Kview):
 g=geo.get(id)
 if not g or g.isEmpty():continue
 hx=basehex.get(id,'')
 # Условные точки крупных территорий и линии не превращаются в точные посещения ячейки.
 if g.type()==QgsWkbTypes.LineGeometry or 'условн' in prec.get(id,'').lower():hx=''
 if hx and hx in gridgeos and gridgeos[hx].intersects(g):hexfor[id]=hx;continue
 if g.type()==QgsWkbTypes.PointGeometry:
  candidates=[byfid[i] for i in index.intersects(g.boundingBox()) if gridgeos[byfid[i]].intersects(g)]
  if len(candidates)==1:hexfor[id]=candidates[0];continue
 elif g.type()==QgsWkbTypes.PolygonGeometry and max(g.boundingBox().width(),g.boundingBox().height())<=230:
  candidates=[byfid[i] for i in index.intersects(g.boundingBox()) if gridgeos[byfid[i]].contains(g)]
  if len(candidates)==1:hexfor[id]=candidates[0];continue
 wide.add(id)
Uh=old_Uh;Kh=defaultdict(set);Oh=defaultdict(set)
for r in corrections:
 if r['object_id']!='food_buyan':Uh[basehex[r['object_id']]].add(r['review_id'])
assert sum(bool(v) for v in Uh.values())==94
for dic,hdic in [(Kobj,Kh),(Oobj,Oh)]:
 for id,vals in dic.items():
  if id in hexfor:hdic[hexfor[id]].update(vals)

dest=OUT/'gis/tourism_updated.gpkg'
fields={'hex_id':str,'O':int,'K':int,'U':int,'old_K':int,'K_delta':int,'observed':int,'official_only':int,'source_class':str}
hexrows=[];metrics=[]
for hx,g in gridgeos.items():
 o,k,u=len(Oh[hx]),len(Kh[hx]),len(Uh[hx]);old=old_hex.get(hx,{}).get('C',0)
 cls='К и У' if k and u else 'К без У' if k else 'У без К' if u else 'Только О' if o else 'Нет свидетельств'
 a=dict(hex_id=hx,O=o,K=k,U=u,old_K=old,K_delta=k-old,observed=int(k>0 or u>0),official_only=int(o>0 and k==0 and u==0),source_class=cls)
 hexrows.append((a,g));metrics.append(a)
dest_layer(dest,'hex_indicators','MultiPolygon',fields,hexrows)
objfields={'place_id':str,'name':str,'O':int,'K':int,'U':int,'K_view':int,'hex_id':str,'U_hex_id':str,'precision':str,'geometry_source':str}
objrows=defaultdict(list);objstats=[]
for id in sorted(set(Uobj)|set(Oobj)|set(Kobj)|set(Kview)):
 if id not in geo:continue
 g=geo[id];a=dict(place_id=id,name=names[id],O=len(Oobj[id]),K=len(Kobj[id]),U=len(Uobj[id]),K_view=len(Kview[id]),hex_id=hexfor.get(id,''),U_hex_id=Uhexfor.get(id,''),precision=prec.get(id,''),geometry_source=geometry_source.get(id,''))
 objrows[g.type()].append((a,g));objstats.append(a)
for typ,kind,wkb in [(QgsWkbTypes.PointGeometry,'points','MultiPoint'),(QgsWkbTypes.LineGeometry,'lines','MultiLineString'),(QgsWkbTypes.PolygonGeometry,'areas','MultiPolygon')]:dest_layer(dest,'places_'+kind,wkb,objfields,objrows[typ])
csvwrite('01_Программы_и_территориальный_отбор.csv',[dict(r,territory_status='Исключена: загородная программа с одной городской остановкой' if r['id'] in excluded_geo else 'Принята: городской маршрут' if r['id'] in accepted else 'Не включена по результатам аудита',included=int(r['id'] in accepted)) for r in registry])
csvwrite('02_Позиции_программ.csv',offerrows)
csvwrite('03_Неразрешённые_позиции.csv',unresolved,['program_id','place','reason','url'])
csvwrite('04_Показатели_гексагонов.csv',metrics)
csvwrite('05_Показатели_мест.csv',objstats)
csvwrite('06_Исправления_упоминаний.csv',corrections)
csvwrite('07_Пары_отзыв_место.csv',({'place_id':id,'review_id':rid} for id,rid in sorted(pairs)))
csvwrite('08_Программы_по_ячейкам.csv',({'hex_id':hx,'source':s,'program_id':pid} for s,d in [('О',Oh),('К',Kh)] for hx,ids in d.items() for pid in sorted(ids)))
csvwrite('09_Отзывы_по_ячейкам.csv',({'hex_id':hx,'review_id':rid} for hx,ids in Uh.items() for rid in sorted(ids)))
csvwrite('10_Изменения_коммерческого_слоя.csv',[r for r in metrics if r['K_delta']])

stats={'date':'2026-12-04','programs':len(accepted),'new_programs':sum(not k.startswith('C') for k in accepted),'prior_retained':sum(k.startswith('C') for k in accepted),'excluded_country':sorted(excluded_geo),'reviews':570,'review_place_pairs':len(pairs),'review_places':sum(bool(v) for v in Uobj.values()),'grid_cells':len(metrics),'cells_O':sum(r['O']>0 for r in metrics),'cells_K':sum(r['K']>0 for r in metrics),'cells_U':sum(r['U']>0 for r in metrics),'cells_observed':sum(r['observed'] for r in metrics),'cells_official_only':sum(r['official_only'] for r in metrics),'old_cells_K':sum(r['C']>0 for r in old_hex.values()),'added_cells_K':sum(r['K']>0 and r['old_K']==0 for r in metrics),'removed_cells_K':sum(r['K']==0 and r['old_K']>0 for r in metrics),'unresolved_positions':len(unresolved),'mapped_K_places':sum(r['K']>0 for r in objstats),'exact_K_places':sum(r['K']>0 and bool(r['hex_id']) for r in objstats),'nonexact_K_places':sum(r['K']>0 and not r['hex_id'] for r in objstats)}
(OUT/'tables/Итоги_пересчёта.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print('CALCULATED',json.dumps(stats,ensure_ascii=False),flush=True)

# Убираем старые макеты Т1-Т3, сохраняем тематические листы Т4 на прежнем корпусе.
lm=p.layoutManager()
for l in old_layouts:
 if not l.name().startswith('Т4'):lm.removeLayout(l)
layers=[]
# Заканчиваем запись GeoPackage до открытия картографических слоёв этого файла.
labelids=['kremlin','chasha','allreligions','alafuzov','uram','wheel','library','blacklake']
shortlabels={'kremlin':'Казанский Кремль','chasha':'Центр семьи «Казан»','allreligions':'Храм всех религий','alafuzov':'Фабрика Алафузова','uram':'Парк «Урам»','wheel':'Колесо обозрения','library':'Национальная библиотека','blacklake':'Чёрное озеро'}
anchorrows=[]
for id in labelids:
 if id in geo:
  gg=geo[id];gg=gg if gg.type()==QgsWkbTypes.PointGeometry else gg.pointOnSurface() if gg.type()==QgsWkbTypes.PolygonGeometry else gg.centroid()
  anchorrows.append(({'name':shortlabels[id],'O':len(Oobj[id]),'K':len(Kobj[id]),'U':len(Uobj[id])},gg))
dest_layer(dest,'orientation_labels','MultiPoint',{'name':str,'O':int,'K':int,'U':int},anchorrows)
def add(tab,name,subset='',style=None):
 l=load(dest,tab);l.setName(name)
 if subset:assert l.setSubsetString(subset)
 if style:show(l,style)
 p.addMapLayer(l);layers.append(l);return l
classesO=[(1,1),(2,3),(4,6),(7,12),(13,100)]
classesK=[(1,1),(2,3),(4,7),(8,12),(13,100)]
classesU=[(1,4),(5,14),(15,39),(40,99),(100,570)]
def thematichex(field,classes,colors):
 l=add('hex_indicators',field+' · локализованные позиции',f'"{field}">0');thematic(l,field,classes,colors);return l
Ohex=thematichex('O',classesO,['#E3E9F3','#C2D4E8','#92B3D4','#5C8BB8','#28587F'])
Khex=thematichex('K',classesK,['#FAE4C9','#F2C68D','#E39C55','#C3732F','#8F4316'])
Uhex=thematichex('U',classesU,['#E0F1DE','#B9DCB0','#7FBD8C','#409368','#176347'])
def wide_layers(field,color):
 result=[]
 excluded="'volga','kazanka','kaban','sredniy_kaban','upper_kaban','protok_lake'"
 for typ,wkb in [('lines',QgsWkbTypes.LineGeometry),('areas',QgsWkbTypes.PolygonGeometry)]:
  counthex='U_hex_id' if field=='U' else 'hex_id'
  l=add('places_'+typ,field+' · именованные '+typ,f'"{field}">0 AND "{counthex}" = \'\' AND "place_id" NOT IN ({excluded})',line_symbol(color,.38,'dash') if typ=='lines' else fill('transparent',color,.28));result.append(l)
 return result
Owide=wide_layers('O','#547C9F');Kwide=wide_layers('K','#A36D3B');Uwide=wide_layers('U','#387C62')
Kviews=add('places_points','Показ из транспорта или необязательное посещение','"K_view">0',dot('#FFFFFF',1.9,'#C08458'))
obs=add('hex_indicators','Т3 · наблюдаемый каркас','"observed">0 OR "official_only">0')
rr=QgsRuleBasedRenderer.Rule(None)
for cat,color in [('Только О','#E4E9EE'),('У без К','#B4D6AE'),('К без У','#52AAB1'),('К и У','#1B6B57')]:
 rule=QgsRuleBasedRenderer.Rule(fill(color,'#FFFFFF',.12));rule.setFilterExpression('"source_class"=\''+cat+'\'');rule.setLabel(cat);rr.appendChild(rule)
obs.setRenderer(QgsRuleBasedRenderer(rr))
changes=add('hex_indicators','Изменение коммерческого охвата','"K">0 OR "old_K">0')
rr=QgsRuleBasedRenderer.Rule(None)
for expr,label,col in [('"K">0 AND "old_K">0','Сохранённый охват','#B9C9BD'),('"K">0 AND "old_K"=0','Добавленные ячейки','#147A78'),('"K"=0 AND "old_K">0','Ячейки прежней выборки','#D9A1A1')]:
 rule=QgsRuleBasedRenderer.Rule(fill(col,'#FFFFFF',.13));rule.setFilterExpression(expr);rule.setLabel(label);rr.appendChild(rule)
changes.setRenderer(QgsRuleBasedRenderer(rr))
placeslabels=add('places_points','Ориентиры','"place_id" IN (\''+"','".join(labelids)+'\')')
labels(placeslabels,'name',8.2,True)
# Добавляем подписи крупных мест в их опорных точках только для ориентирования.
orient=add('orientation_labels','Основные ориентиры');labels(orient,'name',8.1,True);show(orient,dot('#66746D',1.4))
fieldlabels={}
for field in ['O','K','U']:
 l=add('orientation_labels','Ориентиры '+field,f'"{field}">0');labels(l,'name',8.1,True);show(l,dot('#66746D',1.4));fieldlabels[field]=l
documented=load(OUT/'gis/mentions_m.gpkg','m_routes');documented.setName('Документированные участки перемещений из отзывов');show(documented,line_symbol('#9A633D',.7));p.addMapLayer(documented);layers.append(documented)
cityext=QgsRectangle(city.boundingBox());cityext.grow(.04*max(cityext.width(),cityext.height()))
centext=QgsRectangle(378150,6179283.8,389742.45,6190816.2)
coreext=QgsRectangle(378400,6180800,386200,6188200)
maplist=[]
def panel(l,x,y,w,h,extent,themes,key,citywide=False):
 bg=citybg if citywide else detailbg
 ol=fieldlabels.get('O' if themes and themes[0] is Ohex else 'K' if themes and themes[0] is Khex else 'U' if themes and themes[0] is Uhex else '',orient)
 m=frame(l,x,y,w,h,extent,[ol,*themes,*bg],key);linked_scale(l,m,x+4,y+h-10);north(l,x+w-8,y+9);return m
def legend(l,items,y=245):
 x=13
 for label,color,width in items:
  rect(l,x,y+2,8,4,color,'#FFFFFF',.1);txt(l,x+11,y,width-11,9,label,9.2);x+=width
def footer(l,note):
 txt(l,13,263,394,13,note,9.3,False,'#4A5850')
 stroke(l,[(13,280),(407,280)],'#B6C1BB',.2)
 txt(l,13,282,394,9,'Казань · НИР-3 · Обновление 04.12.2026. Источники: сохранённые маршруты, Tripster, Яндекс Афиша, корпус 570 отзывов. Подложка © OpenStreetMap contributors.',7.8)
def record(l,stem):lm.addLayout(l);maplist.append((l,stem))
for citywide in [True,False]:
 l=sheet(p,'01'+('а' if citywide else 'б')+' · Туристское предложение','Официальное и коммерческое предложение Казани','Т1 · Уникальные программы по локализованным позициям; протяжённые места показаны отдельно')
 ext=cityext if citywide else centext
 for j,(hx,wide,caption) in enumerate([(Ohex,Owide,'О · 33 официальных маршрута'),(Khex,Kwide,'К · 26 городских коммерческих программ')]):
  x=13+j*201;txt(l,x,38,193,8,caption,12,True);panel(l,x,49,193,187,ext,[hx,*wide]+([Kviews] if j else []),'T1_'+str(j),citywide)
 for x,cls,col in [(13,classesO,['#E3E9F3','#C2D4E8','#92B3D4','#5C8BB8','#28587F']),(214,classesK,['#FAE4C9','#F2C68D','#E39C55','#C3732F','#8F4316'])]:
  for j,((a,b),c) in enumerate(zip(cls,col)):
   rect(l,x+j*36,243,8,4,c);txt(l,x+10+j*36,240,26,9,str(a) if a==b else f'{a}-{b}' if b<100 else f'{a}+',9)
 footer(l,'Число программ в ячейке 250 м. Контуры и пунктир - география именованных мест, без восстановления точной трассы.\nПустой кружок - показ из транспорта или необязательная позиция; эти позиции не включены в К ячейки. Порог спроса: ≥100 отзывов за 2024-2026 и отзыв 2026 года.')
 record(l,'01'+('a_T1_city' if citywide else 'b_T1_center'))
l=sheet(p,'02 · Упоминания туристов','Городские места в туристских отзывах','Т2 · У - число уникальных отзывов с упоминанием места; повтор внутри одного отзыва не увеличивает счёт')
panel(l,13,48,180,188,cityext,[Uhex,*Uwide],'T2_overview',True);panel(l,204,48,203,188,coreext,[Uhex,*Uwide],'T2_detail')
legend(l,[(str(a) if a==b else f'{a}-{b}',c,50) for (a,b),c in zip(classesU,['#E0F1DE','#B9DCB0','#7FBD8C','#409368','#176347'])])
footer(l,f'Корпус: 570 отзывов; {stats["review_places"]} мест; {stats["cells_U"]} ячеек с точной привязкой. Проверенные поправки Т2 включены в расчёт.\nУпоминание не равно посещению. Пунктир и контуры сохраняют географию протяжённых мест без распределения их частоты по всем пересечённым ячейкам.')
record(l,'02_T2_mentions')
l=sheet(p,'03 · Наблюдаемый туристский каркас','Наблюдаемый туристский каркас Казани','Т3 · Включение ячейки: К > 0 или У > 0. Официальное предложение без К и У показано отдельно')
panel(l,13,48,205,188,coreext,[documented,obs,*Kwide,*Uwide],'T3_detail');panel(l,229,48,178,188,cityext,[obs,*Kwide,*Uwide],'T3_city',True)
legend(l,[('К и У','#1B6B57',75),('К без У','#52AAB1',80),('У без К','#B4D6AE',80),('Только О','#E4E9EE',95)])
footer(l,f'Наблюдаемый контур: {stats["cells_observed"]} ячеек; только официальное предложение: {stats["cells_official_only"]}. Это охват использованных источников.\nПунктир и контуры - именованные места; коричневая сплошная линия - документированный участок перемещения. Целые акватории не включены в тематический охват.')
record(l,'03_T3_observed_framework')
l=sheet(p,'04 · Изменение коммерческого охвата','Как изменилась география коммерческого предложения','Сравнение исходных 11 программ и обновлённой строгой городской выборки из 26 программ')
panel(l,13,48,180,188,cityext,[changes,*Kwide],'change_city',True);panel(l,204,48,203,188,centext,[changes,*Kwide],'change_detail')
legend(l,[('Сохранённый охват','#B9C9BD',120),('Добавленные ячейки','#147A78',120),('Прежняя выборка','#D9A1A1',120)])
footer(l,f'Локализованные позиции: было {stats["old_cells_K"]} ячеек, стало {stats["cells_K"]}; добавлено {stats["added_cells_K"]}, исключено {stats["removed_cells_K"]}.\nСравнение отражает одновременно расширение списка и уточнение отбора. Это не оценка изменения туристского потока во времени.')
record(l,'04_commercial_change')
for l in list(lm.layouts()):
 if l.name().startswith('Т4'):
  # Тематические листы не зависят от К. Сохраняем ранее проверенные привязки и частоты.
  for item in l.items():
   if isinstance(item,QgsLayoutItemLabel):
    text=item.text()
    if '—' in text:item.setText(text.replace('—','-'))
  txt(l,13,286,394,5,'Перевыпуск 04.12.2026 · Корпус 570 отзывов. Автоматическая тематическая разметка требует проверки; новые экскурсии не меняют эти частоты.',7.6,False,'#4A5850')
  stem='05_T4_scenarios' if '4.1' in l.name() else '06_T4_positive' if '4.2' in l.name() else '07_T4_problems'
  maplist.append((l,stem))
# Только слои фактически выпущенных карт и новые расчётные слои. Старые классификации не остаются активными в проекте.
used=set(l.id() for l in layers)
for l,stem in maplist:
 for item in l.items():
  if isinstance(item,QgsLayoutItemMap):used.update(x.id() for x in item.layers())
for id in list(p.mapLayers()):
 if id not in used:p.removeMapLayer(id)
p.setTitle('НИР-3 · Туристский блок · 04.12.2026')
p.setFileName(str(OUT/'gis/Kazan_Tourism_20261204.qgz'));assert p.write()
exports=[]
for l,stem in sorted(maplist,key=lambda x:x[1]):
 l.renderContext().setDpi(240)
 ex=QgsLayoutExporter(l);pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=240;pdf.forceVectorOutput=False;pdf.rasterizeWholeImage=True
 png=QgsLayoutExporter.ImageExportSettings();png.dpi=240
 assert ex.exportToPdf(str(OUT/'maps/pdf'/f'{stem}.pdf'),pdf)==QgsLayoutExporter.Success
 assert ex.exportToImage(str(OUT/'maps/png'/f'{stem}.png'),png)==QgsLayoutExporter.Success
 exports.append({'layout':l.name(),'stem':stem})
 print('EXPORTED',stem,flush=True)
(OUT/'tables/Карты.json').write_text(json.dumps(exports,ensure_ascii=False,indent=2),encoding='utf-8')
# Данные для прослеживаемости результата.
for src,name in [(DEFS,'new_program_stops.json'),(AUDIT,'review_audit_20261202_03.json'),(EXTRAGEO,'extra_geometries.json')]:shutil.copy2(src,OUT/'sources'/name)
shutil.copy2(SRC/'tables/Т2_Свидетельства_поправок.csv',OUT/'tables/Т2_Свидетельства_поправок.csv')
shutil.copy2(SRC/'gis/Kazan_NIR3_T1-T4_v2.qgz',OUT/'gis/Kazan_NIR3_T1-T4_v2.qgz')
for f in (SRC/'code').glob('*.py'):
 if f.name!='rebuild_tourism.py':shutil.copy2(f,OUT/'code'/f.name)
for name in ['Т4_Свидетельства_на_картах.csv','Т4_Сверка_диаграмм_и_карт.csv','Т4_Частоты_v1_v2.csv']:
 if (SRC/'tables'/name).exists():shutil.copy2(SRC/'tables'/name,OUT/'tables'/name)
shutil.copy2(Path(__file__),OUT/'code/rebuild_tourism.py')
print('FINISHED',len(exports),flush=True)
