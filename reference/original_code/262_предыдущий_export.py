from pathlib import Path
import sys,os,json,csv,math,sqlite3,collections,itertools,hashlib,shutil,textwrap,zipfile,platform
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'05_Редактируемые_материалы/runtime'))
import numpy as np
import shapely
from shapely.geometry import shape,mapping,Polygon,Point,box
from shapely.ops import transform,unary_union
from pyproj import Transformer
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch,Patch,Rectangle,Wedge
from matplotlib.path import Path as MPath
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
import matplotlib.patheffects as pe
from PIL import Image,ImageCms
import fitz
from docx import Document
from docx.shared import Mm,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
B=Path(r'C:\Users\Vlada\Documents\Codex')
NAMES=['00_Открыть_сначала','01_Word','02_Печать','03_Приложения','04_Презентация','05_Редактируемые_материалы','06_Проверка','07_На_проверку']
for n in NAMES:(ROOT/n).mkdir(exist_ok=True,parents=True)
ED=ROOT/NAMES[5];QA=ROOT/NAMES[6];SRC=ED/'sources';SRC.mkdir(exist_ok=True)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def loadjs(p):return json.loads(Path(p).read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'))
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvout(p,rows,fields=None):
 rows=list(rows);fields=fields or (list(rows[0])if rows else ['status'])
 with Path(p).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for row in rows:w.writerow({k:json.dumps(row.get(k),ensure_ascii=False)if isinstance(row.get(k),(list,dict))else row.get(k)for k in fields})
manifest=[]
def source(p,name,date,purpose,scope,unit,criterion):
 dest=SRC/name
 if not dest.exists():shutil.copy2(p,dest)
 manifest.append(dict(source=name,purpose=purpose,relative_path=str(dest.relative_to(ROOT)),data_date=date,scope=scope,unit=unit,version_choice=criterion,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),original_path=str(p)))
 return dest
D=loadjs(source(B/'2026-12-08/new-chat/outputs/Казань_зоны_после_проверки/data.js','diagnosis_20261210.js','10.12.2026','Диагностика, исходные ячейки и свидетельства','Казань: исходный каркас и внешняя выборка','ячейка / место / свидетельство','Дата из meta.date; итоговая редакция после проверки опроса и СМИ'))
T=load(source(B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/data.json','tourism_20261207.json','07.12.2026','Три туристских корпуса','Казань','программа / отзыв / объект','meta.data_date; исходная туристская версия, включённая в расчёт 10.12'))
L=load(source(B/'2026-12-08/files-mentioned-by-the-user-2026/outputs/Карта_локального_слоя_Казани_зоны_2026-12-08/data.json','residents_20261208.json','08.12.2026','Разметка вопросов анкеты и методов','Казань','запись анкеты / свидетельство / место','78 записей по 24 вопросам; исходная редакция с дополнением'))
S=load(source(B/'2026-12-08/ner-3/outputs/Пространственные_условия_Казани_2026-12-08/Карта/spatial-data.json','conditions_20261208.json','08.12.2026','Геометрии ресурсов и пространственных условий','Каркас и полоса 500 м; ресурсы из реестров','объект реестра','meta.date; OSM 03.11.2026'))
E=load(source(B/'2026-12-05/new-chat-3/sites/kazan-tourism/dist/experience-data.json','experience.json','дата выгрузки не установлена','Частичная аспектная разметка','570 отзывов; 250 высказываний','высказывание / отзыв / место','meta: 250 / 175 / 57, дата из имени каталога не назначается'))
TASK=load(source(B/'2026-12-10/new-chat/outputs/Карта_задач_развития_каркаса_2026-12-11/Гексагоны_с_задачами.geojson','tasks_20261211.geojson','11.12.2026 (имя редакции)','Существующая карта задач','Казань','ячейка / задача','Отдельная иллюстрация применения; не изменяет диагноз'))
for name in ['diagnose_framework.py','rezone_residents.py','connectivity.py','build_v4.py']:
 source(B/'2026-12-08/new-chat/work'/name,'original_'+name,'дата файла; правила проверены по коду','Восстановление реализации','Казань','правило расчёта','Код, на который ссылается редакция 10.12')
for name in ['build_and_boundary.py','and_walk15_map.py']:
 source(B/'2026-12-05/new-chat-3/work'/name,'original_'+name,'07.12.2026 (расчёт)','Правило исходного каркаса','Казань','ячейка / сетевой путь','Подтверждена связь с туристской версией 07.12')
source(Path(r'C:\Users\Vlada\.codex\attachments\2b2fb3e0-4ffe-4498-aa44-333bc4594ed7\Вставленный текст.txt'),'assignment.txt','11.12.2026','Спецификация экспорта','Все листы','требование','Получено в текущем чате')
plt.rcParams.update({'font.family':'Arial','font.size':9,'text.color':'#263D43','axes.titleweight':'bold','pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
COL={'influence':'#72B7E5','potential':'#6BCDB0','local':'#F2C45E','conflict':'#F39A91','restriction':'#B3A5DE'}
THEME_OPACITY=.62
LABEL={'influence':'Туристское использование и восприятие','potential':'Зона потенциала','local':'Значимые места горожан','conflict':'Конфликты и помехи','restriction':'Зона ограничений'}
tm=Transformer.from_crs(4326,32639,always_xy=True).transform
ll=Transformer.from_crs(32639,4326,always_xy=True).transform
def metric(g):return transform(tm,shape(g))
F=D['hexes']['features'];P={f['properties']['hex_id']:f['properties']for f in F};G={f['properties']['hex_id']:metric(f['geometry'])for f in F}
assert len(F)==len(P)==925
core={h for h,p in P.items()if p['in_framework']};outer=set(P)-core
tour={h for h,p in P.items()if p.get('status')=='tourism'};connect={h for h,p in P.items()if p.get('status')=='connector'}
assert len(core)==352 and len(tour)==289 and len(connect)==63 and tour|connect==core
FRAME=unary_union([G[h]for h in core]);BOUND=unary_union([metric(f['geometry'])for f in D['boundary']['features']])
coverage=unary_union(list(G.values()))
OB=D['objects'];OG={i:metric(o['geometry'])for i,o in OB.items()if o.get('geometry')}
ALIASES={'KZN_OFF_0d455f7e5ffd':'oldbeliever','KZN_OFF_1438b06e7c93':'opera','KZN_OFF_1bf81adec018':'circus','KZN_OFF_246ed889b4cf':'tukay_museum','KZN_OFF_37451f5c0cf0':'paraskeva','KZN_OFF_4e7a1b0cb279':'sandetsky','KZN_OFF_641b987b9feb':'chakchak'}
for a,b in ALIASES.items():assert OG[a].equals(OG[b])
canon={i:ALIASES.get(i,i)for i in OB}
BUCKET=collections.defaultdict(list)
for i in OB:BUCKET[canon[i]].append(i)
def has(i,k):return any(OB[j].get(k)for j in BUCKET[i])
def residents(i,key):return set().union(*(set(OB[j]['resident_v6'].get(key,[]))for j in BUCKET[i]))
def evidence(i):return [e for j in BUCKET[i]for e in OB[j]['resident_v6']['evidence']]
USE={i for i in BUCKET if residents(i,'practice_actors')}
VALUE={i for i in BUCKET if residents(i,'value_actors')}
PROTECT={i for i in BUCKET if residents(i,'protect_actors')}
LOCAL={i for i in BUCKET if any(OB[j]['types_v6']['local']for j in BUCKET[i])}
TOUR={i for i in BUCKET if any(has(i,k)for k in ['O','K','U'])}
OVERLAP=LOCAL&TOUR
overhex={h for h,p in P.items()if {'influence','local'}<=set(p['zone_types'])}
# Строгий вариант: только механизм помехи или документированное противоречие.
# Ощущение многолюдности без последствия не достаточно. Точность места не повышается.
original_conf={i for i,o in OB.items()if o['types_v6']['conflict']}
strict_ids=set();disputed=[];review_rows=[]
concrete_words=['сложно ходить','тяжело передвигаться','не протолкнуться','очеред','гряз','шум','громк','духот','хлорк']
for i,o in OB.items():
 v=o['resident_v6'];basis=[]
 for e in v['evidence']:
  if e.get('kind')in ['interference','visitor_interference']:
   concrete=any(w in e.get('quote','').lower()for w in concrete_words)
   if concrete:basis.append('Конкретная помеха: '+e['kind'])
   review_rows.append(dict(place_id=i,source=e.get('source'),record_id=e.get('actor'),decision='конкретная помеха'if concrete else'только многолюдность / избегание; исключено',precision=o.get('precision'),tourism_link='по ответу; отдельно не доказана',source_date='08.12.2026'if e.get('source')=='survey'else'дата отзыва не установлена'))
 for e in v.get('new_conflicts',[]):
  if i=='moscow_market':
   disputed.append(dict(place=i,reason='Опасения реновации; конкретное последствие не установлено. Исключено из строгого варианта.'));continue
  if i=='kirov_dam':
   disputed.append(dict(place=i,reason='Публикация о дамбе не подтверждает соответствие анкеты о Кировской набережной; связь анкеты исключена. Публикация сохранена самостоятельно.'))
  basis.append(e.get('mechanism',''))
  review_rows.append(dict(place_id=i,source=e.get('source'),record_id=e.get('actor'),decision='конкретная помеха / документированное противоречие',precision=o.get('precision'),tourism_link=e.get('tourism_link'),source_date=e.get('date','08.12.2026; дата события не указана')))
 if basis:strict_ids.add(i)
 elif i in original_conf:disputed.append(dict(place=i,reason='В исходном критерии достаточно многолюдности без указанной помехи. В строгий вариант не включено.'))
strict_hex={h for h,p in P.items()if any(i in strict_ids for i in p.get('object_ids',[]))}
Z0={h:set(p['zone_types'])for h,p in P.items()};Z={h:((z-{'conflict'})|({'conflict'}if h in strict_hex else set()))for h,z in Z0.items()}
dump(QA/'conflict_decisions.json',dict(strict_places=sorted(strict_ids),excluded_or_ambiguous=disputed))
csvout(QA/'Проверка_свидетельств_помех.csv',review_rows)
csvout(QA/'Спорные_записи.csv',disputed)
# Все обзорные карты используют одно окно по исходной выборке и нанесённым местам.
extentgeom=unary_union([coverage]+list(OG.values()))
def padbounds(g,f=.035):
 x0,y0,x1,y1=g.bounds;d=max(x1-x0,y1-y0)*f;return[x0-d,y0-d,x1+d,y1+d]
EXT=padbounds(extentgeom)
CENTER=padbounds(unary_union([OG[i]for i in ['kremlin','baumana','blacklake']]),.12)
cx=(CENTER[0]+CENTER[2])/2;cy=(CENTER[1]+CENTER[3])/2;hh=(CENTER[3]-CENTER[1])/2
CENTER=[cx-hh*2.15,cy-hh,cx+hh*2.15,cy+hh]
BAUM=padbounds(OG['baumana'],.16)
dump(ED/'palette_extents.json',dict(colors=COL,labels=LABEL,theme_opacity=THEME_OPACITY,transparency_percent=38,style_revision='Пастельная палитра и прозрачность по уточнению пользователя 11.12.2026',crs='EPSG:32639',overview=EXT,center=CENTER,baumana=BAUM,sector_rule='Исходная репродукция: сохранённые zone_parts; начало с востока против часовой стрелки. Строгая редакция: тот же порядок зон и равные площади.'))
WATER=[metric(f['geometry'])for f in D['water']['features']]
def gpkggeom(b):return shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])
netpath=Path(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
db=sqlite3.connect(netpath);roads=[];roadnames=[];overviewroads=[]
for geom,name,kind in db.execute('select geom,name,kind from roads_all'):
 g=gpkggeom(geom)
 if g.intersects(box(*EXT)):
  roads.append(g)
  if kind in ['residential','tertiary','secondary','primary','unclassified','primary_link','trunk','secondary_link','tertiary_link','pedestrian','trunk_link']:overviewroads.append(g.simplify(1))
  if name:roadnames.append((g,name))
db.close()
roadtree=shapely.STRtree(roads);overviewtree=shapely.STRtree(overviewroads)
dump(ED/'roads_context.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',geometry=mapping(transform(ll,g)),properties={})for g in roads]))
manifest.append(dict(source='roads_context.geojson',purpose='Светлая уличная основа',relative_path=str((ED/'roads_context.geojson').relative_to(ROOT)),data_date='03.11.2026 (снимок OSM)',scope='Общий охват Казани',unit='линия дороги',version_choice='Локальный Kazan_Transport.gpkg, EPSG:32639; без сетевых запросов',sha256=hashlib.sha256((ED/'roads_context.geojson').read_bytes()).hexdigest(),original_path=str(netpath)))
print('AUDIT',dict(cells=len(P),core=len(core),outer=len(outer),overhex=len(overhex),overplaces=len(OVERLAP),strict_places=len(strict_ids),strict_cells=len(strict_hex),bounds=EXT,road_count=len(roads)),flush=True)
def geometries(g):
 if g.geom_type.startswith('Multi')or g.geom_type=='GeometryCollection':
  for p in g.geoms:yield from geometries(p)
 else:yield g
