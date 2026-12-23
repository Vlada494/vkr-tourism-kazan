"""Print maps from the same source geometries, palettes and cached base as consultation deck.
Only source definitions are loaded; the old slide export and all network fetches are skipped.
"""
from pathlib import Path
import json,sys,math,csv
DEST=Path.cwd()/'work/consultation_print';DEST.mkdir(exist_ok=True)
SRC=Path('C:/Users/Vlada/Documents/Codex/2026-12-11/openstreetmap-16-9/work/build_maps.py')
source=SRC.read_text(encoding='utf-8')
namespace={'__file__':str(SRC)}
exec(source[:source.index('BASE={}')],namespace)
globals().update({k:v for k,v in namespace.items() if not k.startswith('__')})
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
plt.rcParams.update({'font.size':10,'axes.titlesize':9,'legend.fontsize':10,'svg.fonttype':'none','text.color':'black'})
BASE={}
for name,ext,z in [('overview',EXT,12),('center',CENTER,15)]:
 span=2*WORLD/(2**z);x0=int((ext[0]+WORLD)//span);x1=int((ext[2]+WORLD)//span);y0=int((WORLD-ext[3])//span);y1=int((WORLD-ext[1])//span)
 BASE[name]=(Image.open(WORK/f'basemap_{name}.png'),[x0*span-WORLD,(x1+1)*span-WORLD,WORLD-(y1+1)*span,WORLD-y0*span])
assert len(CORE)==352 and len(TOUR)==289 and len(parts)>0
assert sum(z=='conflict' for h,z,g in parts)==56

def fig(h=116):return plt.figure(figsize=(165/25.4,h/25.4),dpi=450,facecolor='white')
def mapax(f,pos,name='overview'):
 ext={'overview':EXT,'center':CENTER}[name];a=f.add_axes(pos);im,ex=BASE[name]
 a.imshow(im,extent=ex,zorder=0,interpolation='lanczos');a.add_patch(Rectangle((ext[0],ext[1]),ext[2]-ext[0],ext[3]-ext[1],facecolor='white',alpha=.16,lw=0,zorder=1));a.set_xlim(ext[0],ext[2]);a.set_ylim(ext[1],ext[3]);a.set_aspect('equal');a.set_xticks([]);a.set_yticks([])
 for sp in a.spines.values():sp.set_edgecolor('#bbbbbb');sp.set_linewidth(.4)
 return a
def finish(a,name='overview',frame=True,city=True):
 if city:draw(a,CITY,'none','white',2,z=19);draw(a,CITY,'none','black',.8,z=20)
 if frame:draw(a,FRAME,'none','#215c55',.85,z=13)
 ext={'overview':EXT,'center':CENTER}[name]
 a.text(.965,.965,'С ↑',transform=a.transAxes,ha='right',va='top',fontsize=8,bbox=dict(facecolor='white',edgecolor='none',alpha=.9,pad=1),zorder=30)
 lat=Transformer.from_crs(3857,4326,always_xy=True).transform((ext[0]+ext[2])/2,(ext[1]+ext[3])/2)[1];scale=500 if name=='center' else 2000;length=scale/math.cos(math.radians(lat));x=ext[0]+(ext[2]-ext[0])*.035;y=ext[1]+(ext[3]-ext[1])*.045
 a.plot([x,x+length],[y,y],color='white',lw=4,zorder=29);a.plot([x,x+length],[y,y],color='black',lw=1,zorder=30);a.annotate(f'{scale/1000:g} км',(x,y),xytext=(0,4),textcoords='offset points',fontsize=7.5,zorder=31,bbox=dict(facecolor='white',edgecolor='none',alpha=.9,pad=1))
def key(c,label,marker=None):
 return Patch(facecolor=c,edgecolor='white',alpha=.69,label=label) if marker is None else Line2D([],[],marker=marker,color='none',markerfacecolor=c,markeredgecolor='white',markersize=5,label=label)
framekey=Line2D([],[],color='#215c55',lw=1,label='Граница туристского каркаса')
citykey=Line2D([],[],color='black',lw=1,label='Граница Казани')
def legend(f,keys,y=.04,ncol=2):f.legend(handles=keys,loc='lower left',bbox_to_anchor=(0,y),frameon=False,ncol=ncol,fontsize=10,handlelength=1.5,columnspacing=1.2,labelspacing=.4,borderaxespad=0)
def save(f,name):
 f.savefig(DEST/(name+'.png'),dpi=450);f.savefig(DEST/(name+'.pdf'));f.savefig(DEST/(name+'.svg'));plt.close(f);print(name,flush=True)
def cells(a,values,colors):
 for h,c in values.items():
  if c is not None:draw(a,G[h],colors[c],edge='white',lw=.12,alpha=.69,z=3)

f=fig(130);a=mapax(f,[0,.19,1,.81]);cells(a,{h:0 if h in TOUR else 1 for h in CORE},['#428cbd','#e4bc62']);finish(a)
legend(f,[key('#428cbd','Туристские ячейки (289)'),key('#e4bc62','Связующие ячейки (63)'),framekey,citykey],y=.01);save(f,'frame')

stats={}
for k,den,cm,name in [('O',33,'Purples','official'),('K',26,'Oranges','commercial'),('U',570,'Blues','reviews')]:
 vals={h:len(set().union(*(set(O[i].get(k,[])) for i in p['object_ids']))) if p['object_ids'] else 0 for h,p in P.items()};stats[k]=vals
 breaks=[0,5,15,30,60,100];colors=[matplotlib.colormaps[cm](v) for v in [.22,.38,.55,.72,.90]]
 cats={h:(min(4,int(np.searchsorted(breaks[1:],100*v/den,side='left'))) if v else None) for h,v in vals.items()}
 f=fig(130);a=mapax(f,[0,.19,1,.81]);cells(a,cats,colors);finish(a);legend(f,[key(colors[i],['>0–5 %','>5–15 %','>15–30 %','>30–60 %','>60–100 %'][i]) for i in range(5)]+[framekey],y=.01,ncol=3);save(f,name)

practice={h:len(set(p.get('resident_hex',{}).get('practice_actors',[]))) for h,p in P.items()}
def level(n,den):return 0 if n==0 else 1 if n/den<=.1 else 2
bi=['#ededdf','#b6cba8','#6b9b66','#b5d3e6','#93a8a0','#637b67','#4e9cc9','#557f9d','#4b5364']
bicats={h:level(stats['U'][h],570)*3+level(practice[h],67) if stats['U'][h] or practice[h] else None for h in P}
f=fig(138);a=mapax(f,[0,.27,1,.73]);cells(a,bicats,bi);finish(a)
b=f.add_axes([.04,.075,.19,.19]);b.imshow(np.array([matplotlib.colors.to_rgb(c) for c in bi]).reshape(3,3,3),origin='lower');b.set_xticks([0,1,2],labels=['0','1','2']);b.set_yticks([0,1,2],labels=['0','1','2']);b.tick_params(labelsize=8,length=0);b.set_xlabel('Горожане →',fontsize=8,labelpad=1);b.set_ylabel('Туристы →',fontsize=8,labelpad=1)
f.text(.29,.225,'0 — нет упоминаний',fontsize=10);f.text(.29,.18,'1 — свыше 0 до 10 %; 2 — свыше 10 %',fontsize=10);f.text(.29,.135,'Туристы: доля из 570 отзывов.',fontsize=10);f.text(.29,.09,'Горожане: доля из 67 анкет.',fontsize=10);f.legend(handles=[framekey,citykey],loc='lower left',bbox_to_anchor=(.28,.001),frameon=False,fontsize=10,ncol=1,labelspacing=.2);save(f,'practices')

excluded={r['id'] for r in csv.DictReader((E.parent/'06_Проверка/Исключённые_ресурсы.csv').open(encoding='utf-8-sig'))}
RG={};ALL_RG={}
for k in ['okn','forming','culture']:
 for ft in S['layers'][k]['features']:
  rid=k+':'+str(ft['properties'].get('source_fid'));g=metric(ft['geometry'])
  if rid in D['resources'] and rid not in excluded:RG[rid]=g
  if rid not in excluded and g.intersects(CITY):ALL_RG[rid]=g
short={rid for rid in RG if isinstance(D['resources'][rid].get('frame_min'),(int,float)) and D['resources'][rid]['frame_min']<=15}
candidates={h for h,p in P.items() if not p['in_framework'] and set(p['resource_ids'])&short}
assert len(RG)==235 and len(ALL_RG)==811 and len(candidates)==77
types=[('okn','#654a80','s','Объекты культурного наследия'),('forming','#aa7529','^','Градоформирующие объекты'),('culture','#c04e55','o','Учреждения культуры')]
for n in ['center','overview']:
 f=fig(138);a=mapax(f,[0,.24,1,.76],n)
 cells(a,{h:0 for h in candidates},[COL['potential']]);view=box(a.get_xlim()[0],a.get_ylim()[0],a.get_xlim()[1],a.get_ylim()[1])
 for k,c,m,label in types:
  for rid,g in ALL_RG.items():
   if rid.startswith(k+':') and g.intersects(view):p=g.representative_point();a.scatter(p.x,p.y,s=9 if n=='center' else 6,c=c,marker=m,edgecolor='white',linewidth=.25,zorder=12)
 finish(a,n);legend(f,[key(c,lab,m) for k,c,m,lab in types]+[key(COL['potential'],'Внешние ресурсные ячейки: путь ≤15 мин'),framekey,citykey],y=.005,ncol=1);save(f,'resources_'+n)

for n in ['overview','center']:
 f=fig(138);a=mapax(f,[0,.24,1,.76],n);zh={h for h,z,g in parts}
 for h in P:
  if h not in zh:draw(a,G[h],'#e9e9e6','white',.1,z=2,alpha=.35)
 for h,z,g in parts:draw(a,g,COL[z],'white',.1,z=4,alpha=.68)
 finish(a,n)
 labs=['Туристское использование и восприятие','Зона потенциала','Значимые места горожан','Конфликты и затруднения','Зона ограничений']
 legend(f,[key(COL[z],s) for z,s in zip(COL,labs)]+[framekey],y=.005,ncol=2);save(f,'diagnosis_'+n)

# The five-stage algorithm from slide 3, with its two application branches.
# Criteria already appear in the report's native Table 2, so the diagram lists zones.
f=fig(171);a=f.add_axes([0,0,1,1]);a.set_xlim(0,165);a.set_ylim(151,0);a.axis('off')
def boxtext(x,y,w,h,title,body,fill='#f3f5f5',fs=10):
 a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='square,pad=0',linewidth=.6,edgecolor='#5e7375',facecolor=fill))
 a.text(x+w/2,y+4.5,title,ha='center',va='center',fontsize=9,fontweight='bold',color='black')
 a.text(x+w/2,y+10,body,ha='center',va='top',fontsize=fs,linespacing=1.25,color='black')
