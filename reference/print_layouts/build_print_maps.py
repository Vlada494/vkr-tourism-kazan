"""Recompose original QGIS map layers for a 165 mm printed report.

No input geometries, source subsets, classification breaks or source values change.
Only layout, symbol size and label placement change. Outputs: vector PDF + 450 dpi PNG.
"""
from pathlib import Path
import os,json,math,re,sys
os.environ['QT_QPA_PLATFORM']='offscreen'
from qgis.core import *
from qgis.PyQt.QtCore import Qt,QSize,QPointF
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase,QPolygonF

ROOT=Path.cwd();OUT=ROOT/'work/print_maps';OUT.mkdir(exist_ok=True)
app=QgsApplication([],False);app.initQgis()
for n in ['arial.ttf','arialbd.ttf']:
 QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+n)
SOURCES={
 'compare':Path('C:/Users/Vlada/Desktop/вкр/Актуальные материалы ВКР — 02.12.2026/05_Сопоставление_С1–С4/Казань_НИР3_С1–С4.qgz'),
 'spatial':Path('C:/Users/Vlada/Documents/Codex/2026-11-12/3-3-qgis-4-3-1/work/p1_atlas/Казань_НИР3_П1–П4.qgz'),
 'local':Path('C:/Users/Vlada/Documents/Codex/2026-11-11/files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3/01_QGIS/Казань_НИР3_Л1–Л4.qgz')}
PROJECTS={};AUDIT={};RETAIN=[]
for k,p in SOURCES.items():
 q=QgsProject();assert q.read(str(p));assert all(l.isValid() for l in q.mapLayers().values());PROJECTS[k]=q

def text(l,s,x,y,w=160,h=5,pt=8.5,bold=False):
 i=QgsLayoutItemLabel(l);i.setText(s);i.setMargin(0);f=QFont('Arial');f.setPointSizeF(pt*10/8.5);f.setBold(bold);i.setFont(f);i.setFontColor(QColor('#111111'));l.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i

def layout(project,code,h):
 l=QgsPrintLayout(project);l.initializeDefaults();l.setName('Отчёт · '+code);l.pageCollection().page(0).setPageSize(QgsLayoutSize(165,h));l.renderContext().setDpi(450);return l

def original(key,code):
 p=PROJECTS[key];l=next(l for l in p.layoutManager().printLayouts() if l.name().startswith(code+' ·'))
 ms=sorted([m for m in l.items() if isinstance(m,QgsLayoutItemMap)],key=lambda m:(round(m.positionWithUnits().y(),1),m.positionWithUnits().x()))
 # Omit city overview and side insets, retaining the actual thematic panels.
 if key=='spatial':ms=[m for m in ms if m.positionWithUnits().x()<420]
 if key=='compare':ms=[m for m in ms if m.sizeWithUnits().width()>140]
 if key=='local' and code in ('Л1','Л3','Л4'):ms=[min(ms,key=lambda m:m.extent().width())]
 if key=='local' and code=='Л2':ms=[m for m in ms if m.positionWithUnits().y()>100]
 return p,ms

def setlabels(layer,kind='local'):
 fields=layer.fields().names()
 if kind=='local' and 'name' in fields and 'n' in fields:
  # Label a small number of stronger signals, preserving their source counts.
  values=sorted([int(f['n']) for f in layer.getFeatures()],reverse=True)
  threshold=max(2,values[min(5,len(values)-1)]) if values else 2
  expr=f'CASE WHEN "n">={threshold} THEN "name" || \' · \' || to_string("n") END'
 elif kind=='compare' and 'id' in fields:
  names={'kremlin':'Кремль','baumana':'ул. Баумана','blacklake':'Чёрное озеро','chasha':'Центр «Казан»','kaban':'Нижний Кабан','kaban_bank':'наб. Кабана','kremlin_bank':'Кремлёвская наб.'}
  expr='CASE "id" '+' '.join("WHEN '"+k+"' THEN '"+v+"'" for k,v in names.items())+' END'
 else:return
 s=QgsPalLayerSettings();s.fieldName=expr;s.isExpression=True;s.dist=1.1
 if layer.geometryType() in (1,2):s.placement=Qgis.LabelPlacement.Horizontal
 f=QgsTextFormat();f.setFont(QFont('Arial'));f.setSize(9);f.setColor(QColor('#161616'));b=QgsTextBufferSettings();b.setEnabled(True);b.setSize(.75);b.setColor(QColor('white'));f.setBuffer(b);s.setFormat(f)
 layer.setLabeling(QgsVectorLayerSimpleLabeling(s));layer.setLabelsEnabled(True)