def draw(ax,g,color='none',edge=None,lw=.4,z=3,ls='-',hatch=None):
 if g.is_empty:return
 for p in geometries(g):
  if p.geom_type=='Polygon':
   verts=[];codes=[]
   for ring in [p.exterior]+list(p.interiors):
    a=np.asarray(ring.coords);verts.extend(a);codes.extend([MPath.MOVETO]+[MPath.LINETO]*(len(a)-2)+[MPath.CLOSEPOLY])
   ax.add_patch(PathPatch(MPath(verts,codes),facecolor=color,edgecolor=edge or color,lw=lw,zorder=z,linestyle=ls,hatch=hatch,alpha=THEME_OPACITY if z in [2,3]and color!='none'else 1))
  elif p.geom_type in ['LineString','LinearRing']:
   a=np.asarray(p.coords);ax.plot(a[:,0],a[:,1],color=edge or color,lw=lw,zorder=z,ls=ls)
  elif p.geom_type=='Point':ax.plot(p.x,p.y,'o',color=edge or color,ms=2.8,zorder=z)
def label(ax,g,text,offset=(4,4),size=9):
 p=g.representative_point();ex=ax.get_xlim();ey=ax.get_ylim()
 if ex[0]<=p.x<=ex[1]and ey[0]<=p.y<=ey[1]:
  right=p.x>ex[0]+.60*(ex[1]-ex[0])
  ax.annotate(text,(p.x,p.y),xytext=(-4,offset[1])if right else offset,textcoords='offset points',ha='right'if right else'left',fontsize=size,zorder=20,path_effects=[pe.withStroke(linewidth=1.6,foreground='white')],clip_on=True)
