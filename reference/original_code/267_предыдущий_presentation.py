from pathlib import Path
src=Path(__file__).with_name('export.py').read_text(encoding='utf-8')
exec(compile(src[:src.index('# Приоритетный выпуск:')],str(Path(__file__).with_name('export.py')),'exec'))
exec(compile(src[src.index('# Равные площади секторов:'):src.index('R05=diagnosis(')],str(Path(__file__).with_name('export.py')),'exec'))
exec(compile(src[src.index('# R04: ресурсы имеют'):src.index('ur=next(')],str(Path(__file__).with_name('export.py')),'exec'))
ur=next((g,p)for g,p in paths if p['id']=='LINK_03');urext=padbounds(unary_union([ur[0],OG['uritsky']]),.18)
OUT=ROOT/'04_Презентация'
def sb(ax,ext=EXT,placeids=('kremlin','uritsky','kaban')):
 base(ax,ext,labels=False);ax.set_anchor('N')
 for t in ax.texts:
  t.set_fontsize(t.get_fontsize()*2)
  if t.get_text()=='2,5':t.set_text('')
 for i in placeids:
  if i in OG:label(ax,OG[i],LANDMARKS.get(i,OB[i]['name']),size=15)
def save(fig,name):
 p=OUT/(name+'.png');fig.savefig(p,dpi=200,facecolor='white');im=Image.open(p).convert('RGB');im.save(p,icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes());plt.close(fig)
def end(fig,handles,ncol=2):
 legend(fig,handles,ncol=ncol,y=.045,fontsize=16)
 fig.text(.025,.013,'© OpenStreetMap contributors · openstreetmap.org/copyright',fontsize=12,color='#596B70')
def two():
 fig=plt.figure(figsize=(16,9));return fig,[fig.add_axes([.025,.28,.46,.66]),fig.add_axes([.515,.28,.46,.66])]
fig=plt.figure(figsize=(16,9));axs=[fig.add_axes(r)for r in [[.025,.57,.46,.38],[.515,.57,.46,.38],[.025,.15,.46,.38],[.515,.15,.46,.38]]]
for ax,key,title in zip(axs[:3],['O','K','U'],['а  Официальные программы','б  Коммерческие экскурсии','в  Туристские отзывы']):
 sb(ax,placeids=());objects(ax,{i for i in BUCKET if has(i,key)},COL['influence'],ms=26);ax.set_title(title,fontsize=18,loc='left')
sb(axs[3],placeids=())
for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]:objects(axs[3],{i for i in BUCKET if sum(has(i,k)for k in ['O','K','U'])==n},c,ms=26)
axs[3].set_title('г  Число типов источников',fontsize=18,loc='left');end(fig,[pointkey(COL['influence'],'Место в корпусе'),FRAMEKEY]+[pointkey(c,str(n)+' типа'if n>1 else'1 тип')for n,c in [(1,'#C8E6F6'),(2,'#75B9E6'),(3,'#3B91CE')]],ncol=5);save(fig,'R01_Kazan_sources_16x9')
fig=plt.figure(figsize=(16,9));ax=fig.add_axes([.025,.15,.95,.8]);sb(ax);cells(ax,tour,'#83BBD0');cells(ax,connect,'#BDE4D9');end(fig,[Patch(color='#83BBD0',label='Туристские ячейки'),Patch(color='#BDE4D9',label='Связующие ячейки'),FRAMEKEY],3);save(fig,'R02_Kazan_frame_16x9')
fig,axs=two()
for ax,ids,m,title in zip(axs,[USE,VALUE],['o','D'],['а  Документированное использование','б  Прямо выраженная ценность']):
 sb(ax);objects(ax,ids,marker=m,ms=40);objects(ax,USE&VALUE,'#E5A93D','*',95);ax.set_title(title,fontsize=18,loc='left')
end(fig,[pointkey(COL['local'],'Использование'),pointkey(COL['local'],'Прямая ценность','D'),pointkey('#E5A93D','Оба основания','*'),FRAMEKEY],2);save(fig,'R03_Kazan_residents_16x9')
fig,axs=two();sb(axs[0]);resources(axs[0]);draw(axs[0],box(*urext),'none','#294653',.8,14,'--');axs[0].set_title('а  Ресурсы и расчётные связи',fontsize=18,loc='left');sb(axs[1],urext,('uritsky',));draw(axs[1],ur[0],'none',COL['potential'],1.8,9,'--');axs[1].plot(*np.asarray(ur[0].coords)[[0,-1]].T,'o',color=COL['potential'],ms=8);axs[1].set_title('б  Парк Урицкого: 13,7 мин по сети',fontsize=18,loc='left');end(fig,RKEY,2);save(fig,'R04_Kazan_conditions_16x9')
fig,axs=two()
for ax,ext,title,ids in zip(axs,[EXT,CENTER],['а  Обзор выборки','б  Центральная часть'],[('kremlin','uritsky','kaban'),('kremlin','blacklake','baumana')]):
 sb(ax,ext,ids);sectors(ax,parts_strict,ext);ax.set_title(title,fontsize=18,loc='left')
end(fig,[Patch(color=COL[z],label=LABEL[z])for z in COL]+[FRAMEKEY,COVKEY,Patch(facecolor='#F4F4F4',hatch='..',edgecolor='#C4C8CC',label='Признаки не зафиксированы в базе')],2);save(fig,'R05_Kazan_diagnosis_16x9')
fig,axs=two();sb(axs[0]);cells(axs[0],overhex,'#E6B75C');axs[0].set_title('а  Совпадение в одной ячейке',fontsize=18,loc='left');sb(axs[1]);objects(axs[1],OVERLAP,'#E6B75C',ms=40);axs[1].set_title('б  Совпадение по одному месту',fontsize=18,loc='left');end(fig,[Patch(color='#E6B75C',label='Оба признака в ячейке'),pointkey('#E6B75C','Оба основания у одного места'),FRAMEKEY,COVKEY],2);save(fig,'R06_Kazan_overlap_16x9')
fig=plt.figure(figsize=(16,9));ax=fig.add_axes([.025,.17,.95,.78]);sb(ax,BAUM,());draw(ax,OG['baumana'],'none','#65777B',1.8,9);label(ax,OG['baumana'],'Улица Баумана',size=18);end(fig,[Line2D([],[],color='#65777B',label='Улица — ориентир; точный участок в ответах не указан')],1);save(fig,'R07_Baumana_16x9')
for code,paint in [('R02',lambda ax:(cells(ax,tour,'#83BBD0'),cells(ax,connect,'#BDE4D9'))),('R05',lambda ax:sectors(ax))]:
 fig=plt.figure(figsize=(16,10));ax=fig.add_axes([0,0,1,1]);sb(ax,placeids=());paint(ax);p=OUT/(code+'_16x10_без_легенды.png');fig.savefig(p,dpi=160);plt.close(fig)
for i,name in [('L1_e7800561ab21','Ершова'),('uram','Урам'),('blacklake','Чёрное_озеро')]:
 ext=padbounds(OG[i],.3);fig=plt.figure(figsize=(16,9));ax=fig.add_axes([.025,.17,.95,.78]);sb(ax,ext,());cells(ax,{h for h in overhex if G[h].intersects(box(*ext))},'#F4DCAC');draw(ax,OG[i],'none','#D5A13C',1.8,12);label(ax,OG[i],OB[i]['name'],size=18);end(fig,[Patch(color='#F4DCAC',label='Туристские и местные основания в одной ячейке'),FRAMEKEY],2);save(fig,'Фрагмент_'+name+'_16x9')
print('Presentation recomposed in pastel palette with 38% transparency')
