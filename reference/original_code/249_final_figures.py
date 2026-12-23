from pathlib import Path
s=Path(__file__).with_name('build_materials.py').read_text(encoding='utf-8-sig');exec(s.split("for k,lab,c,m in [('O'")[0])
def zones_final(ax):
 for h,g in G.items():
  if not Z[h]:draw(ax,g,'#f1f1ef','#a5aaa7',.3,z=3)
 for h,z,g in parts:draw(ax,g,COL[z],'white',.15,z=5,alpha=.72)
 draw(ax,COVER.boundary,'none','#737b78',.75,z=11,ls='--');draw(ax,FRAME,'none','#164e36',1.3,z=12)
zonekeys=[Patch(color=COL[k],label=LABEL[k]+': '+str(sum(k in v for v in Z.values())))for k in ORDER]+[framekey(),Line2D([],[],color='#737b78',ls='--',label='Пределы выборки'),Patch(facecolor='#f1f1ef',edgecolor='#a5aaa7',label='Признак не зарегистрирован')]
x0,y0,x1,y1=CENTER;cx=(x0+x1)/2;hw=(y1-y0)*2.3/2;wide=[cx-hw,y0,cx+hw,y1];sheet('10_zones_center','Центральная часть на исходной сетке 250 м',zones_final,zonekeys,wide)
excluded={r['id']for r in csv.DictReader((E/'06_Проверка/Исключённые_ресурсы.csv').open(encoding='utf-8-sig'))};RG={}
for k in ['okn','forming','culture']:
 for f in S['layers'][k]['features']:
  rid=k+':'+str(f['properties'].get('source_fid'))
  if rid in D['resources'] and rid not in excluded:RG[rid]=metric(f['geometry'])
def resources_final(ax):
 for k,c,m in [('okn','#458a76','s'),('forming','#8c9c37','^'),('culture','#c58430','o')]:
  for rid,g in RG.items():
   if rid.startswith(k+':'):
    p=g.representative_point();ax.scatter(p.x,p.y,s=42,c=c,marker=m,edgecolor='white',linewidth=.5,zorder=9)
sheet('08_resources','Ресурсы территории: 235 записей в показе',resources_final,[pointkey('#458a76','Культурное наследие','s'),pointkey('#8c9c37','Градоформирующие объекты','^'),pointkey('#c58430','Учреждения культуры','o'),framekey()])
# Small difference maps retain a geographic reference.
X={k:load(QA/'Эксперименты'/f'{k}.json')for k in ['baseline','no_O','no_K','no_U']};B=set(X['baseline']['included_ids']);fig,axes=plt.subplots(1,3,figsize=(16,5.2));ext=EXT;v=box(*ext)
for ax,(k,title)in zip(axes,[('no_O','Без официальных'),('no_K','Без коммерческих'),('no_U','Без отзывов')]):
 ax.set_xlim(ext[0],ext[2]);ax.set_ylim(ext[1],ext[3]);ax.set_aspect('equal');ax.axis('off');ax.set_title(title,fontsize=18);ids=set(X[k]['included_ids'])
 for g in water:
  if g.intersects(v):draw(ax,g,'#e1edf0',lw=0,z=0)
 seg=[]
 for g,n in roads:
  if n and g.length>200 and g.intersects(v):
   for gg in geomparts(g):
    if gg.geom_type=='LineString':seg.append(np.array(gg.coords))
 ax.add_collection(LineCollection(seg,colors='#d7ddda',linewidths=.22,zorder=1))
 for h in B|ids:
  if h in G:draw(ax,G[h],'#c7d7cc'if h in B&ids else'#b66b59'if h in B-ids else'#397fbd','white',.1,z=3)
 ax.text(.98,.02,'© OpenStreetMap contributors',transform=ax.transAxes,ha='right',fontsize=6)
fig.legend(handles=[Patch(color='#c7d7cc',label='Сохранились'),Patch(color='#b66b59',label='Пропали'),Patch(color='#397fbd',label='Новые')],loc='lower center',ncol=3,frameon=False);fig.tight_layout(rect=(0,.06,1,1));fig.savefig(SHOW/'PNG/15_различия_экспериментов.png',dpi=240);plt.close(fig)