LANDMARKS={'kremlin':'Казанский Кремль','kaban':'Нижний Кабан','chasha':'Центр семьи «Казан»','uritsky':'Парк Урицкого','gorkomet':'Горкинско-Ометьевский лес','allreligions':'Храм всех религий'}
def base(ax,ext=EXT,frame=True,coverage_line=False,labels=True):
 ax.set_xlim(ext[0],ext[2]);ax.set_ylim(ext[1],ext[3]);ax.set_aspect('equal',adjustable='box');ax.axis('off');v=box(*ext)
 for g in WATER:
  if g.intersects(v):draw(ax,g,'#E6EFF3',lw=0,z=0)
 segments=[]
 rr,rt=(overviewroads,overviewtree)if ext[2]-ext[0]>7000 else(roads,roadtree)
 for idx in rt.query(v):
  g=rr[int(idx)]
  for p in geometries(g):
   if p.geom_type=='LineString':segments.append(np.asarray(p.coords)[:,:2])
 ax.add_collection(LineCollection(segments,colors='#AABFC9',linewidths=.38,zorder=1))
 if coverage_line:draw(ax,coverage,'none','#A9AEB4',.5,2,':')
 if frame:draw(ax,FRAME,'none','#4D9C8C',.65,8)
 if labels:
  for i,s in LANDMARKS.items():
   if i in OG:label(ax,OG[i],s,size=8)
 # Сверху север; метрическая линейка привязана к координатам UTM.
 ax.annotate('С',xy=(.94,.97),xytext=(.94,.85),xycoords='axes fraction',textcoords='axes fraction',ha='center',fontsize=10,arrowprops=dict(arrowstyle='-|>',lw=.8,color='#263D43'),zorder=30)
 width=ext[2]-ext[0];target=width*.19
 unit=10**math.floor(math.log10(target));length=max(v*unit for v in [1,2,5,10]if v*unit<=target)
 x=ext[0]+width*.045;y=ext[1]+(ext[3]-ext[1])*.05
 ax.plot([x,x+length],[y,y],color='#263D43',lw=1.25,zorder=30)
 for frac in [0,.5,1]:
  xx=x+length*frac;ax.plot([xx,xx],[y,y+(ext[3]-ext[1])*.012],color='#263D43',lw=.8,zorder=30)
  if frac==.5 and length<1000:continue
  val=length*frac/1000 if length>=1000 else length*frac
  txt=f'{val:g}'.replace('.',',')+(' км'if length>=1000 else' м')if frac==1 else f'{val:g}'.replace('.',',')
  ax.annotate(txt,(xx,y),xytext=(0,-11),textcoords='offset points',ha='center',fontsize=8,zorder=31,bbox=dict(facecolor='white',edgecolor='none',pad=.3))
def cells(ax,ids,color,hatch=None):
 for h in ids:draw(ax,G[h],color,'white',.12,3,hatch=hatch)
def objects(ax,ids,color=COL['local'],marker='o',ms=10):
 for i in sorted(ids):
  if i not in OG:continue
  p=OG[i].representative_point();ax.scatter([p.x],[p.y],s=ms,c=color,marker=marker,edgecolor='white',linewidth=.25,zorder=10)
def pointkey(color,text,marker='o'):return Line2D([],[],marker=marker,markersize=5,color='none',markerfacecolor=color,markeredgecolor='white',label=text)
FRAMEKEY=Patch(facecolor='none',edgecolor='#4D9C8C',lw=.8,label='Граница исходного каркаса')
COVKEY=Line2D([],[],color='#A9AEB4',ls=':',label='Охват расчёта')
def legend(fig,handles,ncol=1,y=.075,fontsize=9):
 for handle in handles:
  if isinstance(handle,Patch)and handle.get_facecolor()[-1]>0:handle.set_alpha(THEME_OPACITY)
 fig.legend(handles=handles,loc='lower left',bbox_to_anchor=(.045,y),frameon=False,ncol=ncol,fontsize=fontsize,handlelength=1.8,labelspacing=.55,columnspacing=1.2)
def footer(fig,note=''):
 if note:fig.text(.05,.047,note,fontsize=8,va='bottom')
 fig.text(.05,.018,'© OpenStreetMap contributors · openstreetmap.org/copyright',fontsize=7.5,color='#596B70')
records=[]
def makefig(n=1,orientation='vertical'):
 if n==1:
  fig=plt.figure(figsize=(160/25.4,158/25.4));axs=[fig.add_axes([.04,.22,.92,.75])]
 elif orientation=='grid':
  fig=plt.figure(figsize=(160/25.4,185/25.4));axs=[fig.add_axes(r)for r in [[.025,.58,.46,.36],[.515,.58,.46,.36],[.025,.21,.46,.36],[.515,.21,.46,.36]]]
 else:
  fig=plt.figure(figsize=(160/25.4,205/25.4));axs=[fig.add_axes([.04,.62,.92,.32]),fig.add_axes([.04,.24,.92,.32])]
 return fig,axs
def savefig(fig,code,title,para,note='',source_note='',status='Проверен',main=False):
 folder=ROOT/('01_Word'if main else'03_Приложения');stem=folder/code
 fig.savefig(str(stem)+'.png',dpi=600,metadata={'Software':'Воспроизводимый картографический экспорт'})
 fig.savefig(str(stem)+'.pdf',metadata={'Author':'','Creator':'Картографический экспорт','Title':title})
 fig.savefig(str(stem)+'.svg',metadata={'Creator':'Картографический экспорт','Date':None})
 # Явный sRGB профиль, без произвольного изменения размера.
 im=Image.open(str(stem)+'.png');im.save(str(stem)+'.png',icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes(),dpi=(600,600))
 # Снимок для проверки и экранный вариант являются отдельными производными.
 fig.savefig(QA/(code+'_review.png'),dpi=120)
 if main:
  pres=ROOT/'04_Презентация'/code;oldsize=fig.get_size_inches().copy();fig.set_size_inches(16,9)
  texts=fig.findobj(match=matplotlib.text.Text);sizes=[t.get_fontsize()for t in texts]
  for t,s in zip(texts,sizes):t.set_fontsize(s*2)
  fig.savefig(str(pres)+'_16x9.png',dpi=200);fig.set_size_inches(oldsize)
  for t,s in zip(texts,sizes):t.set_fontsize(s)
 print('EXPORTED',code,flush=True)
 records.append(dict(code=code,title=title,paragraph=para,status=status,png=str((stem.with_suffix('.png')).relative_to(ROOT)),pdf=str(stem.with_suffix('.pdf').relative_to(ROOT)),caption=note,source=source_note or'Авторская обработка согласованной базы Казани; редакция 10.12.2026; анкета 08.12.2026; OSM 03.11.2026.',main=main))
 plt.close(fig)
 return records[-1]
def single(code,title,para,painter,handles,note='',ext=EXT,main=False,labels=True,source_note='',status='Проверен'):
 fig,axs=makefig();ax=axs[0]
 if len(handles)>5:ax.set_position([.04,.34,.92,.63])
 base(ax,ext,labels=labels);painter(ax);legend(fig,handles,y=.08);footer(fig)
 return savefig(fig,code,title,para,note,source_note,status,main)
# Приоритетный выпуск: R02, R03, R05, R06.
R02=single('R02_Kazan_frame','Структура и границы исходного туристского каркаса Казани','2.1',lambda ax:(cells(ax,tour,'#83BBD0'),cells(ax,connect,'#BDE4D9')),[Patch(color='#83BBD0',label='Туристские ячейки'),Patch(color='#BDE4D9',label='Связующие ячейки'),FRAMEKEY],f'289 туристских и 63 связующие ячейки; 352 уникальных ID. Отдельные фрагменты и внутренние пустоты сохранены. Связи расчётные, не наблюдаемые маршруты.',main=True)
fig,axs=makefig(2)
for ax,title,ids,marker in zip(axs,['а  Документированное использование','б  Прямо выраженная ценность'],[USE,VALUE],['o','D']):
 base(ax);objects(ax,ids,COL['local'],marker);objects(ax,USE&VALUE,'#E5A93D','*',22);ax.set_title(title,fontsize=10,loc='left')
