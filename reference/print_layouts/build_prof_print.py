from pathlib import Path
srcpath=Path('C:/Users/Vlada/Documents/Codex/2026-12-11/new-chat-4/work/evaluate_profsoyuznaya_final.py')
src=srcpath.read_text(encoding='utf-8');ns={'__file__':str(srcpath)}
exec(src[:src.index('def side(')],ns)
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
DEST=Path.cwd()/'work/consultation_print'
def small_label(ax,p,s,offset=(10,10),size=9,color=ns['INK']):
 ax.annotate(s,(p.x,p.y),xytext=(offset[0]*.45,offset[1]*.45),textcoords='offset points',fontsize=10,color=color,bbox=dict(facecolor='white',edgecolor='none',alpha=.94,pad=1),arrowprops=dict(arrowstyle='-',color=color,lw=.4),zorder=30)
ns['label']=small_label
for detail,name,h in [(False,'prof_general',145),(True,'prof_detail',145)]:
 f=plt.figure(figsize=(165/25.4,h/25.4),facecolor='white');a=f.add_axes([0,.21,1,.79]);ns['drawmap'](a,ns['DETAIL'] if detail else ns['CLIP'],detail)
 for t in a.texts:t.set_fontsize(min(t.get_fontsize(),10))
 if not detail:
  for t in list(a.texts):
   if t.get_text()=='Баумана':t.remove()
 kk=[Patch(facecolor=ns['combo'][('influence','local')],edgecolor='#46535c',alpha=.35,label='Т + Л'),Patch(facecolor=ns['combo'][('influence','local','conflict')],edgecolor='#46535c',alpha=.35,label='Т + Л + К'),Line2D([],[],color=ns['PUR'],lw=1.5,label='Ось Профсоюзной'),Line2D([],[],color=ns['AMBER'],lw=1.5,ls='--',label='А, Б — участки высадки'),Line2D([],[],color=ns['CYAN'],lw=1.5,ls='--',label='В — схема прохода к Баумана')]
 f.legend(handles=kk,loc='lower left',bbox_to_anchor=(.01,.04),ncol=2,fontsize=10,frameon=False)
 f.text(.02,.012,'Т — туристское использование; Л — места горожан; К — затруднения.',fontsize=9)
 for ext in ['png','pdf','svg']:f.savefig(DEST/(name+'.'+ext),dpi=450)
 plt.close(f);print(name,flush=True)
