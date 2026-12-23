import sys,pathlib,json,math,warnings
warnings.filterwarnings('ignore',category=DeprecationWarning)
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
import shapely
from shapely.geometry import shape,Point,box
from shapely.ops import transform,unary_union
from pyproj import Transformer
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle

R=pathlib.Path.cwd();O=R/'outputs/Карта_задач_развития_каркаса_2026-12-11';A=json.loads((R/'work/development_tasks/payload.json').read_text(encoding='utf-8'));TG=json.loads((O/'Участки_задач.geojson').read_text(encoding='utf-8'))
T=Transformer.from_crs(4326,32639,always_xy=True).transform
TASK={t['id']:t for t in A['tasks']};G={f['properties']['id']:transform(T,shape(f['geometry']))for f in TG['features']}
COL=A['meta']['colors'];HG={f['properties']['hex_id']:(transform(T,shape(f['geometry'])),f['properties']['task_ids'])for f in A['cells']}
roads=[(transform(T,shape(f['geometry'])),f['properties']['kind'])for f in A['base']['roads']['features']];water=[transform(T,shape(f['geometry']))for f in A['base']['water']['features']];frame=unary_union([transform(T,shape(f['geometry']))for f in A['base']['boundary']['features']]);routes={f['properties']['task_id']:transform(T,shape(f['geometry']))for f in A['routes']}
def get(source):return next(t['id']for t in A['tasks']if t['source_id']==source)
prof=get('profsoyuznaya');gorky=get('gorky');mufke=get('KZN250_C1772_R24735');glad=get('KZN250_C1749_R24746');hl=get('L1_f99df9184671');ur=get('uritsky');link=get('LINK_03');market=get('moscow_market');kirov=get('kirov_dam');black=get('blacklake')
allarea=unary_union(list(G.values())).envelope.buffer(450)
bb=A['meta']['central_bounds'];central=transform(T,box(bb[0][1],bb[0][0],bb[1][1],bb[1][0]))
west=unary_union([G[glad],G[kirov],G[market]]).envelope.buffer(400)
north=unary_union([G[hl],G[ur],routes[link]]).envelope.buffer(400)
views=[('КАРТА ЗАДАЧ · ОБЗОР ВСЕЙ ВЫБОРКИ',allarea,[prof,glad,link],None),('ЦЕНТР · СОХРАНЕНИЕ И СОВМЕСТИМОСТЬ',central,[prof,gorky,black,mufke],[prof,gorky,mufke]),('ЗАПАДНЫЙ ФРАГМЕНТ · РЕСУРСЫ И ОБСЛУЖИВАНИЕ',west,[glad,kirov,market],[glad,kirov,market]),('СЕВЕРНЫЙ ФРАГМЕНТ · ПРОВЕРКА ПЕШЕЙ СВЯЗИ',north,[link,hl,ur],[link,hl,ur])]
pdfmetrics.registerFont(TTFont('Arial',r'C:\Windows\Fonts\arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold',r'C:\Windows\Fonts\arialbd.ttf'));pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
W,H=1500,1100;C=canvas.Canvas(str(O/'Карта_задач_и_примеры.pdf'),pagesize=(W,H));C.setTitle('Казань — отдельная карта задач развития каркаса')
def text(x,y,t,size=15,color='#243c43',bold=False):C.setFillColor(HexColor(color));C.setFont('ArialBold'if bold else'Arial',size);C.drawString(x,H-y,t)
def para(x,y,w,txt,size=16,leading=22):
 st=ParagraphStyle('p',fontName='Arial',fontSize=size,leading=leading,textColor=HexColor('#243c43'));p=Paragraph(txt,st);ww,hh=p.wrap(w,1500);p.drawOn(C,x,H-y-hh);return hh
def rect(x,y,w,h,fill,stroke=None,r=8):
 C.setFillColor(HexColor(fill));C.setStrokeColor(HexColor(stroke or fill));C.setLineWidth(.7);C.roundRect(x,H-y-h,w,h,r,fill=1,stroke=bool(stroke))