legend(fig,[pointkey(COL['local'],'Использование','o'),pointkey(COL['local'],'Прямая ценность','D'),pointkey('#E5A93D','Оба основания','*'),FRAMEKEY],ncol=2,y=.065);footer(fig)
R03=savefig(fig,'R03_Kazan_residents','Повседневное использование и ценность городских пространств для жителей Казани','2.2',f'Использование: {len(USE)} мест; прямая ценность: {len(VALUE)}; оба основания: {len(USE&VALUE)}. Знаки представляют именованные объекты, не точное положение участника. Просьба сохранить вынесена отдельно. Материалы интервью и карт не суммируются с анкетами как независимые голоса.',main=True)
for code,ids,m,title in [('R03_a',USE,'o','Документированное использование'),('R03_b',VALUE,'D','Прямо выраженная ценность')]:single(code,title,'2.2',lambda ax,ids=ids,m=m:objects(ax,ids,marker=m),[pointkey(COL['local'],title,m),FRAMEKEY],source_note='Анкета жителей Казани 08.12.2026; кодированные первичные свидетельства.')
# Равные площади секторов: точная репродукция либо переразбиение при уточнении.
sector_errors=[];parts_original={};parts_strict={}
def equalparts(g,zones):
 if not zones:return []
 if len(zones)==1:return[(zones[0],g)]
 x,y=g.centroid.coords[0];R=2000
 def wedge(a,b):
  ang=np.linspace(a,b,max(3,int((b-a)/2)+1));return g.intersection(Polygon([(x,y)]+[(x+R*math.cos(t),y+R*math.sin(t))for t in ang]+[(x,y)]))
 cuts=[0.]
 for n in range(1,len(zones)):
  lo,hi=cuts[-1],2*math.pi
  for _ in range(40):
   mid=(lo+hi)/2
   if wedge(0,mid).area<g.area*n/len(zones):lo=mid
   else:hi=mid
  cuts.append((lo+hi)/2)
 cuts.append(2*math.pi)
 return[(z,wedge(cuts[j],cuts[j+1]))for j,z in enumerate(zones)]
for h,p in P.items():
 old=[(s['zone'],metric(s['geometry']))for s in p['zone_parts']]
 parts_original[h]=old
 for z,g in old:
  if old:sector_errors.append(abs(g.area/G[h].area-1/len(old)))
 parts_strict[h]=old if Z[h]==Z0[h]else equalparts(G[h],[z for z in COL if z in Z[h]])
def sectors(ax,parts=parts_strict,ext=EXT):
 window=box(*ext)
 for h,pp in parts.items():
  if not G[h].intersects(window):continue
  if not pp:draw(ax,G[h],'#F4F4F4','#C4C8CC',.15,2,hatch='..')
  for z,g in pp:draw(ax,g,COL[z],'white',.1,3)
def diagnosis(code,parts,caption,main=False,status='Проверен'):
 fig,axs=makefig(2)
 for ax,ext,title in zip(axs,[EXT,CENTER],['а  Обзор выборки','б  Центральная часть']):
  base(ax,ext,coverage_line=True,labels=ext==EXT);sectors(ax,parts,ext);ax.set_title(title,fontsize=10,loc='left')
  if ext==CENTER:
   for i in ['kremlin','baumana','blacklake']:label(ax,OG[i],OB[i]['name'],size=8)
 legend(fig,[Patch(color=COL[z],label=LABEL[z])for z in COL]+[FRAMEKEY,COVKEY,Patch(facecolor='#F4F4F4',hatch='..',edgecolor='#C4C8CC',label='Признаки не зафиксированы в базе')],ncol=1,y=.031,fontsize=8.5)
 # Многозонный образец в отдельном поле, вне географии.
 axkey=fig.add_axes([.80,.095,.07,.045]);axkey.set_aspect('equal');axkey.axis('off')
 for j,z in enumerate(list(COL)[:3]):axkey.add_patch(Wedge((0,0),1,j*120,(j+1)*120,facecolor=COL[z],edgecolor='white',lw=.4,alpha=THEME_OPACITY))
 axkey.set_xlim(-1,1);axkey.set_ylim(-1,1)
 fig.text(.58,.067,'Несколько цветов в одной\nячейке обозначают\nсочетание признаков',fontsize=8)
 fig.text(.05,.012,'© OpenStreetMap contributors · openstreetmap.org/copyright',fontsize=7)
 return savefig(fig,code,'Пространственная диагностика туристского каркаса Казани с учётом интересов горожан','2.4',caption,status=status,main=main)
R05=diagnosis('R05_Kazan_diagnosis',parts_strict,f'Уточнённая редакция по строгому критерию помех: {len(strict_hex)} ячеек вместо 100. Остальные четыре признака сохранены. Накопленные свидетельства разных дат, включая исторические случаи 2022–2026 гг.; не карта текущих туристских конфликтов. Сектора имеют равные площади; доли людей не измеряются. Серый фон: признак не найден в обработанной базе; полнота полевой проверки неизвестна.',True)
diagnosis('R05_original_20261210',parts_original,'Исходная репродукция: 100 ячеек помех, включая восприятие многолюдности без конкретного последствия. Для методической сверки; в основной текст не вставлять.',False,'На проверку: широкий критерий помех')
bad=records.pop();
for ext in ['png','pdf','svg']:shutil.move(str(ROOT/bad[ext if ext!='svg'else'pdf']).replace('.pdf','.svg')if ext=='svg'else str(ROOT/bad[ext]),str(ROOT/'07_На_проверку'/('R05_original_20261210.'+ext)))
bad.update(png='07_На_проверку/R05_original_20261210.png',pdf='07_На_проверку/R05_original_20261210.pdf');records.append(bad)
fig,axs=makefig(2)
base(axs[0],coverage_line=True);cells(axs[0],overhex,'#E6B75C');axs[0].set_title('а  Совпадение в одной ячейке',fontsize=10,loc='left')
base(axs[1],coverage_line=True);objects(axs[1],OVERLAP,'#E6B75C',ms=13);axs[1].set_title('б  Совпадение по одному именованному месту',fontsize=10,loc='left')
legend(fig,[Patch(color='#E6B75C',label='Оба признака в ячейке'),pointkey('#E6B75C','Оба основания у одного места'),FRAMEKEY,COVKEY],ncol=2,y=.065);footer(fig)
R06=savefig(fig,'R06_Kazan_overlap','Туристское использование и значимые места горожан в границах каркаса и за его пределами','2.4; 3.1',f'{len(overhex)} ячеек: {len(overhex&core)} внутри и {len(overhex&outer)} вне каркаса. {len(OVERLAP)} именованных объектов после проверки семи синонимов. Точка — представительный знак исходной геометрии объекта. Ячейки с дополнительными признаками сохранены; единицы не делятся друг на друга.',main=True)
single('R06_a','Совпадение в одной ячейке','2.4',lambda ax:cells(ax,overhex,'#E6B75C'),[Patch(color='#E6B75C',label='Туристское и местное основания'),FRAMEKEY,COVKEY])
single('R06_b','Совпадение по именованному месту','3.1',lambda ax:objects(ax,OVERLAP,'#E6B75C'),[pointkey('#E6B75C','Представительный знак одного объекта'),FRAMEKEY])
# R01: общий идентификатор места и один знак во всех корпусах.
fig,axs=makefig(4,'grid')
for ax,key,title in zip(axs[:3],['O','K','U'],['а  Официальные программы','б  Коммерческие экскурсии','в  Туристские отзывы']):
 base(ax,labels=False);objects(ax,{i for i in BUCKET if has(i,key)},COL['influence'],ms=6);ax.set_title(title,fontsize=9,loc='left')
base(axs[3],labels=False)
for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]:objects(axs[3],{i for i in BUCKET if sum(has(i,k)for k in ['O','K','U'])==n},c,ms=7)
axs[3].set_title('г  Число типов источников',fontsize=9,loc='left')
legend(fig,[pointkey(COL['influence'],'Место в корпусе'),FRAMEKEY]+[pointkey(c,str(n)+' типа'if n>1 else'1 тип')for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]],ncol=2,y=.07);footer(fig)
geocount={k:len({rid for i in BUCKET for j in BUCKET[i]for rid in OB[j].get(k,[])})for k in ['O','K','U']}
R01=savefig(fig,'R01_Kazan_sources','Места Казани в туристских программах, экскурсионных предложениях и отзывах','2.1',f'Объём корпусов: 33 официальные программы, 26 коммерческих предложений, 570 отзывов. С геопривязанными местами связаны соответственно {geocount["O"]}, {geocount["K"]}, {geocount["U"]} уникальных записей; это не размеры корпусов. Общий справочник: исходные ID и семь проверенных синонимов; близость объектов не считалась совпадением.',main=True)
for key,title in [('O','Официальные программы'),('K','Коммерческие экскурсии'),('U','Туристские отзывы')]:single('R01_'+key,title,'2.1',lambda ax,key=key:objects(ax,{i for i in BUCKET if has(i,key)},COL['influence']),[pointkey(COL['influence'],'Место, представленное в корпусе'),FRAMEKEY])
single('R01_g','Число типов туристских источников','2.1',lambda ax:[objects(ax,{i for i in BUCKET if sum(has(i,k)for k in ['O','K','U'])==n},c)for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]],[pointkey(c,str(n)+' типа'if n>1 else'1 тип')for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]]+[FRAMEKEY])
# R04: ресурсы имеют исходную геометрию реестра, а не координату центра ячейки.
RG={};resource_excluded=[]
for key in ['okn','forming','culture']:
 for f in S['layers'][key]['features']:
  p=f['properties'];rid=key+':'+str(p.get('source_fid'))
  if rid in D['resources']:
   name=D['resources'][rid]['name'].lower()
   if any(w in name for w in ['утрачен','снесён','снесен','место захоронения неизвестно'])or name=='объект реестра':resource_excluded.append(dict(id=rid,reason='Статус существования / наименование требуют проверки'));continue
   RG[rid]=metric(f['geometry'])