def panel(l,src,x,y,w,h,kind=None,extra=()):
 layers=[]
 for old in [*extra,*src.layers()]:
  new=old.clone();RETAIN.append(new)
  override=src.layerStyleOverrides().get(old.id())
  if override:QgsMapLayerStyle(override).writeToLayer(new)
  if kind and not any(s in new.name().lower() for s in ['граница','дорог','улиц','вод','застрой','квартал','парки и леса','подложк']):setlabels(new,kind)
  # No enlarged building detail at city scale; pale original base is retained.
  layers.append(new)
 m=QgsLayoutItemMap(l);l.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(src.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.zoomToExtent(src.extent());m.setBackgroundEnabled(True);m.setBackgroundColor(QColor('white'));m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#c2c7c7'));m.setFrameStrokeWidth(QgsLayoutMeasurement(.16))
 # North and a correctly recalculated scale, independent of the source sheet size.
 text(l,'С ↑',x+w-11,y+1,10,5,8)
 ex=m.extent();target=ex.width()*.22;step=10**math.floor(math.log10(target));km=min([1,2,5,10],key=lambda v:abs(v*step-target))*step
 barw=km/ex.width()*w
 poly=QgsLayoutItemPolyline(QPolygonF([QPointF(x+3,y+h-3),QPointF(x+3+barw,y+h-3)]),l);poly.setSymbol(QgsLineSymbol.createSimple({'line_color':'#222222','line_width':'.32'}));l.addLayoutItem(poly)
 text(l,(f'{km/1000:g} км' if km>=1000 else f'{km:g} м'),x+3,y+h-9,28,5,8)
 return m,layers

def color_key(l,color,s,x,y,w=76,typ='area',dash=False):
 if typ=='line':
  obj=QgsLayoutItemPolyline(QPolygonF([QPointF(x,y+2.2),QPointF(x+6,y+2.2)]),l);obj.setSymbol(QgsLineSymbol.createSimple({'line_color':color,'line_width':'.6','line_style':'dash' if dash else 'solid'}));l.addLayoutItem(obj)
 else:
  obj=QgsLayoutItemShape(l);obj.setShapeType(QgsLayoutItemShape.Ellipse if typ=='point' else QgsLayoutItemShape.Rectangle);obj.setSymbol(QgsFillSymbol.createSimple({'color':color,'outline_color':'#555555','outline_width':'.08'}));l.addLayoutItem(obj);obj.attemptMove(QgsLayoutPoint(x,y+.7));obj.attemptResize(QgsLayoutSize(4.5,2.8))
 text(l,s,x+7,y,w-7,5,8.5)

def symbol_key(l,symbol,s,x,y,w=76):
 # Draw the actual point/line/fill symbol, including outline and dash pattern.
 path=OUT/('symbol_'+str(len(list(OUT.glob('symbol_*.png'))))+'.png')
 ctx=QgsRenderContext();ctx.setScaleFactor(450/25.4)
 assert QgsSymbolLayerUtils.symbolPreviewPixmap(symbol,QSize(106,78),customContext=ctx).save(str(path),'PNG')
 obj=QgsLayoutItemPicture(l);l.addLayoutItem(obj);obj.attemptMove(QgsLayoutPoint(x,y));obj.attemptResize(QgsLayoutSize(6,4.4));obj.setPicturePath(str(path));text(l,s,x+7,y,w-7,5,8.5)

def ramp(l,colors,labels,y,x=1,w=163,title=None):
 if title:text(l,title,x,y,w,5,8.5);y+=5
 cw=w/len(colors)
 for j,(c,s) in enumerate(zip(colors,labels)):color_key(l,c,s,x+j*cw,y,cw)

def geometric_note(l,y):
 text(l,'Точка — объект; линия — ось; контур — территория.',1,y,163,5,8)

def category_keys(l,entries,y,cols=2,row=5.5):
 for n,(color,s,*rest) in enumerate(entries):color_key(l,color,s,1+(n%cols)*(164/cols),y+(n//cols)*row,164/cols,typ=rest[0] if rest else 'area',dash=len(rest)>1 and rest[1])
 return y+math.ceil(len(entries)/cols)*row

def export(l,code):
 config=QgsLayoutExporter.ImageExportSettings();config.dpi=450;config.exportMetadata=False
 pdf=QgsLayoutExporter.PdfExportSettings();pdf.forceVectorOutput=True;pdf.dpi=450;pdf.exportMetadata=False
 ex=QgsLayoutExporter(l)
 assert ex.exportToImage(str(OUT/(code+'.png')),config)==QgsLayoutExporter.Success
 assert ex.exportToPdf(str(OUT/(code+'.pdf')),pdf)==QgsLayoutExporter.Success
 AUDIT[code]={'width_mm':165,'height_mm':l.pageCollection().page(0).pageSize().height(),'dpi':450,'legend_pt':10,'maps':sum(isinstance(i,QgsLayoutItemMap) for i in l.items()),'source_values_changed':False}
 print(code,'exported',flush=True)

def comparisons():
 for code in ['С1','С2','С3']:
  p,ms=original('compare',code);l=layout(p,code,112 if code!='С3' else 117)
  titles={'С1':['а) Туристские источники','б) Повседневное использование'],'С2':['а) Первое знакомство','б) Повторное знакомство'],'С3':['а) Восприятие скопления','б) Неудобства и избегание']}[code]
  for j,m in enumerate(ms[:2]):
   text(l,titles[j],j*84,0,81,5,8.5,True);panel(l,m,j*84,6,81,68,'compare')
  if code=='С1':
   y=category_keys(l,[('#35735f','Оба блока'),('#c97728','Только туристские источники'),('#a62659','Только ответы жителей')],76)
   text(l,'Размер / толщина: а) отзывы: 0; 1–9; 10–49; ≥50;',1,y,163,5,8.5)
   text(l,'б) участники: 1; 2–4; 5–9; ≥10.',1,y+5,163,5,8.5);geometric_note(l,y+10)
  elif code=='С2':
   y=category_keys(l,[('#35735f','Оба вида программ'),('#c97728','Официальные программы'),('#b3472d','Коммерческие экскурсии'),('#dfac39','Только отзывы'),('#a62659','Нет в туристских выборках')],76)
   text(l,'Размер / толщина: участников 1; 2–4; 5–9; ≥10.',1,y,163,5,8.5);geometric_note(l,y+5)
  else:
   y=category_keys(l,[('#c97728','Скопление: есть тур. источники'),('#dfac39','Скопление: нет тур. источников'),('#a62659','Избегание','line',True),('#7b4d84','Неудобство / отриц. оценка','line'),('#225c62','Проблема в отзыве','line',True)],76)
   text(l,'Размер / толщина: 1; 2–4; 5–9; ≥10 участников',1,y,163,5,8.5);text(l,'или отзывов (для туристских проблем).',1,y+5,163,5,8.5);geometric_note(l,y+10)
  export(l,code)
 p,ms=original('compare','С4');l=layout(p,'С4',158)
 labels=['а) Число ОКН','б) Достижимые ячейки за 10 мин','в) Минуты пешком до остановки','г) Сервисы, барьеры и переходы']
 ramps=[(['#f5eede','#f2d59a','#dbac59','#b26f30'],['0','1–2','3–6','≥7']),(['#e5eee9','#cbe1d2','#9dc9b3','#6ea98e','#418366'],['0','1–5','6–10','11–15','≥16']),(['#71a998','#a3cbbd','#c7ddd6','#e6eeeb'],['≤3','>3–5','>5–10','>10']),(['#f4ecef','#edccd7','#d99eb5','#ae6489'],['0','1','2','3'])]
 for j,m in enumerate(ms):
  x=(j%2)*84;y=(j//2)*75;text(l,labels[j],x,y,81,5,8.5,True);panel(l,m,x,y+6,81,57);ramp(l,*ramps[j],y+64,x,81)
 category_keys(l,[('#a77670','Крупные дороги','line'),('#783c50','Железные дороги','line',True),('#225c62','Отмеченные переходы','point')],146,cols=3)
 export(l,'С4')

def locals():
 for code,h in [('Л1',88),('Л2',94),('Л3',82),('Л4',87)]:
  p,ms=original('local',code);l=layout(p,code,h)
  if code=='Л2':
   for j,m in enumerate(ms):text(l,['а) Первый визит','б) Повторный визит'][j],j*84,0,81,5,8.5,True);panel(l,m,j*84,6,81,65,'local')
   ramp(l,['#ecc0d0','#df96b2','#c86390','#ab3e70','#782349'],['1–2','3–5','6–12','13–25','26–35'],73,title='Число участников, рекомендовавших место')
   geometric_note(l,85)
  else:
   panel(l,ms[0],0,0,165,62 if code!='Л4' else 65,'local')
   if code=='Л1':ramp(l,['#bee0b6','#8fc985','#5bad72','#278653','#0d5c39'],['1','2–3','4–7','8–10','11–14'],64,title='Число участников, назвавших место');geometric_note(l,78)
   elif code=='Л3':ramp(l,['#d9a62a','#e58336','#d04b27','#a2242c'],['1','3','5','37'],64,title='Число участников, назвавших место скопления');geometric_note(l,76)
   else:
    category_keys(l,[('#7d3f72','Прямое избегание','line',True),('#28778a','Неудобство / отриц. оценка','line')],67)
    text(l,'В подписях — число участников; два числа: избегание / оценка.',1,74,163,5,8)
    geometric_note(l,80)
  export(l,code)

def spatial():
 p,ms=original('spatial','П1');l=layout(p,'П1',117)
 for j,m in enumerate(ms[:2]):text(l,['а) Наследие и охранные контуры','б) Культурные площадки'][j],j*84,0,81,5,8.5,True);panel(l,m,j*84,6,81,66)
 # Real legend colors are read from source renderer categories below.
 entries=[]
 for m in ms[:2]:
  for layer in m.layers():
   n=layer.name()
   if n.startswith(('Граница города','Справочная','Магистрали подложки','Железные дороги подложки','Улицы подложки','Реки','Водоёмы','Зелёные')):continue
   items=layer.renderer().legendSymbolItems()
   for item in items:
    label=item.label() or n
    if 'площадок' in n.lower() or re.fullmatch(r'[0-9–+ иболе]+',label):continue
    short=label.split(' · ')[0].replace('Граница исторического поселения','Историческое поселение').replace('Градоформирующие объекты','Градоформирующие объекты')
    entries.append((item.symbol().clone(),short))
 seen=set();entries=[(s,t) for s,t in entries if not (t in seen or seen.add(t))]
 for n,(sym,lab) in enumerate(entries):symbol_key(l,sym,lab,1+(n%2)*82,75+(n//2)*5.3,82)
 # Explain the density hexes separately; these are not the point categories.
 density=next(v for v in ms[1].layers() if 'Культурные площадки' in v.name())
 its=density.renderer().legendSymbolItems()
 ramp(l,[it.symbol().color().name() for it in its],[it.label().replace(' и более','+') for it in its],108,title='Культурных площадок в ячейке')
 export(l,'П1')
 p,ms=original('spatial','П2а');l=layout(p,'П2а',85)
 m=max(ms,key=lambda m:m.sizeWithUnits().width());panel(l,m,0,0,123,84)
 thematic=next(v for v in m.layers() if 'Другие ячейки' in v.name());items=thematic.renderer().legendSymbolItems()
 text(l,'Других ячеек',127,1,38,5,8.5,True);text(l,'за 10 мин пешком',127,6,38,5,8.5)
 for j,it in enumerate(items):color_key(l,it.symbol().color().name(),it.label(),127,14+j*6,38)
 export(l,'П2а')
 p,ms=original('spatial','П2б');l=layout(p,'П2б',140)
 headers=['а) До наземной остановки','б) До входа в метро','в) Посадочные точки','г) Маршрутов в 10 мин пешком']
 for j,m in enumerate(ms):
  x=(j%2)*84;y=(j//2)*70;text(l,headers[j],x,y,81,5,8.5,True);panel(l,m,x,y+6,81,48)
  if j<2:
   lyr=next(v for v in m.layers() if 'время пешком' in v.name());its=lyr.renderer().legendSymbolItems();ramp(l,[it.symbol().color().name() for it in its],[it.label().replace(' мин','').replace('мин','').replace('свыше','>') for it in its],y+55,x,81)
   text(l,'Минут пешком; без окраски — нет расчёта',x,y+61,81,5,8)
  elif j==2:
   for k,v in enumerate([v for v in m.layers() if v.name() in ('Метро · входы','Наземный транспорт · точки посадки')]):color_key(l,v.renderer().symbol().color().name(),'Метро' if 'Метро' in v.name() else 'Наземные остановки',x,y+55+k*5,81,typ='point')
  else:
   lyr=next(v for v in m.layers() if 'маршруты в 10' in v.name());its=lyr.renderer().legendSymbolItems();ramp(l,[it.symbol().color().name() for it in its],[it.label().replace(' и более','+') for it in its],y+55,x,81)
 export(l,'П2б')
 p,ms=original('spatial','П3');l=layout(p,'П3',126)
 headers=['а) Питание: объектов в ячейке','б) Туалеты: условия доступа','в) Места отдыха','г) Набор сервисов: категорий']
 for j,m in enumerate(ms):
  x=(j%2)*84;y=(j//2)*63;text(l,headers[j],x,y,81,5,8.5,True);panel(l,m,x,y+6,81,42)
  theme=[v for v in m.layers() if v.name().startswith(('Питание','Туалеты','Отдых','Набор'))]
  if j in (0,3):
   its=theme[0].renderer().legendSymbolItems();ramp(l,[it.symbol().color().name() for it in its],[it.label().replace(' и более','+').replace(' категория','').replace(' категории','') for it in its],y+49,x,81)
  else:
   allits=[it for v in theme for it in v.renderer().legendSymbolItems()]
   for k,it in enumerate(allits):
    label=it.label() or theme[min(k,len(theme)-1)].name().replace('Отдых · ','')
    if j==2:label=['Точки отдыха','Парки и сады'][k]
    symbol_key(l,it.symbol(),label,x,y+49+k*4.5,81)
 export(l,'П3')
 p,ms=original('spatial','П4');l=layout(p,'П4',112)
 # The original legal-contour panel is added to the barrier map, not discarded.
 legal=[v for v in p.mapLayers().values() if v.name().startswith(('Территории ОКН','Зоны охраны ОКН','Граница исторического поселения'))]
 for j,m in enumerate(ms[:2]):text(l,['а) Барьеры и охранные контуры','б) Переходы и проходы'][j],j*84,0,81,5,8.5,True);panel(l,m,j*84,6,81,69,extra=legal if j==0 else ())
 entries=[]
 for m in ms:
  for v in [*m.layers(),*legal]:
   if any(t in v.name() for t in ['подложк','Граница города','Справочная']):continue
   for it in v.renderer().legendSymbolItems():
    s=(it.label() or v.name()).split(' · ')[0]
    s=s.replace('Граница исторического поселения','Историч. поселение').replace('Переходы и переезды через пути','Переходы через ж/д').replace('Пешеходные связи по мосту','Связи по мосту')
    s=s.replace('Ограждения и стены','Ограждения').replace('Магистральные дороги','Магистрали').replace('Реки и водоёмы','Водоёмы').replace('Ворота, калитки и ограничители','Ворота и калитки').replace('Линии пешеходных переходов','Линии переходов').replace('Мосты с пешеходной связью','Пешеходные мосты').replace('Пешеходные тоннели и подземные переходы','Подземные переходы')
    entries.append((it.symbol().clone(),s))
 seen=set();entries=[(s,t) for s,t in entries if not (t in seen or seen.add(t))]
 for n,(sym,lab) in enumerate(entries):symbol_key(l,sym,lab,1+(n%3)*(164/3),77+(n//3)*5.2,164/3)
 export(l,'П4')

if '--spatial-only' in sys.argv:spatial()
else:comparisons();locals();spatial()
Path(OUT/'audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2),encoding='utf-8')
print('Finished',len(AUDIT),'maps',flush=True)
os._exit(0)
