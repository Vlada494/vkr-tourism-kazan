from pathlib import Path
# Reuse only the read-only setup and drawing functions; no old build script executes.
s=Path(__file__).with_name('build_materials.py').read_text(encoding='utf-8-sig');exec(s.split("for k,lab,c,m in [('O'")[0])
def barriers_new(ax):
 for f in S['layers']['barrier_lines']['features']:draw(ax,metric(f['geometry']),'none','#95624e',.7,8)
 cells(ax,{h for h,p in P.items()if p.get('network_break')is True},'#85788f')
 if 'lokomotiv'in OG:
  p=OG['lokomotiv'].representative_point();ax.scatter(p.x,p.y,s=85,c='#374b71',marker='v',edgecolor='white',linewidth=.6,zorder=12);ax.annotate('Купание: сезонное ограничение 05.08.2026',(p.x,p.y),xytext=(8,-15),textcoords='offset points',fontsize=10,zorder=30,bbox=dict(facecolor='white',edgecolor='none'))
sheet('08_restrictions_reserve','Резерв: препятствия, разрывы сети, сезонный режим',barriers_new,[Line2D([],[],color='#95624e',label='Физические линейные препятствия'),Patch(color='#85788f',label='Путь в графе не найден'),pointkey('#374b71','Купание: сезонное ограничение 05.08.2026','v'),framekey()],note='M21: купание у «Локомотива». Не относится автоматически к прогулкам и строительству. Текущий режим нужно обновить')