paths=[(metric(f['geometry']),f['properties'])for f in D['chains']['features']]
RKEY=[pointkey('#65BDA7','Объект культурного наследия','s'),pointkey('#AED99C','Градоформирующий объект','^'),pointkey('#F0BF79','Культурное учреждение','o'),Line2D([],[],color=COL['potential'],ls='--',label='Расчётный путь по сети'),FRAMEKEY]
RKEY.insert(4,pointkey(COL['potential'],'Концы расчётного пути'))
def resources(ax):
 for typ,c,m in [('okn','#65BDA7','s'),('forming','#AED99C','^'),('culture','#F0BF79','o')]:
  for rid,g in RG.items():
   if rid.startswith(typ+':'):
    p=g.representative_point();ax.scatter(p.x,p.y,s=9,c=c,marker=m,zorder=10,linewidths=.25,edgecolors='white')
 for g,p in paths:
  draw(ax,g,'none',COL['potential'],.8,7,'--');co=list(g.coords);ax.plot([co[0][0],co[-1][0]],[co[0][1],co[-1][1]],'o',ms=2,color=COL['potential'],zorder=11)
ur=next((g,p)for g,p in paths if p['id']=='LINK_03')
urext=padbounds(unary_union([ur[0],OG['uritsky']]),.18)
fig,axs=makefig(2);base(axs[0]);resources(axs[0]);draw(axs[0],box(*urext),'none','#263D43',.8,14,'--');axs[0].set_title('а  Ресурсы и расчётные связи',fontsize=10,loc='left')
base(axs[1],urext,labels=False);draw(axs[1],ur[0],'none',COL['potential'],1.2,9,'--');axs[1].plot(*np.asarray(ur[0].coords)[[0,-1]].T,'o',color=COL['potential'],ms=5);label(axs[1],OG['uritsky'],'Парк Урицкого',size=9);axs[1].set_title('б  Парк Урицкого: расчётная связь 13,7 мин',fontsize=10,loc='left')
legend(fig,RKEY,y=.05,fontsize=8.5);footer(fig)
R04=savefig(fig,'R04_Kazan_conditions','Ресурсы территории и пешеходные связи между участками туристского каркаса Казани','2.3',f'Показано {len(RG)} из {len(D["resources"])} внешних ресурсов. {len(paths)} расчётных связей; концы — узлы сети внутри компонентов. Скорость 75 м/мин, короткая связь до 15 минут. Врезка: 1029 м, 13,7 мин от основного компонента к обособленному фрагменту; это не маршрут к входу в парк. Обследованные проходы не установлены.',main=True)
single('R04_Uritsky','Расчётная связь у парка Урицкого','2.3',lambda ax:(draw(ax,ur[0],'none',COL['potential'],1.2,9,'--'),ax.plot(*np.asarray(ur[0].coords)[[0,-1]].T,'o',color=COL['potential'],ms=5)),[Line2D([],[],color=COL['potential'],ls='--',label='Расчётный путь: 13,7 мин'),pointkey(COL['potential'],'Начало / конец расчётной линии'),FRAMEKEY],ext=padbounds(unary_union([ur[0],OG['uritsky']]),.18),labels=False)
# R07: улица как ориентир; никаких локальных точек жалоб.
single('R07_Baumana','Восприятие туристского присутствия и характер помех на улице Баумана','3.2',lambda ax:(draw(ax,OG['baumana'],'none','#65777B',1.1,9),label(ax,OG['baumana'],'Улица Баумана',size=10)),[Line2D([],[],color='#65777B',label='Геометрия улицы — только ориентир')],'Точный участок в ответах не указан. Карта не добавляет пространственной точности; резерв. Для основного текста подготовлена таблица оснований.',ext=BAUM,labels=False,status='Резерв: точный участок не установлен')
# A01: исходная частичная разметка, без итогового балла объекта.
fig,axs=makefig(2)
for ax,pol,title,c in zip(axs,['positive','negative'],['а  Положительные качества','б  Отрицательные оценки'],[COL['potential'],COL['conflict']]):
 ids={canon.get(e['place_id'],e['place_id'])for e in E['evidence']if e['polarity']==pol};base(ax);objects(ax,ids,c);ax.set_title(title,fontsize=10,loc='left')
legend(fig,[pointkey(COL['potential'],'Положительное высказывание'),pointkey(COL['conflict'],'Отрицательное высказывание'),FRAMEKEY],ncol=1,y=.07);footer(fig)
savefig(fig,'A01_Experience','Туристский опыт в отзывах: частичная разметка','2.2','250 высказываний из 175 отзывов о 57 местах; независимая авторская проверка разметки не выполнена. Это наличие аспектных свидетельств, а не суммарная оценка места.')
# A02: вопросы анкеты анализируются раздельно, нынешние жители.
Q={q['id']:q for q in L['survey_questions']};current={r['actor']for r in Q['sample_groups']['records']if r['group']=='Нынешние'}
LGEOM={p['id']:metric(p['geometry'])for p in L['places']if p.get('geometry')}
srcalias={sid:i for i,o in OB.items()for sid in o.get('source_object_ids',[i])}
def question_places(keys):
 ids=set()
 for key in keys:
  for r in Q[key]['records']:
   if r['actor']in current and r.get('answered')and r.get('applicable'):
    ids.update(p['id']for p in r.get('places',[]))
 return ids
def localpoints(ax,ids,c=COL['local'],m='o'):
 for i in ids:
  if i in LGEOM:
   p=LGEOM[i].representative_point();ax.scatter(p.x,p.y,s=10,c=c,marker=m,edgecolor='white',linewidth=.25,zorder=10)
for code,title,keys,m in [('A02_a','Повседневные места и привычные связи',['frequent_places','usual_routes'],'o'),('A02_b','Прогулки и досуг',['leisure_places'],'s'),('A02_c','Запрос на сохранение мест',['tourism_protected_places'],'D'),('A02_d','Рекомендации гостям',['first_visit','repeat_visit'],'^')]:
 ids=question_places(keys);single(code,title,'2.2',lambda ax,ids=ids,m=m:localpoints(ax,ids,m=m),[pointkey(COL['local'],title,m),FRAMEKEY],f'{len(ids&set(LGEOM))} геопривязанных мест. Только нынешние жители; частота упоминаний не равна интенсивности практик.')
# A03: тип источника из первичного реестра; одна фигура на источник.
methodgroups=collections.defaultdict(set)
for e in L.get('evidence',[]):
 if isinstance(e,dict):
  pid=e.get('place_id',e.get('place'));method=e.get('source',e.get('method','не установлен'))
  if pid in LGEOM:methodgroups[str(method)].add(pid)
dump(QA/'resident_method_fields.json',dict(groups={k:len(v)for k,v in methodgroups.items()},sample=L.get('evidence',[])[:1]))
for method,title,m in [('survey','Места по анкетам','o'),('interview','Места по интервью','s'),('map','Места по ментальным картам','D')]:
 ids=methodgroups.get(method,set());single('A03_'+method,title,'1.3; 2.2',lambda ax,ids=ids,m=m:localpoints(ax,ids,m=m),[pointkey(COL['local'],title,m),FRAMEKEY],f'{len(ids)} геопривязанных мест. Наличие места в материале не означает ценности или использования. Анкеты и интервью не суммируются; семь изображений не дают числа участников.')
