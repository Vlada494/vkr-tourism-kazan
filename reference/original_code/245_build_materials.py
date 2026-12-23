from pathlib import Path
import json,sys,sqlite3,csv,math,hashlib,shutil,collections,html
C=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8')); R=Path(C['root']); E=Path(C['export']); Q=Path(C['qualified']); ED=E/'05_Редактируемые_материалы'; QA=R/'Проверка'; SHOW=R/'Показ'; SRC=R/'Исходники сборки'
sys.path.insert(0,C['runtime'])
import shapely,numpy as np
from shapely.geometry import shape,mapping,Point,Polygon,box
from shapely.ops import transform,unary_union
from pyproj import Transformer
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch,Patch
from matplotlib.path import Path as MP
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from PIL import Image,ImageCms
plt.rcParams.update({'font.family':'Arial','font.size':15,'svg.fonttype':'none','pdf.fonttype':42,'text.color':'#203d36'})
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvout(p,rows):
 rows=list(rows)
 with Path(p).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['status']);w.writeheader()
  for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict,set)) else v for k,v in r.items()})
def ro(p):
 c=sqlite3.connect('file:'+str(p)+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c
def gpkggeom(b):return shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])
def table(p,t):
 with ro(p) as c:return [dict(r) for r in c.execute('select * from '+t)]