for page,(title,extent,labelids,cardids)in enumerate(views,1):
 C.setFillColor(HexColor('#f7f8f5'));C.rect(0,0,W,H,fill=1,stroke=0);text(32,44,title,25,bold=True);text(32,76,'Казань · карта 11.12.2026 · исходная база 10.12.2026 · граница и исходные зоны сохранены',16)
 text(32,105,'Цвет означает задачу. Контекстный гексагон не является границей участка; синие участки — условные кандидаты.',14,'#5b6d74')
 left,top,pw,ph=32,132,930,855;x0,y0,x1,y1=extent.bounds;sc=min(pw/(x1-x0),ph/(y1-y0));dx=left+(pw-(x1-x0)*sc)/2;dy=top+(ph-(y1-y0)*sc)/2
 def pt(x,y):return dx+(x-x0)*sc,dy+(y1-y)*sc
 def draw(g,fill=None,stroke=None,width=1,opacity=1,dash=False):
  if g.is_empty:return
  if g.geom_type in ['MultiPolygon','MultiLineString','GeometryCollection']:
   for q in g.geoms:draw(q,fill,stroke,width,opacity,dash)
   return
  if g.geom_type not in ['Polygon','LineString','LinearRing']:return
  rings=[g.exterior]+list(g.interiors)if g.geom_type=='Polygon'else[g];p=C.beginPath()
  for r in rings:
   xy=[pt(*a[:2])for a in r.coords];p.moveTo(xy[0][0],H-xy[0][1]);[p.lineTo(x,H-y)for x,y in xy[1:]]
   if g.geom_type=='Polygon':p.close()
  C.saveState();C.setFillColor(HexColor(fill or'#ffffff'));C.setStrokeColor(HexColor(stroke or'#ffffff'));C.setLineWidth(width);C.setFillAlpha(opacity);C.setStrokeAlpha(opacity);C.setDash([6,4]if dash else[]);C.drawPath(p,fill=bool(fill),stroke=bool(stroke),fillMode=0);C.restoreState()
 rect(left,top,pw,ph,'#eef2ed','#d3ded7')
 for g in water:
  if g.intersects(extent):draw(g.intersection(extent),'#cadfeb')
 for g,k in roads:
  if g.intersects(extent)and(page>1 or k in ['primary','secondary','trunk','tertiary']):draw(g.intersection(extent),None,'#c8d1cc',1 if k in ['primary','secondary','trunk']else .55,.85)
 for hid,(g,ids)in HG.items():
  if not ids or not g.intersects(extent):continue
  cats={TASK[i]['category']for i in ids};cat='conflict'if'conflict'in cats else'preserve'if'preserve'in cats else'connect';draw(g.intersection(extent),COL[cat],COL[cat],.7,.42)
 draw(frame.intersection(extent),None,'#344c54',1.3,.95,True)
 for i,g in routes.items():
  if g.intersects(extent):draw(g.intersection(extent),None,'#95651a'if TASK[i]['source_id']=='LINK_13'else COL['connect'],2.2,.95,True)
 for j,i in enumerate(labelids):
  t=TASK[i];q=transform(T,Point(t['point']));x,y=pt(q.x,q.y)
  if not extent.covers(q):continue
  C.setFillColor(HexColor('#ffffff'));C.setStrokeColor(HexColor(t['color']));C.setLineWidth(2);C.circle(x,H-y,6,fill=1,stroke=1)
  label=t['id'];bw=pdfmetrics.stringWidth(label,'ArialBold',13)+16;lx=min(left+pw-bw-10,max(left+10,x+12));ly=max(top+20,min(top+ph-15,y+(18 if j%2 else-17)));rect(lx,ly-16,bw,25,'#ffffff',t['color'],4);text(lx+8,ly+2,label,13,t['color'],True)
 # North and scale.
 text(left+15,top+30,'С',15,bold=True);C.setStrokeColor(HexColor('#243c43'));C.setLineWidth(2);C.line(left+21,H-top-65,left+21,H-top-40);C.line(left+21,H-top-40,left+17,H-top-48);C.line(left+21,H-top-40,left+25,H-top-48)
 dist=5000 if x1-x0>20000 else 1000 if x1-x0>7000 else 500;C.setLineWidth(4);C.line(left+20,H-top-ph+25,left+20+dist*sc,H-top-ph+25);text(left+20,top+ph-37,str(dist//1000)+' км'if dist>=1000 else str(dist)+' м',13)
 if cardids:
  y=135
  for i in cardids:
   t=TASK[i];a=t['actions'][:3]
   if t['subtype']=='resource':
    service=[x for x in t['actions']if 'модель не нашла'in x or 'подтвердить'in x and 'данные о доступности неполны'in x]
    if service:a=[t['actions'][1]]+service[:2]
   title2=t['id']+' · '+t['name'];lines='<b>'+title2+'</b><br/>'+('<br/>'.join('• '+x for x in a))
   # Size is measured before the background is drawn.
   st=ParagraphStyle('q',fontName='Arial',fontSize=14.2,leading=20);p=Paragraph(lines,st);ww,hh=p.wrap(450,1500);rect(987,y,480,hh+31,'#ffffff','#d4ddd7');para(1003,y+14,450,lines,14.2,20);y+=hh+47
  para(991,y+4,470,'Полные действия, основания и условия проверки для каждого участка — в интерактивной карте и CSV. Показанные карточки являются примерами, а не исчерпывающим перечнем.',13.5,19)
 else:
  rect(987,135,480,375,'#ffffff','#d4ddd7');text(1003,170,'Три группы задач',22,bold=True)
  yy=195
  for cat,num in [('preserve',48),('conflict',20),('connect',103)]:
   text(1004,yy+22,str(num),28,COL[cat],True);para(1060,yy,385,A['meta']['labels'][cat],17,24);yy+=75
  para(1003,430,449,'Подключение: 77 ресурсных ячеек, 22 короткие связки и 4 соединения компонентов. Задачи затрагивают 110 уникальных внешних ячеек.',15,21)
  rect(987,532,480,330,'#ffffff','#d4ddd7');text(1003,567,'Как читать карту',22,bold=True)
  para(1003,585,450,'171 запись задач не равна 171 будущему проекту: именованные места, ресурсные ячейки и связи имеют разный масштаб и могут перекрываться.<br/><br/>Красный цвет означает задачу проверки конкретной помехи. Источник указан в карточке; свойство ячейки не переносится на каждый её объект.<br/><br/>Синий цвет не расширяет границу автоматически. Сначала проверяются реальный проход, содержание посещения, режимы и обслуживание.',16,23)
 yy=1018;xx=32
 for cat,title3 in [('preserve','Сохранение использования'),('conflict','Проверка и устранение помех'),('connect','Кандидаты на подключение')]:
  rect(xx,yy-11,13,13,COL[cat],None,0);text(xx+20,yy+1,title3,13);xx+=pdfmetrics.stringWidth(title3,'Arial',13)+65
 text(32,1051,'При наложении нескольких задач показана задача проверки помех. Полный состав задач доступен по нажатию ячейки в карте.',12)
 text(32,1078,'Источник: сравнительный анализ 10.12.2026; локальные данные OSM 03.11.2026. Привязка — контекстные гексагоны, не проектные границы.',12)
 text(1450,1078,str(page),12);C.showPage()
C.save();print('PDF_SAVED',str(O/'Карта_задач_и_примеры.pdf'))