# Строгая и исходная карты помех вынесены на парный лист.
fig,axs=makefig(2)
for ax,zs,title in zip(axs,[{h for h,z in Z0.items()if 'conflict'in z},strict_hex],['а  Исходный широкий критерий','б  Конкретная помеха или противоречие']):
 base(ax);cells(ax,zs,COL['conflict']);ax.set_title(title,fontsize=10,loc='left')
legend(fig,[Patch(color=COL['conflict'],label='Ячейка с основанием включения'),FRAMEKEY],y=.065);footer(fig)
savefig(fig,'A04_Conflicts','Помехи и восприятие избытка людей: проверка критерия','2.4',f'Исходно 100 ячеек; строгий критерий — {len(strict_hex)}. Ощущение многолюдности и опасения изменения рынка без установленного последствия исключены. География сообщения об улице обобщена по исходной привязке; дата и связь с туризмом проверяются отдельно.')
for key,title in [('food','Питание'),('wc','Туалет с открытым доступом'),('rest','Место отдыха'),('stop','Остановка')]:
 def painter(ax,key=key):
  for val,col,hat in [(True,'#8FD8C2',None),(False,'#F4D59E',None),(None,'#ECECEC','..')]:cells(ax,{h for h,p in P.items()if p.get('service_availability',{}).get(key)is val},col,hat)
 single('A05_'+key,title+': расчётная доступность','2.3',painter,[Patch(color='#8FD8C2',label='Найдено в пределах 10 минут'),Patch(color='#F4D59E',label='Не найдено в реестре / графе до 10 минут'),Patch(facecolor='#ECECEC',hatch='..',label='Недостаточно данных'),FRAMEKEY],'От опорного узла ячейки к сервису по направленному графу, 75 м/мин. Для остановок использовано исходное walk_stop_min. Входы и часы работы не подтверждены.')
single('A06_Restrictions','Физические условия пешеходной доступности','2.3',lambda ax:(cells(ax,{h for h,p in P.items()if (p.get('water_pct')or 0)>=50},COL['restriction']),cells(ax,{h for h,p in P.items()if p.get('network_break')is True},'#C7BAE7','//')),[Patch(color=COL['restriction'],label='Вода занимает не менее половины ячейки'),Patch(facecolor='#C7BAE7',hatch='//',label='Путь не найден в используемом графе'),FRAMEKEY],'Физические и модельные условия; юридический запрет прогулки из них не следует. Датированный режим конкретных действий по территории не восстановлен.')
for z in COL:single('A07_'+z,LABEL[z],'2.4',lambda ax,z=z:cells(ax,{h for h in P if z in Z[h]},COL[z]),[Patch(color=COL[z],label=LABEL[z]),FRAMEKEY,COVKEY],f'Строгая редакция; {sum(z in Z[h]for h in P)} уникальных ячеек.')
single('A07_Sample','Охват сравнительной выборки','2.4',lambda ax:(cells(ax,outer,'#E7ECEA'),cells(ax,core,'#A7C0C2')),[Patch(color='#A7C0C2',label='352 ячейки исходного каркаса'),Patch(color='#E7ECEA',label='573 ячейки внешней выборки'),FRAMEKEY],'Внешняя выборка охватывает часть Казани, а не всю территорию вне каркаса.')
for a,b in [('local','conflict'),('influence','conflict'),('influence','potential')]:single('A07_'+a+'_'+b,'Сочетание: '+LABEL[a]+' и '+LABEL[b],'2.4',lambda ax,a=a,b=b:cells(ax,{h for h in P if {a,b}<=Z[h]},COL[b]),[Patch(color=COL[b],label='Совместное присутствие двух признаков'),FRAMEKEY],'Включены ячейки с дополнительными признаками; причинная связь не устанавливается.')
for code,ids,title in [('A08_Ershova',['L1_e7800561ab21'],'Улица Николая Ершова'),('A08_Uram',['uram'],'«Урам»: место и соседние ячейки'),('A08_Blacklake',['blacklake'],'Парк «Чёрное озеро»'),('A08_Narimanova',['L1_47c8ccfc2bd8'],'Улица Нариманова')]:
 ext=padbounds(unary_union([OG[i]for i in ids]),.30)
 if ext[2]-ext[0]<800:
  p=unary_union([OG[i]for i in ids]).centroid;ext=[p.x-600,p.y-600,p.x+600,p.y+600]
 def painter(ax,ids=ids,ext=ext):
  cells(ax,{h for h in overhex if G[h].intersects(box(*ext))},'#F4DCAC')
  for i in ids:draw(ax,OG[i],'none','#D5A13C',1.2,12);label(ax,OG[i],OB[i]['name'],size=9)
 single(code,title,'3.1',painter,[Patch(color='#F4DCAC',label='Оба признака в одной ячейке'),Line2D([],[],color='#D5A13C',label='Геометрия именованного места'),FRAMEKEY],'Ячейки — территориальный контекст. Не означают отдельные ответы или совпадение по одному объекту. Индивидуальные пути и частные адреса не показаны.',ext=ext,labels=False)
# Готовые задачи используются исключительно как иллюстрация практического применения.
taskcats=collections.Counter(c for f in TASK['features']for c in f['properties'].get('development_categories',[]))
dump(QA/'task_categories.json',taskcats)
if taskcats:
 cs=['#A2D8B0','#F0AD9C','#A3C9E8','#F4D58A','#C8B6EB','#A2DAD9'];fig,axs=makefig();base(axs[0])
 for j,(cat,n)in enumerate(taskcats.items()):
  ids={f['properties']['hex_id']for f in TASK['features']if cat in f['properties'].get('development_categories',[])};objects_to_plot=[]
  for h in ids:
   p=G[h].representative_point();axs[0].scatter(p.x,p.y,s=8,c=cs[j%len(cs)],marker=['o','s','^','D','+','x'][j%6],zorder=10)
 tasklabels={'connect':'Проверка доступности ресурсов и связей','conflict':'Устранение конкретных помех — исходный реестр','preserve':'Сохранение зафиксированных практик'}
 legend(fig,[pointkey(cs[j%len(cs)],tasklabels.get(cat,str(cat)),['o','s','^','D','+','x'][j%6])for j,cat in enumerate(taskcats)]+[FRAMEKEY],y=.045,fontsize=8);footer(fig)
 savefig(fig,'A09_Tasks','Существующая карта задач: иллюстрация применения диагностики','3.3','Реестр редакции 11.12.2026. Сохранены категории исходной карты; новые проектные предложения не создавались.')
# Существующие разборы Профсоюзной и Аэромоста — резерв без переноса оценок.
for sub in ['Карта_апробации_Профсоюзная','Карта_апробации_Аэромост']:
 src=B/'2026-12-10/new-chat/outputs'/sub
 dest=ROOT/'07_На_проверку'/sub;dest.mkdir(exist_ok=True)
 for p in src.glob('*.pdf'):shutil.copy2(p,dest/p.name)