D=json.loads((ED/'sources/diagnosis_20261210.js').read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'))
T=load(ED/'sources/tourism_20261207.json'); L=load(ED/'sources/residents_20261208.json'); S=load(ED/'sources/conditions_20261208.json'); X=load(ED/'sources/experience.json')
tm=Transformer.from_crs(4326,32639,always_xy=True).transform
def metric(g):return transform(tm,shape(g))
P={f['properties']['hex_id']:f['properties'] for f in D['hexes']['features']}; G={f['properties']['hex_id']:metric(f['geometry']) for f in D['hexes']['features']}; O=D['objects']; OG={i:metric(o['geometry']) for i,o in O.items() if o.get('geometry')}
parts=[(f['properties']['hex_id'],f['properties']['zone'],metric(f['geometry'])) for f in load(ED/'diagnosis_sectors.geojson')['features']]
Z={h:set() for h in P}
for h,z,g in parts:Z[h].add(z)
COL={'influence':'#397fbd','potential':'#56a783','local':'#c89736','conflict':'#a85640','restriction':'#85788f'}
LABEL=D['meta']['labels']; ORDER=list(COL)
CORE={h for h,p in P.items() if p['in_framework']}; TOUR={h for h,p in P.items() if p.get('status')=='tourism'}; CONN={h for h,p in P.items() if p.get('status')=='connector'}
FRAME=unary_union([G[h] for h in CORE]); COVER=unary_union(list(G.values()))
assert len(P)==925 and len(CORE)==352 and len(TOUR)==289 and len(CONN)==63
assert {z:sum(z in v for v in Z.values()) for z in ORDER}==dict(zip(ORDER,[325,174,240,56,15]))
def bounds(g,pad=.045):
 a,b,c,d=g.bounds;v=max(c-a,d-b)*pad;return [a-v,b-v,c+v,d+v]
EXT=bounds(COVER); CENTER=bounds(unary_union([OG[i] for i in ['baumana','blacklake','kremlin']]),.18)
def geomparts(g):
 if g.geom_type.startswith('Multi') or g.geom_type=='GeometryCollection':
  for x in g.geoms:yield from geomparts(x)
 else:yield g
def draw(ax,g,c='none',edge=None,lw=.4,z=3,alpha=1,ls='-'):
 for p in geomparts(g):
  if p.is_empty:continue
  if p.geom_type=='Polygon':
   vv=[];cc=[]
   for ring in [p.exterior,*p.interiors]:
    a=list(ring.coords);vv+=a;cc+=[MP.MOVETO]+[MP.LINETO]*(len(a)-2)+[MP.CLOSEPOLY]
   ax.add_patch(PathPatch(MP(vv,cc),facecolor=c,edgecolor=edge or c,lw=lw,zorder=z,alpha=alpha,linestyle=ls))
  elif p.geom_type in ['LineString','LinearRing']:
   a=np.array(p.coords);ax.plot(a[:,0],a[:,1],color=edge or c,lw=lw,zorder=z,alpha=alpha,ls=ls)
  elif p.geom_type=='Point':ax.scatter(p.x,p.y,c=edge or c,s=20,zorder=z)
FINAL=Q/'Карта/gis/Kazan_Tourism_Final.gpkg'
context={}
for t in ['osm_buildings','osm_green','osm_settlement','osm_streets','water']:
 context[t]=[(gpkggeom(r['geom']),r) for r in table(FINAL,t)]
roads=[(gpkggeom(r['geom']),r.get('name') or '') for r in table(Path(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg'),'roads_all')]
water=[metric(f['geometry']) for f in D['water']['features']]
def base(ax,ext=EXT,king=False):
 ax.set_xlim(ext[0],ext[2]);ax.set_ylim(ext[1],ext[3]);ax.set_aspect('equal');ax.axis('off');v=box(*ext);detail=ext[2]-ext[0]<6500
 if king:
  ww=kwater;rr=kroads
  for g,n in klandmarks:
   pt=g.representative_point()
   if v.covers(pt):ax.annotate(n,(pt.x,pt.y),xytext=(5,5),textcoords='offset points',fontsize=11,zorder=30,bbox=dict(facecolor='white',alpha=.85,edgecolor='none',pad=1))
 else:
  ww=water;rr=roads
  if detail:
   for t,c in [('osm_settlement','#f4f1eb'),('osm_green','#e3eddf'),('osm_buildings','#e0ded9')]:
    for g,p in context[t]:
     if g.intersects(v):draw(ax,g,c,lw=0,z=0)
 for g in ww:
  if g.intersects(v):draw(ax,g,'#cfE5ed',lw=0,z=1)
 seg=[]
 for g,n in rr:
  if g.intersects(v):
   for gg in geomparts(g):
    if gg.geom_type=='LineString':seg.append(np.array(gg.coords))
 ax.add_collection(LineCollection(seg,colors='#b5bdbb' if detail else '#c6cdca',linewidths=.45 if detail else .28,zorder=2))
 if not king:
  draw(ax,FRAME,'none','#164e36',1.25,z=10)
  for i,n in [('kremlin','Кремль'),('blacklake','Чёрное озеро'),('baumana','Баумана'),('uritsky','Парк Урицкого'),('chasha','Центр семьи «Казан»'),('allreligions','Храм всех религий')]:
   if i in OG:
    p=OG[i].representative_point()
    if v.covers(p):ax.annotate(n,(p.x,p.y),xytext=(5,5),textcoords='offset points',fontsize=12,color='#203d36',zorder=30,bbox=dict(facecolor='white',alpha=.78,edgecolor='none',pad=1))
  if detail:
   used=set()
   for g,n in rr:
    if n and n not in used and g.intersects(v) and g.length>200 and len(used)<13:
     p=g.interpolate(.5,normalized=True)
     if v.covers(p):ax.text(p.x,p.y,n,fontsize=8,color='#525c58',zorder=25,clip_on=True);used.add(n)
 span=ext[2]-ext[0];scale=1000 if span>7000 else 500 if span>2300 else 200
 x=ext[0]+span*.04;y=ext[1]+(ext[3]-ext[1])*.04
 ax.plot([x,x+scale],[y,y],color='#203d36',lw=2,zorder=50);ax.text(x,y+(ext[3]-ext[1])*.015,f'{scale} м',fontsize=12,zorder=51,bbox=dict(facecolor='white',edgecolor='none',alpha=.9))
 ax.text(.99,.015,'© OpenStreetMap contributors, ODbL',transform=ax.transAxes,ha='right',fontsize=8,zorder=60,bbox=dict(facecolor='white',edgecolor='none',alpha=.8))
def framekey():return Line2D([],[],color='#164e36',lw=2,label='Граница каркаса')
def pointkey(c,label,m='o'):return Line2D([],[],marker=m,color='none',markerfacecolor=c,markeredgecolor=c if m=='x' else 'white',markersize=9,label=label)
records=[]
icc=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
def sheet(code,title,painter,keys,ext=EXT,note='',king=False):
 fig=plt.figure(figsize=(16,9),dpi=240);fig.patch.set_facecolor('white')
 fig.text(.035,.956,title,fontsize=24,fontweight='bold',va='top')
 ax=fig.add_axes([.025,.16,.95,.735]);base(ax,ext,king);painter(ax)
 fig.legend(handles=keys,loc='lower center',bbox_to_anchor=(.5,.025),ncol=3,frameon=False,fontsize=12,columnspacing=1.8)
 dest=SHOW/'PNG'/f'{code}.png';fig.savefig(dest,dpi=240,facecolor='white');plt.close(fig)
 im=Image.open(dest);im.save(dest,icc_profile=icc,dpi=(240,240));assert im.size==(3840,2160)
 im.resize((1280,720),Image.Resampling.LANCZOS).save(QA/'Скриншоты'/f'{code}_1280.png')
 lf=plt.figure(figsize=(14,1.3));lf.legend(handles=keys,loc='center',ncol=3,frameon=False,fontsize=12);lf.savefig(SHOW/'Легенды'/f'{code}.svg',bbox_inches='tight');plt.close(lf)
 records.append(dict(code=code,title=title,file=str(dest.relative_to(SHOW)),note=note,extent=ext))
 print('MAP',code,flush=True)
def places(ax,ids,c,m='o'):
 for i in ids:
  if i not in OG:continue
  g=OG[i];p=g.representative_point();draw(ax,g,'none',c,1.3,z=7)
  ax.scatter(p.x,p.y,s=35,c=c,marker=m,edgecolor='white',linewidth=.5,zorder=8)
def cells(ax,ids,c):
 for h in ids:draw(ax,G[h],c,'white',.2,z=4,alpha=.72)
for k,lab,c,m in [('O','Официальные программы','#73558c','s'),('K','Коммерческие экскурсии','#b97827','^'),('U','Туристские отзывы','#397fbd','o')]:
 ids={i for i,o in O.items() if o.get(k)}
 for suffix,ext,scope in [('full',EXT,'Вся исследованная выборка'),('center',CENTER,'Кремль, Баумана и Чёрное озеро')]:
  sheet('05_'+k+'_'+suffix,lab,lambda ax,ids=ids,c=c,m=m:places(ax,ids,c,m),[pointkey(c,'Место, упомянутое в источнике',m),framekey()],ext,note=scope+'; геометрии именованных объектов, не траектории')
sheet('06_frame','Исходный каркас Казани: 289 + 63 ячейки',lambda ax:(cells(ax,TOUR,'#397fbd'),cells(ax,CONN,'#dfb65b')),[Patch(color='#397fbd',label='Туристские, 289'),Patch(color='#dfb65b',label='Связующие, 63'),framekey()])
for suffix,ext in [('full',EXT),('center',CENTER)]:
 sheet('07_experience_'+suffix,'Туристский опыт: частичная разметка отзывов',lambda ax:(places(ax,{e['place_id'] for e in X['evidence'] if e['polarity']=='positive'},'#56a783','o'),places(ax,{e['place_id'] for e in X['evidence'] if e['polarity']=='negative'},'#a85640','x')),[pointkey('#56a783','Положительная оценка','o'),pointkey('#a85640','Отрицательная оценка','x'),framekey()],ext,note='250 высказываний / 175 отзывов / 57 мест. Частичная автоматическая разметка, без независимой авторской проверки')
 for typ,lab,c,m in [('practice','Использование жителями','#c89736','o'),('value','Прямо названная ценность','#a578a6','s'),('protect','Просьба сохранить','#4b8e63','D'),('recommend','Рекомендации гостям','#397fbd','^')]:
  ids={i for i,o in O.items() if o['resident_v6'].get(typ+'_actors') or (typ=='recommend' and o.get('recommend_actors'))}
  sheet('07_'+typ+'_'+suffix,lab,lambda ax,ids=ids,c=c,m=m:places(ax,ids,c,m),[pointkey(c,lab,m),framekey()],ext,note='Методы и уникальные участники учитываются раздельно. Прямая ценность размечена неполно')
excluded={r['id'] for r in csv.DictReader((E/'06_Проверка/Исключённые_ресурсы.csv').open(encoding='utf-8-sig'))}
RG={}
for k in ['okn','forming','culture']:
 for f in S['layers'][k]['features']:
  rid=k+':'+str(f['properties'].get('source_fid'))
  if rid in D['resources'] and rid not in excluded:RG[rid]=metric(f['geometry'])
assert len(RG)==235
def resources(ax):
 for k,c,m in [('okn','#458a76','s'),('forming','#8c9c37','^'),('culture','#c58430','o')]:
  for rid,g in RG.items():
   if rid.startswith(k+':'):
    p=g.representative_point();ax.scatter(p.x,p.y,s=42,c=c,marker=m,edgecolor='white',linewidth=.5,zorder=9)
sheet('08_resources','Ресурсы территории: 235 проверенных геометрий',resources,[pointkey('#458a76','Культурное наследие','s'),pointkey('#8c9c37','Градоформирующие объекты','^'),pointkey('#c58430','Учреждения культуры','o'),framekey()],note='Пять записей исключены из показа из-за статуса существования / неустановленного наименования. Расчётные связи сюда не включены')
def barriers(ax):
 for f in S['layers']['barrier_lines']['features']:draw(ax,metric(f['geometry']),'none','#95624e',.7,8)
 cells(ax,{h for h,p in P.items() if p.get('network_break') is True},'#85788f')
sheet('08_restrictions_reserve','Резерв: физические условия и разрывы сети',barriers,[Line2D([],[],color='#95624e',label='Линейные препятствия из пространственного слоя'),Patch(color='#85788f',label='Путь в графе не найден'),framekey()],note='Разрыв графа не доказывает юридический запрет. Подтверждённый слой запретов конкретных действий не установлен')
def zones(ax,selection=None):
 for h,g in G.items():
  if not Z[h]:draw(ax,g,'#f1f1ef','#a5aaa7',.3,z=3)
 for h,z,g in parts:draw(ax,g,COL[z],'white',.15,z=5,alpha=.85)
 draw(ax,COVER.boundary,'none','#737b78',.75,z=11,ls='--');draw(ax,FRAME,'none','#164e36',1.3,z=12)
 if selection:draw(ax,G[selection],'none','#111111',2.6,z=20)
zonekeys=[Patch(color=COL[k],label=LABEL[k]+': '+str(sum(k in v for v in Z.values()))) for k in ORDER]+[framekey(),Line2D([],[],color='#737b78',ls='--',label='Пределы выборки'),Patch(facecolor='#f1f1ef',edgecolor='#a5aaa7',label='Признак не зарегистрирован')]
sheet('09_zones_full','Пять пересекающихся признаков: вся выборка',zones,zonekeys,note='925 ячеек: 352 внутри, 573 снаружи. Равные площади секторов означают принадлежность, не доли людей')
sheet('10_zones_center','Центральная часть на исходной сетке 250 м',zones,zonekeys,CENTER)
selected=min(O['baumana']['hexes'],key=lambda h:G[h].centroid.distance(OG['baumana'].centroid))
sheet('11_selected','Проверяемая ячейка у улицы Баумана',lambda ax:zones(ax,selected),[Patch(facecolor='none',edgecolor='#111111',label=selected),framekey()],bounds(G[selected].buffer(650)),note='Свидетельства об улице относятся к именованной линии. Точный участок затруднения прохода не установлен')
sheet('12_blacklake_reserve','Чёрное озеро: использование и история событий',lambda ax:(zones(ax),draw(ax,OG['blacklake'],'none','#111111',2,z=20)),[Line2D([],[],color='#111111',label='Контур парка'),framekey()],bounds(OG['blacklake'].buffer(350)),note='14 нынешних жителей называют использование. СМИ 19.09.2022: замечания к активной событийной программе. Туристская причина не установлена. Нужна проверка нынешних форматов')
# Kingisepp is a separate, local test.
K=load(ED/'sources/kingisepp_metrics.geojson');ktm=Transformer.from_crs(4326,32635,always_xy=True).transform
KG={f['properties']['hex_id']:transform(ktm,shape(f['geometry'])) for f in K['features']};KP={f['properties']['hex_id']:f['properties'] for f in K['features']}
klandmarks=[(transform(ktm,shape(f['geometry'])),{'R01':'Парк Романовка','R06':'Екатерининский собор','R09':'Ратуша'}[f['properties']['resource_id']]) for f in load(ED/'sources/kingisepp_resources.geojson')['features'] if f['properties']['resource_id'] in ['R01','R06','R09']]
kb=Path(r'C:\Users\Vlada\Documents\Codex\2026-12-10\google');kwater=[transform(ktm,shape(f['geometry'])) for f in load(kb/'outputs/Кингисепп_этапы_алгоритма_2026-12-11/gis/06_Известная_акватория.geojson')['features']];kroads=[(transform(ktm,shape(f['geometry'])), '') for f in load(kb/'work/kingisepp_v8/roads.geojson')['features']]
kframe=unary_union([KG[h] for h,p in KP.items() if p['included']]);kext=bounds(unary_union([KG[h] for h,p in KP.items() if p['included'] or p['O'] or p['K'] or p['U']]),.08)
for k,lab,c in [('O','Официальные программы','#73558c'),('K','Коммерческие экскурсии','#b97827'),('U','Отзывы','#397fbd')]:
 def painter(ax,k=k,c=c):
  for h,p in KP.items():
   if p[k]:draw(ax,KG[h],c,'white',.35,z=5,alpha=.75)
  draw(ax,kframe,'none','#164e36',1.3,z=10)
 sheet('13_Kingisepp_'+k,'Кингисепп: '+lab,painter,[Patch(color=c,label='Хотя бы одно упоминание'),framekey()],kext,king=True,note='Сопоставимый охват. Переходы по списку мест не построены')
def kpaint(ax):
 for h,p in KP.items():
  if p['included']:draw(ax,KG[h],'#dfb65b' if p['connector'] else '#397fbd','white',.3,z=5)
  elif p['official_only']:draw(ax,KG[h],'none','#73558c',.9,z=6)
 draw(ax,kframe,'none','#164e36',1.3,z=10)
sheet('14_Kingisepp_frame','Кингисепп: исходные и связующие ячейки',kpaint,[Patch(color='#397fbd',label='Туристские ячейки'),Patch(color='#dfb65b',label='Связующие ячейки'),Patch(facecolor='none',edgecolor='#73558c',label='Только официальное предложение вне границы'),framekey()],kext,king=True)
dump(SRC/'map_records.json',records);dump(SRC/'selection.json',dict(hex_id=selected,place_id='baumana'))
# ID and geometry checks, independently computed.
checks=[]
for h,p in P.items():
 area=sum(g.area for hh,z,g in parts if hh==h);expected=G[h].area if Z[h] else 0
 assert abs(area-expected)<.03,(h,area,expected)
 if Z[h]:
  for hh,z,g in parts:
   if hh==h:assert abs(g.area-G[h].area/len(Z[h]))<.03
 for i in p['object_ids']:assert i in O and h in O[i]['hexes'],(h,i)
 checks.append(dict(hex_id=h,in_framework=h in CORE,role=p.get('status','не задана'),zone_types=sorted(Z[h]),object_ids=p['object_ids'],resource_ids=p['resource_ids'],area_m2=round(G[h].area,4)))
csvout(QA/'Состав_каждой_ячейки.csv',checks)
summary={k:sum(k in v for v in Z.values()) for k in ORDER};summary.update(sample=len(P),inside=len(CORE),outside=len(P)-len(CORE),tourism=len(TOUR),connector=len(CONN),influence_inside=sum('influence'in Z[h] for h in CORE),influence_connector=sum('influence'in Z[h] for h in CONN),overlap_inside=sum({'influence','local'}<=Z[h] for h in CORE),overlap_outside=sum({'influence','local'}<=Z[h] for h in set(P)-CORE),empty=sum(not z for z in Z.values()),selected=selected)
dump(QA/'Контрольные_числа.json',summary)
shutil.copy2(E/'06_Проверка/Исключённые_ресурсы.csv',QA/'Ресурсы_235_из_240.csv')
# Build a minimal allow-listed public dataset. Private text, actors, review IDs and source paths never enter it.
pubobjects={};cross=[];evcounter=0
kindlabels={'practice':'Использование места','burden':'Восприятие избытка людей','interference':'Указана помеха','visitor_interference':'Указана помеха при посещении','value':'Прямо названная ценность','protect':'Просьба сохранить','recommend':'Рекомендация гостям'}
strict_places=set(load(E/'06_Проверка/conflict_decisions.json')['strict_places'])
for i,o in O.items():
 v=o['resident_v6'];evidence=[]
 for e in v['evidence']:
  if e.get('kind') not in kindlabels:continue
  evcounter+=1;eid=f'СВ-{evcounter:05d}'
  evidence.append(dict(id=eid,group='Ответы жителей' if e.get('source') in ['survey','interview','map'] else 'Туристские отзывы',kind=e.get('kind'),keywords=kindlabels[e['kind']],source={'survey':'Анкета','interview':'Интервью','map':'Ментальная карта','review':'Отзыв'}.get(e.get('source'),'Разметка исходного корпуса'),date='Выгрузка 08.12.2026; дата события не установлена',text='Пересказ кода: '+kindlabels[e['kind']]+'. Полный текст и ключ записи сохранены приватно.'))
  cross.append(dict(public_id=eid,place_id=i,original=e))
 for e in v.get('new_conflicts',[]):
  evcounter+=1;eid=f'СВ-{evcounter:05d}'
  evidence.append(dict(id=eid,group='Уточняющие публикации',kind='media',keywords=e.get('mechanism','Помеха'),source=D['media_sources'].get(e.get('actor'),{}).get('publisher','СМИ'),date=e.get('date','не установлена'),text='Пересказ: '+e.get('mechanism','Описано противоречие')+'. '+e.get('temporal','Актуальность требует проверки'),url=e.get('url'),tourism_link=e.get('tourism_link')))
  cross.append(dict(public_id=eid,place_id=i,original=e))
 for e in X['evidence']:
  if e.get('place_id')!=i:continue
  evcounter+=1;eid=f'СВ-{evcounter:05d}'
  evidence.append(dict(id=eid,group='Туристские отзывы',kind='experience',keywords=e.get('aspect_label',e.get('aspect',''))+' / '+e['polarity'],source='Частичная аспектная разметка отзывов',date='Дата публикации не установлена',text='Пересказ разметки: '+e.get('aspect_label',e.get('aspect',''))+'. Полярность: '+e['polarity']+'. Независимая авторская проверка не выполнена.'))
  cross.append(dict(public_id=eid,place_id=i,original=e))
 # Explicit source records for tourism presence, omitting public reviewer identity.
 for k in ['O','K','U']:
  for rid in o.get(k,[]):
   evcounter+=1;eid=f'СВ-{evcounter:05d}';r=T['reviews'].get(rid,{}) if k=='U' else T['programs'].get(rid,{})
   evidence.append(dict(id=eid,group='Туристские отзывы' if k=='U' else 'Туристское предложение',kind=k,keywords='Упоминание места',source=r.get('site') or {'O':'Официальная программа','K':'Коммерческая экскурсия','U':'Реестр отзывов'}[k],date='Снимок туристской базы 07.12.2026; дата публикации не установлена',text='Зарегистрировано упоминание именованного объекта. Оно не подтверждает посещение каждой части его геометрии.'))
   cross.append(dict(public_id=eid,place_id=i,original_source=rid,source=k))
 pubobjects[i]=dict(name=o['name'],precision=o.get('precision','не установлена'),hex_count=len(o['hexes']),tourism={k:len(o.get(k,[])) for k in ['O','K','U']},types=dict(influence=any(o.get(k) for k in ['O','K','U']),local=bool(o['types_v6']['local']),conflict=i in strict_places),counts={k:len(set(v.get(k+'_actors',[]))) for k in ['practice','value','protect','interference']},evidence=evidence)
 if i=='baumana':pubobjects[i]['special']='40 из 67 воспринимают избыток людей. Группа из 11 входит в эти 40. Два ответа прямо описывают затруднение прохода. Это сведения об улице, точный отрезок не установлен.'
 if i=='blacklake':pubobjects[i]['special']='14 нынешних жителей называют использование парка. Публикация 19.09.2022 касается активной событийной программы и смены форматов. Туристская причина не установлена.'
def coords(g):return [[round(x,2),round(-y,2)] for x,y in g.exterior.coords]
def path(g):
 a=[]
 for p in geomparts(g):
  if p.geom_type=='Polygon':
   for ring in [p.exterior,*p.interiors]:a.append('M'+'L'.join(f'{x:.2f},{-y:.2f}' for x,y in ring.coords)+'Z')
  elif p.geom_type=='LineString':a.append('M'+'L'.join(f'{x:.2f},{-y:.2f}' for x,y in p.coords))
 return ''.join(a)
cellpub=[]
for h,p in P.items():
 reasons=[]
 if 'potential'in Z[h]:
  if h in CONN:reasons.append('Потенциал: исходная расчётная связующая ячейка')
  else:reasons.append('Потенциал: сохранённая роль внешнего ресурса или рассчитанной связи. Фактический доступ и совместимость требуют проверки')
 if 'restriction'in Z[h]:reasons+=p.get('restriction_basis',[]) or ['Ограничение по воде или разрыву используемого графа']
 cellpub.append(dict(id=h,inside=h in CORE,role=p.get('status','внешняя ячейка'),zones=[z for z in ORDER if z in Z[h]],path=path(G[h]),center=[G[h].centroid.x,-G[h].centroid.y],objects=p['object_ids'],resources=[dict(name=D['resources'][rid]['name'],type=D['resources'][rid]['type'],source=D['resources'][rid].get('source',''),record=D['resources'][rid].get('record','')) for rid in p['resource_ids'] if rid in D['resources']],spatial=dict(water_pct=p.get('water_pct'),network_break=p.get('network_break'),frame_min=p.get('frame_min')),reasons=reasons,sectors=[dict(zone=z,path=path(g)) for hh,z,g in parts if hh==h]))
public=dict(cells=cellpub,objects=pubobjects,colors=COL,labels=LABEL,selected=selected,extent=[EXT[0],-EXT[3],EXT[2]-EXT[0],EXT[3]-EXT[1]],center=[CENTER[0],-CENTER[3],CENTER[2]-CENTER[0],CENTER[3]-CENTER[1]],boundary=path(FRAME),coverage=path(COVER),water=''.join(path(g.simplify(2)) for g in water),roads=''.join(path(g.simplify(2)) for g,n in roads if g.intersects(box(*EXT))))
dump(SRC/'public_data.json',public);dump(SRC/'Приватные данные/Таблица_соответствий_свидетельств.json',cross)
print('COMPLETE',summary,flush=True)