def arrow(x1,y1,x2,y2):a.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=8,lw=.6,color='#465e60'))
boxtext(1,1,163,22,'1. Подготовка данных','Программы и отзывы, анкеты, интервью, ментальные карты\nи пространственные данные → база мест и источников')
arrow(82.5,23,82.5,28)
a.add_patch(Rectangle((1,29),163,32,facecolor='#f3f5f5',edgecolor='#5e7375',lw=.6));a.text(82.5,33.5,'2. Комплексный пространственный анализ',ha='center',fontsize=9,fontweight='bold')
for x,title,body in [(28,'Туристское использование','Границы каркаса\nи опыт туристов'),(82.5,'Интересы горожан','Практики\nи оценки жителей'),(137,'Городская среда','Ресурсы, связи\nи ограничения')]:
 a.text(x,41,title,ha='center',fontsize=10,fontweight='bold');a.text(x,47,body,ha='center',va='top',fontsize=10)
for x in [55.5,110]:a.plot([x,x],[37,60],color='#aab4b4',lw=.5)
arrow(82.5,61,82.5,66)
boxtext(1,67,163,24,'3. Диагностика территории','Сопоставление по ячейкам 250 м. Пять пересекающихся зон.\nКарта зон и карточки мест (критерии — таблица 2).')
arrow(82.5,91,41,97);arrow(82.5,91,124,97)
boxtext(1,98,79,27,'4А. Выбор территорий','Проблемные участки и направления\nразвития туристского каркаса',fs=10)
boxtext(85,98,79,27,'4Б. Анализ проекта','Совместимость изменений с практиками\nгорожан и учёт ограничений',fs=10)
arrow(41,125,82.5,130);arrow(124,125,82.5,130)
boxtext(1,131,163,19,'5. Рекомендации','Что на участке следует сохранить и что изменить')
save(f,'algorithm')
(DEST/'source_audit.json').write_text(json.dumps({'consultation':'C:/Users/Vlada/Desktop/вкр/НИР3 презентация для консультации.pptx','framework':len(CORE),'tourism_cells':len(TOUR),'diagnostic_cells':len(P),'conflict_cells':sum(z=='conflict' for h,z,g in parts),'resources':len(ALL_RG),'external_resources_checked':len(RG),'external_resource_cells':len(candidates),'legend_pt':10,'dpi':450,'network_requests':0},ensure_ascii=False,indent=2),encoding='utf-8')