# Кингисепп: свой масштаб, своя сетка, дата 11.12 отдельно от Казани.
KB=B/'2026-12-10/google/outputs/Кингисепп_четыре_карты_картографическая_подложка_v9/gis'
KD=B/'2026-12-10/google/outputs/Кингисепп_этапы_алгоритма_2026-12-11/gis'
if (KB/'current_metrics.geojson').exists():
 K=load(source(KB/'current_metrics.geojson','kingisepp_metrics.geojson','10.12.2026 (редакция v9)','Начальные этапы Кингисеппа','Кингисепп','ячейка','Собственная серия, не полная диагностика'))
 ktm=Transformer.from_crs(4326,32635,always_xy=True).transform
 def kmetric(g):return transform(ktm,shape(g))
 kgs=[kmetric(f['geometry'])for f in K['features']];kext=padbounds(unary_union(kgs),.06)
 kr=load(source(KD/'02_Ресурсные_точки.geojson','kingisepp_resources.geojson','11.12.2026 (редакция)','Ресурсный потенциал Кингисеппа','Кингисепп','ресурс','Без студенческого проекта'))
 kw=[kmetric(f['geometry'])for f in load(KD/'06_Известная_акватория.geojson')['features']]
 relevant=[g for f,g in zip(K['features'],kgs)if any(f['properties'].get(k,0)for k in ['O','K','U','included'])]+[kmetric(f['geometry'])for f in kr['features']]
 kext=padbounds(unary_union(relevant),.12)
 kroads=[kmetric(f['geometry'])for f in load(B/'2026-12-10/google/work/kingisepp_v8/roads.geojson')['features']]
 def kbase(ax):
  ax.set_xlim(kext[0],kext[2]);ax.set_ylim(kext[1],kext[3]);ax.set_aspect('equal');ax.axis('off')
  for g in kw:draw(ax,g,'#E6EFF3',lw=0,z=0)
  for g in kroads:
   if g.intersects(box(*kext)):draw(ax,g,'none','#D4DEDD',.25,1)
  ax.annotate('С',xy=(.94,.97),xytext=(.94,.84),xycoords='axes fraction',textcoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='-|>',color='#263D43'))
  x=kext[0]+200;y=kext[1]+200;ax.plot([x,x+1000],[y,y],color='#263D43',lw=1);ax.text(x,y-90,'0',fontsize=8);ax.text(x+1000,y-90,'1 км',fontsize=8,ha='center')
 for key,title in [('O','Официальные программы'),('K','Коммерческие предложения'),('U','Туристские отзывы'),('frame','Исходный каркас'),('resource','Ресурсный потенциал')]:
  fig,axs=makefig();ax=axs[0];kbase(ax)
  if key in ['O','K','U','frame']:
   for f,g in zip(K['features'],kgs):
    p=f['properties'];val=p.get(key,0)if key!='frame'else p.get('included',0)
    if val:draw(ax,g,('#BDE4D9'if key=='frame'and p.get('connector')else'#83BBD0'),'white',.2)
  else:
   for f in kr['features']:
    g=kmetric(f['geometry']);p=g.representative_point();ax.scatter(p.x,p.y,s=15,c=COL['potential'],marker='D',zorder=10)
    if 'Романовка'in f['properties']['name']:label(ax,g,'Парк «Романовка»',size=9)
  handles=[Patch(color='#83BBD0',label=title)if key!='resource'else pointkey(COL['potential'],'Ресурс по исходному реестру','D')]
  if key=='frame':handles=[Patch(color='#83BBD0',label='Туристские ячейки'),Patch(color='#BDE4D9',label='Связующие ячейки')]
  legend(fig,handles,y=.09);footer(fig)
  savefig(fig,'A11_'+key,'Кингисепп: '+title,'3.4','Начальные этапы исследования Кингисеппа; самостоятельная редакция 10–11.12.2026. Полная диагностика города не заявляется.',source_note='Реестр Кингисеппа, версии v9 и этапы алгоритма 11.12.2026; © OpenStreetMap contributors.')
# Схема только до интерпретации; полностью редактируемая SVG.
fig=plt.figure(figsize=(160/25.4,170/25.4));ax=fig.add_axes([0,0,1,1]);ax.axis('off')
boxes=[(.08,.84,.84,.10,'Подготовка, проверка и геопривязка данных'),(.08,.68,.84,.10,'Исходный туристский каркас'),(.03,.46,.29,.14,'Туристский опыт\nи предложение'),(.355,.46,.29,.14,'Практики и оценки\nгорожан'),(.68,.46,.29,.14,'Пространственные\nусловия'),(.08,.25,.84,.12,'Сопоставление на исходной сетке\nПять пересекающихся признаков'),(.08,.05,.84,.12,'Проверка по конкретным местам\nИнтерпретация в пределах точности источников')]
for x,y,w,h,t in boxes:ax.add_patch(Rectangle((x,y),w,h,facecolor='#EDF2F0',edgecolor='#4D9C8C',lw=1));ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=10)
for a,b in [((.5,.84),(.5,.78)),((.5,.68),(.175,.60)),((.5,.68),(.5,.60)),((.5,.68),(.825,.60)),((.175,.46),(.5,.37)),((.5,.46),(.5,.37)),((.825,.46),(.5,.37)),((.5,.25),(.5,.17))]:ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',color='#4D9C8C',lw=1))
savefig(fig,'S01_Method','Схема методики пространственной диагностики','1','Копия логики методики до интерпретации. Разработка проектов, изменение маршрутов и оценка эффективности за пределами схемы.',source_note='Авторская систематизация проверенной последовательности обработки; 11.12.2026.')
for code,ext,title in [('R05_a',EXT,'Обзор диагностики'),('R05_b',CENTER,'Центральная часть диагностики')]:
 single(code,title,'2.4',lambda ax,ext=ext:sectors(ax,parts_strict,ext),[Patch(color=COL[z],label=LABEL[z])for z in COL]+[FRAMEKEY,COVKEY,Patch(facecolor='#F4F4F4',hatch='..',edgecolor='#C4C8CC',label='Признаки не зафиксированы в базе')],ext=ext)
single('R04_a','Ресурсы и расчётные связи','2.3',resources,RKEY)
for code,paint in [('R02',lambda ax:(cells(ax,tour,'#83BBD0'),cells(ax,connect,'#BDE4D9'))),('R05',lambda ax:sectors(ax))]:
 fig=plt.figure(figsize=(16,10));ax=fig.add_axes([0,0,1,1]);base(ax,labels=False);paint(ax)
 for t in fig.findobj(match=matplotlib.text.Text):t.set_fontsize(t.get_fontsize()*2)
 fig.savefig(ROOT/'04_Презентация'/(code+'_16x10_без_легенды.png'),dpi=160);plt.close(fig)
fig=plt.figure(figsize=(8,3));legend(fig,[Patch(color=COL[z],label=LABEL[z])for z in COL]+[FRAMEKEY],y=.12,fontsize=14);fig.savefig(ROOT/'04_Презентация/Ключ_знаков.png',dpi=200);plt.close(fig)
(ROOT/'04_Презентация/Атрибуция.txt').write_text('© OpenStreetMap contributors · https://www.openstreetmap.org/copyright\nАвторская обработка данных 07–10.12.2026; строгая редакция помех и экспорт 11.12.2026.\nR02 и R05 в формате 16:10 имеют тождественный охват EPSG:32639.\n',encoding='utf-8')
# Аудит по ID: роли, пересечения, комбинации и пропуски.
cross=[]
for h,p in P.items():
 row=dict(hex_id=h,role='туристская'if h in tour else'связующая'if h in connect else'внешняя',in_framework=h in core)
 row.update({z:int(z in Z[h])for z in COL});row.update(original_conflict=int('conflict'in Z0[h]),strict_conflict=int(h in strict_hex),basis_object_ids=p.get('object_ids',[]),basis_resources=p.get('resource_ids',[]),zone_status=p.get('zone_status'),verification='ID и геометрия проверены; полная полевая проверка неизвестна',missing_data=p.get('missing_data',[]));cross.append(row)
csvout(QA/'crosswalk.csv',cross)
csvout(QA/'manifest.csv',manifest)
csvout(QA/'object_crosswalk.csv',[dict(original_id=i,common_id=canon[i],method='Проверенный синоним и тождественная геометрия'if i in ALIASES else'Исходный общий ID',geometry_valid=OG[i].is_valid)for i in OB])
csvout(QA/'Исключённые_ресурсы.csv',resource_excluded+[dict(id=i,reason='Геометрия по source_fid не найдена в исходном пространственном реестре')for i in D['resources']if i not in RG and i not in {r['id']for r in resource_excluded}])
stats=[];combos=[];pairs=[];matrix=[]
for version,zdict in [('исходная',Z0),('строгая',Z)]:
 for side,hs in [('все',set(P)),('внутри',core),('вне',outer)]:
  counts=collections.Counter(len(zdict[h])for h in hs);unique=sum(bool(zdict[h])for h in hs)
  stats.append(dict(version=version,group=side,N=len(hs),unique_union=unique,assignments=sum(len(zdict[h])for h in hs),**{z:sum(z in zdict[h]for h in hs)for z in COL},**{'n_'+str(n):counts[n]for n in range(6)}))
  co=collections.Counter(tuple(z for z in COL if z in zdict[h])for h in hs)
  combos.extend(dict(version=version,group=side,combination=list(c),n=n)for c,n in co.items())
  pairs.extend(dict(version=version,group=side,zone_a=a,zone_b=b,n=sum({a,b}<=zdict[h]for h in hs))for a,b in itertools.combinations(COL,2))
for role,hs in [('туристская',tour),('связующая',connect),('внешняя',outer)]:matrix.append(dict(role=role,N=len(hs),influence=sum('influence'in Z0[h]for h in hs),potential=sum('potential'in Z0[h]for h in hs)))
csvout(QA/'Сводка_зон.csv',stats);csvout(QA/'Комбинации.csv',combos);csvout(QA/'Попарные_пересечения.csv',pairs);csvout(QA/'Матрица_ролей.csv',matrix)
v=OB['baumana']['resident_v6'];ba=dict(burden=len(set(v['burden_actors'])),interference=len(set(v['interference_actors'])),intersection=len(set(v['burden_actors'])&set(v['interference_actors'])),N=len(current),passage_survey_n=len({e['actor']for e in v['evidence']if e.get('source')=='survey'and any(w in e['quote'].lower()for w in ['сложно ходить','тяжело передвигаться'])}))
dump(QA/'Проверка_Баумана.json',ba)
qstats=[dict(question=k,N_current=len(current),answered=sum(r['actor']in current and r.get('answered',False)for r in q['records']),applicable=sum(r['actor']in current and r.get('applicable',False)for r in q['records']))for k,q in Q.items()]
csvout(QA/'Знаменатели_вопросов.csv',qstats)
geomcheck=dict(crs='EPSG:32639',units='metres',axis_order='always_xy; longitude latitude -> east north',unique_cells=len(P),tourist_cells=len(tour),connector_cells=len(connect),inside=len(core),outside=len(outer),frame_area_km2=FRAME.area/1e6,boundary_symmetric_difference_m2=FRAME.symmetric_difference(BOUND).area,frame_components=len(list(geometries(FRAME))),sector_max_area_share_error=max(sector_errors),invalid_cells=[h for h,g in G.items()if not g.is_valid],cell_area_m2_median=float(np.median([g.area for g in G.values()])),cell_bbox_m=list(G[next(iter(tour))].bounds),overlap_cells=len(overhex),overlap_places=len(OVERLAP),baumana=ba,strict_conflict_cells=len(strict_hex))
dump(QA/'Геометрическая_проверка.json',geomcheck)
csvout(QA/'Два_места_обезличенно.csv',[
 dict(place='Казанский Кремль',tourist_basis='Программы и отзывы по общему ID kremlin',resident_basis='Практики / оценки того же именованного ансамбля',conditions='Точность — ансамбль; отзыв о лестнице не определяет точку',conclusion='Совпадение на уровне именованного места подтверждено; одновременность людей и занятий не установлена',needs='Точный участок лестницы, время, условия прохода'),
 dict(place='Улица Николая Ершова: проверка несовпадения',tourist_basis='У улицы нет собственных туристских записей; в её привязанных ячейках первый признак не зафиксирован',resident_basis='Сведения об использовании улицы привязаны к 16 ячейкам; число ячеек не равно числу участников',conditions='Именованная улица; точный отрезок ответа не указан',conclusion='В выбранной версии 16 привязанных ячеек и 0 туристско-местных пересечений; контрольные 7 не подтверждены',needs='Сверить редакцию привязки и точный участок; не восстанавливать траекторию')])
# Чистые редактируемые слои: только геометрия, общий ID, тематический класс.
def geoexport(name,features):dump(ED/name,dict(type='FeatureCollection',features=features))
geoexport('frame_cells.geojson',[dict(type='Feature',geometry=mapping(transform(ll,G[h])),properties=dict(hex_id=h,role='tourism'if h in tour else'connector'))for h in core])
geoexport('frame_boundary.geojson',[dict(type='Feature',geometry=mapping(transform(ll,FRAME)),properties={})])
geoexport('diagnosis_sectors.geojson',[dict(type='Feature',geometry=mapping(transform(ll,g)),properties=dict(hex_id=h,zone=z))for h,pp in parts_strict.items()for z,g in pp])
geoexport('sample.geojson',[dict(type='Feature',geometry=mapping(transform(ll,G[h])),properties=dict(hex_id=h,in_framework=h in core,feature_n=len(Z[h])))for h in P])
geoexport('water.geojson',[dict(type='Feature',geometry=mapping(transform(ll,g)),properties={})for g in WATER])
geoexport('overlap_places.geojson',[dict(type='Feature',geometry=mapping(transform(ll,OG[i])),properties=dict(place_id=i,name=OB[i]['name']))for i in OVERLAP])
geoexport('overlap_cells.geojson',[dict(type='Feature',geometry=mapping(transform(ll,G[h])),properties=dict(hex_id=h))for h in overhex])
dump(ED/'versions.json',dict(python=sys.version,shapely=shapely.__version__,matplotlib=matplotlib.__version__,platform=platform.platform()))
# Таблица и текстовые подписи для Word, без цитат частных участников.
main_records=[r for r in records if r['main']];main_records.sort(key=lambda r:r['code'])
doc=Document();sec=doc.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297);sec.left_margin=Mm(25);sec.right_margin=Mm(25);sec.top_margin=Mm(15);sec.bottom_margin=Mm(15)
style=doc.styles['Normal'];style.font.name='Times New Roman';style.font.size=Pt(10);style.paragraph_format.space_after=Pt(4)
doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.core_properties.title='Рисунки для НИР-3'
for j,r in enumerate(main_records):
 if j:doc.add_page_break()
 p=doc.add_paragraph();p.paragraph_format.keep_with_next=True;p.add_run().add_picture(str(ROOT/r['png']),width=Mm(160))
 p=doc.add_paragraph();p.paragraph_format.keep_with_next=True
 p.add_run('Рисунок ');field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'SEQ Figure \\* ARABIC');run=OxmlElement('w:r');txt=OxmlElement('w:t');txt.text=str(j+1);run.append(txt);field.append(run);p._p.append(field);p.add_run(' — '+r['title']+'.')
 p=doc.add_paragraph(r['caption']);p.paragraph_format.keep_with_next=True
 p=doc.add_paragraph('Источник: '+r['source']);p.runs[0].font.size=Pt(9)
doc.save(ROOT/'00_Открыть_сначала/Рисунки_для_НИР3.docx')
notes=['# Подписи и источники','Дата создания комплекта: 11.12.2026. Названия и подписи редактируются в Word.']
for r in records:notes.extend(['',f'## {r["code"]} — {r["title"]}',f'Параграф: {r["paragraph"]}. Статус: {r["status"]}.',r['caption'],'Источник: '+r['source'],f'Файл: {r["png"]}'])
(ROOT/'00_Открыть_сначала/Подписи_и_источники.md').write_text('\n'.join(notes),encoding='utf-8')
dump(QA/'map_records.json',records)
csvout(QA/'Сводная_таблица_карт.csv',[dict(**{k:r[k]for k in ['code','title','paragraph','status','png','pdf']},data_date='10.12.2026; первичные даты в manifest',method='Отбор по исходным ID; строгие помехи выделены отдельно',scope='Кингисепп'if r['code'].startswith('A11')else'Казань'if r['code']!='S01_Method'else'методика',georeferencing='Исходная геометрия / представительный знак',crs='EPSG:32639',units='метры; счёт по местам / ячейкам раздельно',missing='Полевая проверка входов и времени не установлена',verification='Геометрия и экспорт проверены; визуальная проверка см. журнал')for r in records])
print('BUILD COMPLETE',len(records),flush=True)
