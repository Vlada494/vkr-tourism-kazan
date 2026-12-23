import sys, pathlib, json, math, sqlite3, shutil, hashlib, warnings, html, csv, io, zipfile
warnings.filterwarnings('ignore', category=DeprecationWarning)
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
import shapely
from shapely.geometry import shape, mapping, Point, LineString, Polygon, box
from shapely.ops import transform, unary_union
from pyproj import Transformer
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle

R=pathlib.Path.cwd(); O=R/'outputs/Карта_апробации_Аэромост'; O.mkdir(exist_ok=True)
SRC=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки')
D=json.loads((SRC/'data.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
T=Transformer.from_crs(4326,32639,always_xy=True).transform
Ti=Transformer.from_crs(32639,4326,always_xy=True).transform
COL={'influence':'#557D96','potential':'#4C8D7D','local':'#C39132','conflict':'#B75F50','restriction':'#7D8193'}
LAB={'influence':'Туристское использование','potential':'Потенциал','local':'Места горожан','conflict':'Конфликты','restriction':'Ограничения'}
P='#753FC0'; INK='#213944'
S=json.loads((R/'work/aeromost/scenario_network.json').read_text(encoding='utf-8'))
A=json.loads((R/'work/aeromost/access_scenario.json').read_text(encoding='utf-8'))
stations=json.loads(json.dumps(S['stations']))
names=['Парк Горького / Корстон','Урам / Подлужная','Ак Барс Арена']
roles=['Посадка и высадка; связь парка с набережной и правым берегом.','Посадка, высадка и пересадка между двумя участками.','Посадка и высадка; доступ к стадиону с левого берега.']
issues=[
 'Местные прогулки и туристское использование совмещены. Очередь может пересечь прогулочный путь; её фактическое размещение неизвестно.',
 'В контексте Урама у 5 из 6 ячеек остановка дальше 10 минут пешком. Посадка на канатку не сокращает сам подход от остановки.',
 'В контексте арены место отдыха подтверждено лишь для 1 из 10 ячеек. Открытый туалет не подтверждён; доступ вне матчей требует проверки.'
]
actions=[
 'Вход и очередь вынести из сквозной прогулочной связи. Сохранить проход через парк без билета; показать подход от остановки без ступеней.',
 'Связать вход с остановкой и набережной через Подлужную. Развести пересадку, очередь и спортивные траектории Урама.',
 'Показать открытый маршрут от высадки, места сидения и туалет с режимом доступа. Раскрыть программу правого берега в дни без матчей.'
]
ghex={f['properties']['hex_id']:transform(T,shape(f['geometry'])) for f in D['hexes']['features']}
F={f['properties']['hex_id']:f for f in D['hexes']['features']}
for i,s in enumerate(stations):
 s.update(name=names[i],role=roles[i],remaining_problem=issues[i],design_action=actions[i],position_status='Ориентировочная аналитическая точка по ориентирам и чертежам 2023 года; не координаты входа и не граница станции',point=transform(T,Point(s['lon'],s['lat'])))
 s['hex_id']=next(k for k,g in ghex.items() if g.covers(s['point']))
line=LineString([s['point'] for s in stations]); x0,y0,x1,y1=line.bounds
clip=box(x0-950,y0-450,x1+950,y1+500); x0,y0,x1,y1=clip.bounds
# Continue exactly the existing regular grid only where the schematic line lacks source coverage.
ref=ghex['KZN250_C1699_R24753'].centroid
step=250*math.sqrt(3)/2; xo=ref.x-1699*step
new={}
for c in range(math.floor((x0-xo)/step)-1,math.ceil((x1-xo)/step)+1):
 for r in range(math.floor(y0/250)-1,math.ceil(y1/250)+2):
  hid=f'KZN250_C{c}_R{r}'
  if hid in F: continue
  cx=xo+c*step; cy=r*250-125*(c%2); rad=250/math.sqrt(3)
  g=Polygon([(cx+rad*math.cos(j*math.pi/3),cy+rad*math.sin(j*math.pi/3)) for j in range(6)])
  if g.intersects(line):new[hid]=g
allg=ghex|new; selected={k:g for k,g in allg.items() if g.intersects(clip)}
air={k for k,g in selected.items() if g.intersects(line)}
for s in stations: air.add(s['hex_id'])
features=[]; data={}
for hid,g in selected.items():
 orig=F.get(hid); props=orig['properties'] if orig else None
 ss=[s for s in stations if s['hex_id']==hid]; onair=hid in air
 p=dict(hex_id=hid,source_classified=bool(orig),baseline_zone_types=props['zone_types'] if orig else None,
        scenario_zone_types=props['zone_types'] if orig else None,zone_change=False,
        in_framework=props['in_framework'] if orig else None,
        project_role='station' if ss else 'aerial_transit' if onair else None,
        station_ids=[s['id'] for s in ss],project_functions=(['Пассажирская транспортная станция']+(['Пересадка'] if any(s['id']=='S2' for s in ss) else [])+['Доступ к туристским объектам'] if ss else ['Воздушный пассажирский транзит; панорамная поездка'] if onair else []),
        ground_destination_added=bool(ss),project_status='planned_scenario' if onair else None,
        geometry_status='Ориентировочная точка / схематичная связь; пересечение не является пятном строительства' if onair else None,
        service_availability=props.get('service_availability') if props else None,
        source_walk_stop_min=props.get('walk_stop_min') if props else None,
        source_approach_difficulty=props.get('approach_difficulty') if props else None,
        conflict_sources=[D['objects'][a]['name'] for a in props.get('conflict_object_ids',[])] if props else [],
        remaining_problems=[s['remaining_problem'] for s in ss],design_actions=[s['design_action'] for s in ss])
 p['access_30min_scenario']=A['cells'].get(hid,dict(status='outside_baseline_classification',before=None,after=None,gained=None))
 p['interpretation']=('Функция станции добавлена как проектная; существующие зоны сохранены.' if ss else 'Кабины проходят над ячейкой. Это не новый наземный туристский объект и не пешеходный переход.' if onair else 'Исходная ячейка; прямое проектное вмешательство не задано.')
 features.append(dict(type='Feature',geometry=mapping(transform(Ti,g)),properties=(dict(props)|p if props else p))); data[hid]=p
def savej(name,obj): (O/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
savej('Гексагоны_апробации.geojson',dict(type='FeatureCollection',features=features))
savej('Станции_и_схематичная_связь.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',geometry=mapping(Point(s['lon'],s['lat'])),properties={k:v for k,v in s.items() if k!='point'}) for s in stations]+[dict(type='Feature',geometry=mapping(transform(Ti,line)),properties=dict(id='schematic_link',geometry_status='Схематичное соединение ориентировочных точек, не геопривязанная проектная ось',function='Воздушная пассажирская и туристско-экскурсионная связь',project_length_m=2854.86,schematic_length_m=round(line.length,1)))]))
with (O/'Функции_и_решения_по_ячейкам.csv').open('w',encoding='utf-8-sig',newline='') as f:
 keys=['hex_id','source_classified','baseline_zone_types','scenario_zone_types','zone_change','project_role','station_ids','project_functions','remaining_problems','design_actions'];w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
 for p in data.values():w.writerow({k:' | '.join(p[k]) if isinstance(p[k],list) else p[k] for k in keys})
summary=dict(source_cells=len(F),crop_source_cells=sum(k in F for k in selected),station_cells=3,schematic_link_cells=len(air),new_project_only_cells=len(new),existing_link_cells=len(air)-len(new),reclassified_source_cells=0,access_30min_calculated_cells=A['calculated_cells'],access_30min_improved_cells=A['improved_cells'],access_30min_no_anchor_cells=A['no_anchor_cells'],
             schematic_geometry=True,exact_project_boundaries=False,walk_network=S,
             scenario=dict(onboard_min=12,waiting_min=5,transfer_min=2,total_min=19,mode='Проверочный сценарий для С1–С3, не прогноз. Дополнительно к нему нужны реальные подходы к входам; 12 минут выбраны аналитиком из-за несогласованных времён в ППТ.'),
             source_map_unchanged=True)
savej('Расчёт_апробации.json',summary)
savej('Доступность_30мин_сценарий.json',A)
pdfmetrics.registerFont(TTFont('Arial',r'C:\Windows\Fonts\arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold',r'C:\Windows\Fonts\arialbd.ttf'))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
CW,CH=1500,1100
C=canvas.Canvas(str(O/'Карта_апробации_Аэромост.pdf'),pagesize=(CW,CH));C.setTitle('Аэромост — карта апробации метода')
SVG=[]
def text(x,y,t,size=15,color=INK,bold=False):
 C.setFillColor(HexColor(color));C.setFont('ArialBold' if bold else 'Arial',size);C.drawString(x,CH-y,t)
 SVG.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}">{html.escape(t)}</text>')
def rect(x,y,w,h,fill='#ffffff',stroke=None,r=0):
 C.setFillColor(HexColor(fill));C.setStrokeColor(HexColor(stroke or fill));C.setLineWidth(.7);C.roundRect(x,CH-y-h,w,h,r,fill=1,stroke=bool(stroke))
 SVG.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke or fill}"/>')
def para(x,y,w,txt,size=16,leading=23,color=INK,bold=False):
 st=ParagraphStyle('a',fontName='ArialBold' if bold else 'Arial',fontSize=size,leading=leading,textColor=HexColor(color));p=Paragraph(txt,st);ww,hh=p.wrap(w,1000);p.drawOn(C,x,CH-y-hh)
 # Text-rich side panel is HTML in the interactive edition; SVG export uses a foreignObject for web viewing.
 SVG.append(f'<foreignObject x="{x}" y="{y}" width="{w}" height="{hh+4}"><div xmlns="http://www.w3.org/1999/xhtml" style="font:{size}px/{leading}px Arial;color:{color}">{txt}</div></foreignObject>')
 return hh
def line2(x,y,xx,yy,col=INK,width=1,dash=False):
 C.setStrokeColor(HexColor(col));C.setLineWidth(width);C.setDash([7,5] if dash else []);C.line(x,CH-y,xx,CH-yy);C.setDash([])
 SVG.append(f'<path d="M{x},{y} L{xx},{yy}" fill="none" stroke="{col}" stroke-width="{width}"'+(' stroke-dasharray="7 5"' if dash else '')+'/>')
left,top,pw,ph=35,135,820,855
scale=min(pw/(x1-x0),ph/(y1-y0));dx=left+(pw-(x1-x0)*scale)/2;dy=top+(ph-(y1-y0)*scale)/2
def pt(x,y):return dx+(x-x0)*scale,dy+(y1-y)*scale
def geom(g,fill=None,stroke=None,width=1,alpha=1,extra='',dash=False):
 if g.is_empty:return
 if g.geom_type in ['MultiPolygon','MultiLineString','GeometryCollection']:
  for gg in g.geoms:geom(gg,fill,stroke,width,alpha,extra,dash)
  return
 if g.geom_type not in ['Polygon','LineString','LinearRing']:return
 rings=[g.exterior]+list(g.interiors) if g.geom_type=='Polygon' else [g]
 path=C.beginPath(); svg=[]
 for ring in rings:
  coords=[pt(*a[:2]) for a in ring.coords];path.moveTo(coords[0][0],CH-coords[0][1]);[path.lineTo(x,CH-y) for x,y in coords[1:]]
  if g.geom_type=='Polygon':path.close()
  svg.append('M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in coords)+(' Z' if g.geom_type=='Polygon' else ''))
 C.saveState();C.setFillColor(HexColor(fill or '#ffffff'));C.setStrokeColor(HexColor(stroke or '#ffffff'));C.setLineWidth(width);C.setFillAlpha(alpha);C.setStrokeAlpha(alpha);C.setDash([6,4] if dash else []);C.drawPath(path,stroke=bool(stroke),fill=bool(fill),fillMode=0);C.restoreState()
 SVG.append(f'<path d="{" ".join(svg)}" fill="{fill or "none"}" fill-rule="evenodd" stroke="{stroke or "none"}" stroke-width="{width}" opacity="{alpha}" {extra}'+(' stroke-dasharray="6 4"' if dash else '')+'/>')
rect(0,0,CW,CH,'#f7f8f5');text(35,45,'АЭРОМОСТ · КАРТА АПРОБАЦИИ МЕТОДА',29,bold=True)
text(35,77,'Существующие зоны + проектные функции трёх станций. Казань · 10.12.2026',17)
text(35,105,'Положение станций ориентировочное; линия схематичная. Основа — опубликованная планировочная редакция 2023 года.',14,'#63517a')
rect(left,top,pw,ph,'#eef2ed','#d7dedb',12)
startmap=len(SVG)
for f in D['water']['features']:
 g=transform(T,shape(f['geometry']))
 if g.intersects(clip):geom(g.intersection(clip),'#cfE4ee')
for hid,g in selected.items():
 if hid not in F:geom(g.intersection(clip),'#f4f1f8','#b9a2d0',.7,1,extra='class="project-grid"',dash=True);continue
 for zp in F[hid]['properties'].get('zone_parts',[]):geom(transform(T,shape(zp['geometry'])).intersection(clip),COL[zp['zone']],alpha=.68)
 geom(g.intersection(clip),None,'#ffffff',.65)
con=sqlite3.connect(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
for b,kind in con.execute('select a.geom,a.kind from roads_all a join rtree_roads_all_geom r on a.fid=r.id where r.minx<=? and r.maxx>=? and r.miny<=? and r.maxy>=?',(x1,x0,y1,y0)):
 if kind not in ['primary','secondary','trunk','tertiary','residential','pedestrian']:continue
 g=shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:]).intersection(clip);geom(g,None,'#ffffff',1.8 if kind in ['primary','secondary','trunk'] else .65,.8)
con.close()
for f in D['boundary']['features']:geom(transform(T,shape(f['geometry'])).intersection(clip),None,'#213944',1.6,.65)
for oid in ['gorky','uram','arena']:
 g=transform(T,shape(D['objects'][oid]['geometry']));geom(g.intersection(clip),None,'#314b50',1.9)
for hid,g in selected.items():geom(g.intersection(clip),None,'#314b50',0,0,extra=f'class="hexhit" data-id="{hid}" style="pointer-events:all;cursor:pointer"')
base_end=len(SVG)
SVG.append('<g id="access" style="display:none" pointer-events="none">')
access_start=len(SVG)
for hid,v in A['cells'].items():
 if not v['gained'] or hid not in selected:continue
 # Indicator badges are kept out of the static map; they can be switched on in the web edition.
 x,y=pt(selected[hid].centroid.x,selected[hid].centroid.y)
 SVG.append(f'<rect x="{x-13}" y="{y-10}" width="26" height="20" rx="8" fill="white" stroke="{P}"/><text x="{x-8}" y="{y+4}" font-size="12" font-weight="700" fill="{P}">+{len(v["gained"])}</text>')
SVG.append('</g>')
# Project cells get an additional border and T marker; the five source colours stay intact.
SVG.append('<g id="project">')
for hid in air:
 geom(selected[hid].intersection(clip),None,P,1.8,.85)
 if any(s['hex_id']==hid for s in stations):continue
 x,y=pt(selected[hid].centroid.x,selected[hid].centroid.y);text(x-4,y+4,'Т',12,P,True)
geom(line,None,'#ffffff',8);geom(line,None,P,4,dash=True)
for i,s in enumerate(stations):
 x,y=pt(s['point'].x,s['point'].y)
 C.setFillColor(HexColor('#ffffff'));C.setStrokeColor(HexColor(P));C.setLineWidth(4);C.circle(x,CH-y,15,stroke=1,fill=1)
 SVG.append(f'<circle cx="{x}" cy="{y}" r="15" fill="white" stroke="{P}" stroke-width="4" class="station" data-id="{s["hex_id"]}" style="cursor:pointer"/>')
 text(x-4.3,y+5,str(i+1),14,P,True)
 lx=x-300;ly=y-17
 rect(lx,ly,270,42,'#ffffff',P,6);text(lx+12,ly+26,f'С{i+1} · {s["name"]}',15,P,True);line2(lx+270,ly+21,x-17,y,P,1.2)
SVG.append('</g>')
map_end=len(SVG)
# Map furniture and key
text(75,175,'С',17,bold=True);line2(81,215,81,185,width=2);line2(81,185,76,195,width=2);line2(81,185,86,195,width=2)
line2(75,960,75+500*scale,960,width=4);text(75,948,'500 м',13)
x=35
for z in COL:
 rect(x,1018,13,13,COL[z]);text(x+20,1030,LAB[z],12);x+=len(LAB[z])*6.6+38
text(35,1058,'Фиолетовый контур и «Т» — проектная транспортная функция; пунктир — воздушная связь.',13,P)
text(35,1080,'Тонкий тёмный контур — исходный каркас. Пунктирные ячейки вне исходной карты не имеют исходного класса.',12)
for i,s in enumerate(stations):
 y=137+i*247;rect(890,y,575,231,'#ffffff','#d8dfdf',10);text(908,y+30,f'С{i+1} · {s["name"]}',21,P,True)
 p=data[s['hex_id']];zz=' + '.join(LAB[z] for z in p['baseline_zone_types']);para(908,y+44,537,f'<b>Исходно:</b> {zz}.',14,19)
 para(908,y+79,537,f'<b>Добавляем:</b> {s["role"]}',15,21)
 para(908,y+130,537,f'<b>Решение:</b> {s["design_action"]}',15,21)
rect(890,897,575,184,'#efe8f8',None,10)
text(908,927,'Что меняется в каркасе',21,P,True)
para(908,940,537,f'Появляются 3 проектных узла и связь между берегами. В исходных зонах перекрашено <b>0 ячеек</b>. В сценарии 30 минут достижимость узлов улучшается в <b>{A["improved_cells"]} из {A["calculated_cells"]}</b> рассчитанных ячеек. Это отдельный транспортный показатель.',15,22)
fullsvg='<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1100" viewBox="0 0 1500 1100"><style>text{font-family:Arial,sans-serif}</style>'+''.join(SVG)+'</svg>'
# Export map SVG without foreignObject side cards to avoid incompatible vector viewers. PDF carries the complete cards.
mapsvg='<svg xmlns="http://www.w3.org/2000/svg" width="890" height="1100" viewBox="0 0 890 1100"><style>text{font-family:Arial,sans-serif}.hexhit{display:none}</style>'+''.join(SVG[:startmap])+''.join(SVG[startmap:map_end])+''.join(SVG[map_end:map_end+18])+'</svg>'
# The web edition uses all map geometry only, with native HTML cards.
mapcontent=''.join(SVG[startmap:base_end])+''.join(SVG[base_end:map_end])
mapdoc=f'<svg id="map" xmlns="http://www.w3.org/2000/svg" viewBox="35 135 820 855" role="img" aria-label="Карта зон и трёх станций"><style>text{{font-family:Arial,sans-serif}}.hexhit:hover{{opacity:1;stroke:#182f3a;stroke-width:3;fill:#fff;fill-opacity:.15}}</style><g id="view">{mapcontent}</g></svg>'
C.showPage();SVG=[]
rect(0,0,CW,CH,'#f7f8f5');text(45,50,'РЕЗУЛЬТАТ АПРОБАЦИИ: СВЯЗЬ ПОЯВЛЯЕТСЯ, ЛОКАЛЬНЫЕ ЗАДАЧИ ОСТАЮТСЯ',26,bold=True)
y=90
rows=[
 ('Перемещение между узлами', 'Для ориентировочных точек С1–С3: около 4,9 км / 66 минут пешком по графу с прямыми привязками. Проверочный вариант канатки: 12 минут поездки + 5 ожидания + 2 пересадки = 19 минут между узлами. Условная разница около 47 минут. В 64 из 108 рассчитанных ячеек становится достижим хотя бы один дополнительный узел за 30 минут; в 6 ячейках нет узла графа для расчёта. Реальные входы, режим работы и тариф не заданы; сравнение с автобусом не выполнено.'),
 ('Почему существующие зоны не перекрашены', 'Исходное туристское использование фиксируется маршрутами и отзывами, местный слой — свидетельствами жителей, конфликты — конкретными источниками. Планируемая станция не создаёт этих фактов. Потенциал в действующем методе связан с пешеходной сетью; воздушное ребро не подменяет 10–15 минут пешком.'),
 ('С1: совместимость с местным использованием', 'Канатка даёт новую связь, но не подтверждает совместимость очереди с прогулками. Требование: отдельная площадка ожидания и непрерывный проход через парк; затем проверка по точному плану. Данных для присвоения нового конфликта нет.'),
 ('С2: подход и пересадка', 'В существующем контексте 5 из 6 ячеек дальше 10 минут пешком от остановки. Подвоз по воздуху может улучшить прибытие с других станций, но путь с улицы и остановки остаётся самостоятельной задачей. Требование: показать вход, переход через Подлужную и развести пассажиров со спортивными маршрутами.'),
 ('С3: обслуживание в обычный день', 'Место отдыха подтверждено для 1 из 10 контекстных ячеек; у всех трёх контекстов нет подтверждённого открытого туалета в принятом охвате. Требование: открытые сервисы, места ожидания и программа посещения без матча. Площади вокзала не доказывают наличие кафе, музея или туристского центра.'),
 ('Водный барьер и ограничения', 'Канатка добавляет зависящий от эксплуатации способ переправы. Она не создаёт непрерывный пешеходный переход через Казанку и не снимает режимы природных территорий. Проход линии над ячейкой не означает наземное освоение или локализацию опоры.'),
 ('Какие изменения можно проверить повторным расчётом', 'После получения актуальных входов: маршрут от остановки, доступ без ступеней, открытый туалет и место отдыха. Если проект добавит эти элементы и доступ подтверждён, меняются соответствующие сервисные показатели. Новые маршруты и отзывы после открытия могут изменить туристский слой. Сейчас это условия проверки, а не достигнутые эффекты.')
]
for title,body in rows:
 text(45,y+22,title,20,P,True);hh=para(45,y+34,1395,body,17,24);y+=hh+65
para(45,1004,1395,'Источники: неизменённая карта зон 10.12.2026; направленный пешеходный граф OSM 03.11.2026, 75 м/мин; опубликованный проект ППТ/ПМТ 2023 года; официальное уведомление об обсуждениях 2024 года. Привязка точек выполнена аналитически по ориентирам. Координаты не являются проектными.',13,18)
C.save()

HTML=r'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Аэромост — карта апробации метода</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f3;color:#213944;font:16px/1.5 Arial,sans-serif}header{padding:22px 28px 14px;border-bottom:1px solid #d5ded9;background:white}h1{font-size:27px;margin:0 0 8px}p{margin:8px 0}.note{font-size:14px;color:#625775}button{font:inherit;background:white;border:1px solid #b5c3c4;border-radius:8px;padding:8px 12px;cursor:pointer}button.active{background:#753fc0;color:white;border-color:#753fc0}button:focus-visible{outline:3px solid #213944}.layout{display:grid;grid-template-columns:minmax(500px,1.25fr) minmax(400px,1fr);gap:18px;padding:18px 28px}.mapbox{position:sticky;top:10px;align-self:start;background:#eef2ed;border:1px solid #cfdad5;border-radius:12px;overflow:hidden}#map{display:block;width:100%;height:min(78vh,1000px);touch-action:none}nav{display:flex;flex-wrap:wrap;gap:7px;padding:12px;background:white}.legend{display:flex;gap:10px;flex-wrap:wrap;padding:10px 14px;font-size:12px;background:white}.swatch{display:inline-block;width:11px;height:11px;margin-right:5px}.card{background:white;border:1px solid #d6dfdb;border-radius:12px;margin:0 0 15px;padding:18px}h2{font-size:20px;margin:0 0 8px;color:#753fc0}h3{font-size:17px;margin:15px 0 5px}.badge{display:inline-block;font-size:12px;background:#efe8f8;color:#61369a;padding:3px 7px;border-radius:5px}small{font-size:13px;color:#52666b}label{display:block;margin:10px 0}input{vertical-align:middle;width:45%}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:7px;border-bottom:1px solid #dce2df}a{color:#61369a}footer{padding:15px 28px 35px;font-size:13px}#selected{border:2px solid #753fc0}#project{pointer-events:none}#project .station{pointer-events:all}.station:hover{fill:#eee4fa}@media(max-width:950px){.layout{grid-template-columns:1fr;padding:12px}.mapbox{position:relative;top:0}#map{height:65vh}header{padding:18px}}@media print{.layout{display:block}.mapbox{position:static}nav{display:none}#map{height:900px}.card{break-inside:avoid}input{display:none}}
</style></head><body><header><h1>Аэромост · карта апробации метода</h1><p>Три проектные станции, транспортная связь и решения по существующим зонам туристского каркаса Казани.</p><p class="note">Станции привязаны ориентировочно по опубликованной редакции 2023 года. Соединяющая линия — схема, а не точная проектная ось. Исходная карта сохранена отдельно.</p></header><main class="layout"><section class="mapbox"><nav><button id="before">Исходные зоны</button><button id="after" class="active">С проектными функциями</button><button id="accessbtn">Эффект за 30 мин</button><button id="reset">Весь фрагмент</button><button id="zin" aria-label="Увеличить">+</button><button id="zout" aria-label="Уменьшить">−</button></nav>__MAP__<div class="legend">__LEGEND__<span style="color:#753fc0">○ Станции · пунктир — воздушная связь · Т — транспортная функция</span></div><div style="padding:8px 14px;background:white;font-size:13px">Нажмите гексагон или станцию. Колесо — масштаб, перетаскивание фона — перемещение. Сектора показывают сочетание признаков, а не долю функции.</div></section><aside><section id="selected" class="card" aria-live="polite"></section><div id="stations"></div><section class="card"><h2>Доступность узлов за 30 минут</h2><p><b>64 из 108 рассчитанных ячеек</b> получают доступ хотя бы к одному дополнительному узлу. Для 6 ячеек без узла пешеходной сети расчёт не выполнен.</p><p>Кнопка «Эффект за 30 мин» показывает метки +1 / +2 — сколько дополнительных узлов можно достичь из ячейки. Это отдельный показатель, а не смена зоны. Сравниваются те же ориентировочные точки до и после добавления воздушных связей.</p><small>Зафиксировано: 12 минут поездки С1–С3, разделение времени участков пропорционально их длине, 5 минут ожидания при посадке, 2 минуты на пересадку при сквозном проезде через С2. Внутри ячейки — узел сети, ближайший к центру. Ползунки ниже не пересчитывают этот пространственный слой.</small></section><section class="card"><h2>Проверка транспортного эффекта</h2><p>Между ориентировочными точками С1 и С3: <b>около 66 минут пешком</b> по сети модели (4,9 км с прямыми привязками к узлам).</p><p>Проверьте условный вариант работы канатки:</p><label>Поездка <input id="ride" type="range" min="10" max="15" value="12" step="1"> <output id="rideval"></output> мин</label><label>Ожидание <input id="wait" type="range" min="0" max="20" value="5" step="1"> <output id="waitval"></output> мин</label><label>Пересадка <input id="transfer" type="range" min="0" max="10" value="2" step="1"> <output id="transferval"></output> мин</label><p id="effect"></p><small>Это проверочный сценарий между узлами, не прогноз. Подходы к реальным входам не известны. Сравнение с автобусом не выполнено. В ППТ несогласованно записаны общее и участковые времена; 12 минут выбраны для сценария аналитиком. Пешеходный граф: 03.11.2026, 75 м/мин, без задержек, уклонов и штрафа за ступени. Прямые привязки точек к графу 24–78 м не подтверждены как проходы.</small></section><section class="card"><h2>Что меняется в зонировании</h2><table><tr><td>Перекрашено исходных ячеек</td><th>0</th></tr><tr><td>Проектные станции</td><th>3</th></tr><tr><td>Ячейки, пересечённые схемой связи</td><th>__AIR__</th></tr><tr><td>Из них вне исходной классификации</td><th>__NEW__</th></tr></table><p>Добавлен проектный транспортный слой. Воздушный транзит не создаёт наземный туристский объект в каждом гексагоне. Новые ячейки показывают географию связи, а не новую подтверждённую зону.</p><p>Канатка не заменяет пешеходную сеть в правиле потенциала 10–15 минут и не отменяет водный барьер для ходьбы. Местное использование, туристские отзывы, конфликты и ограничения от появления проектной линии не исчезают.</p></section><section class="card"><h2>Что даст реальное изменение показателей</h2><p>У С2 — подтверждённый удобный подход от остановки. У С3 — открытые места отдыха и туалет, маршрут и программа вне матчей. У С1 — совместимое с прогулками размещение входа и очереди. Наличие этих решений проверяется по плану и режимам доступа, затем сервис и подходы пересчитываются.</p><p>В исходных трёх контекстах открытый туалет в принятом охвате не подтверждён. Это пробел данных и обслуживания, а не доказательство физического отсутствия туалетов.</p></section></aside></main><footer><p><a href="Исходная_карта_зон_без_изменений.html">Открыть сохранённую исходную карту</a> · <a href="Карта_апробации_Аэромост.pdf">Карта и результаты в PDF</a> · <a href="Гексагоны_апробации.geojson">Гексагоны для ГИС</a> · <a href="Станции_и_схематичная_связь.geojson">Станции и линия</a></p><p>Проект: <a href="https://anticorruption.tatarstan.ru/rus/file/corrupt/corrupt_381161.docx">официальная публикация ППТ/ПМТ 2023</a>; <a href="https://eco.tatarstan.ru/file/pub/pub_4309529.docx">уведомление 2024</a>. Чертежи и исходники приложены в папке «Источники». Основа зон: последняя локальная карта от 10.12.2026. Схематическая геометрия может измениться при точной привязке; подсчёт затронутых ячеек не является площадью строительства.</p></footer><script>
const cells=__DATA__, stations=__STATIONS__, labels=__LABELS__;
const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function show(id){const p=cells[id];if(!p)return;const av=p.service_availability;const services=av?Object.entries({food:'Питание',wc:'Открытый туалет',rest:'Место отдыха',stop:'Остановка'}).map(([k,n])=>n+': '+(av[k]===true?'подтверждено до 10 минут':av[k]===false?'не найдено до 10 минут':'доступ не подтверждён')).join('<br>'): 'Исходные сервисные показатели не рассчитаны';$('selected').innerHTML='<span class="badge">'+esc(id)+'</span><h2 style="margin-top:10px">'+(p.station_ids.length?p.station_ids.join(', ')+' · проектная станция':p.project_role?'Воздушный транзит':'Исходная ячейка')+'</h2><p><b>Исходные зоны:</b> '+(p.baseline_zone_types?p.baseline_zone_types.map(z=>labels[z]).join(' + '):'вне исходной классификации')+'</p><p><b>Функции проекта:</b> '+esc(p.project_functions.join('; ')||'в этой ячейке не заданы')+'</p><p>'+esc(p.interpretation)+'</p><small>'+services+'</small>'+'<p><b>Узлы за 30 минут:</b> '+(p.access_30min_scenario.before?esc(p.access_30min_scenario.before.join(', ')||'ни одного')+' → '+esc(p.access_30min_scenario.after.join(', ')||'ни одного'):'не рассчитано')+'</p>'+(p.conflict_sources.length?'<p><b>Источник конфликтного признака:</b> '+esc(p.conflict_sources.join('; '))+'. Признак нельзя автоматически переносить на станцию.</p>':'')+p.design_actions.map(a=>'<h3>Решение для ячейки станции</h3><p>'+esc(a)+'</p>').join('');document.querySelectorAll('.hexhit').forEach(e=>{e.style.stroke=e.dataset.id===id?'#182f3a':'';e.style.strokeWidth=e.dataset.id===id?'3':'';e.style.opacity=e.dataset.id===id?'1':'';});}
$('stations').innerHTML=stations.map((s,i)=>'<section class="card"><h2><button class="pick" data-id="'+s.hex_id+'">С'+(i+1)+'</button> '+esc(s.name)+'</h2><p><b>Проектная роль:</b> '+esc(s.role)+'</p><p><b>Локальная задача:</b> '+esc(s.remaining_problem)+'</p><p><b>Решение:</b> '+esc(s.design_action)+'</p><small>Показатели контекста относятся к существующим ориентирам, а не к будущему входу станции.</small></section>').join('');
document.querySelectorAll('[data-id]').forEach(e=>e.addEventListener('click',ev=>{if(dragged)return;show(e.dataset.id);ev.stopPropagation();}));
let accessVisible=false;function project(v){$('project').style.display=v?'':'none';$('access').style.display=v&&accessVisible?'':'none';document.querySelectorAll('.project-grid').forEach(e=>e.style.display=v?'':'none');$('before').classList.toggle('active',!v);$('after').classList.toggle('active',v);} $('before').onclick=()=>project(false);$('after').onclick=()=>project(true);$('accessbtn').onclick=()=>{accessVisible=!accessVisible;$('accessbtn').classList.toggle('active',accessVisible);project(true);};
function calc(){for(const id of ['ride','wait','transfer'])$(id+'val').textContent=$(id).value;const t=+NOOP;$('effect').textContent='';}
function effect(){let t=0;for(const id of ['ride','wait','transfer']){t+=+$(id).value;$(id+'val').textContent=$(id).value;} const diff=66-t;$('effect').innerHTML='<b>'+t+' минут</b> между узлами; '+(diff>=0?'условно на '+diff+' минут быстрее':'условно на '+(-diff)+' минут дольше')+' пешеходного варианта модели. Местные сервисные проблемы от этого расчёта не исчезают.';}['ride','wait','transfer'].forEach(id=>$(id).oninput=effect);effect();
const svg=$('map'),view=$('view');let k=1,tx=0,ty=0,drag=null,dragged=false;function apply(){view.setAttribute('transform',`translate(${tx} ${ty}) scale(${k})`);}function zoom(f){const nk=Math.min(5,Math.max(1,k*f)),cx=445,cy=562;tx=cx-(cx-tx)*nk/k;ty=cy-(cy-ty)*nk/k;k=nk;apply();}$('zin').onclick=()=>zoom(1.3);$('zout').onclick=()=>zoom(1/1.3);$('reset').onclick=()=>{k=1;tx=ty=0;apply();};svg.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?1.15:1/1.15)},{passive:false});svg.addEventListener('pointerdown',e=>{dragged=false;drag={x:e.clientX,y:e.clientY,tx,ty};});svg.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>5)dragged=true;if(dragged){const r=svg.getBoundingClientRect();tx=drag.tx+dx*820/r.width;ty=drag.ty+dy*855/r.height;apply();}});window.addEventListener('pointerup',()=>{drag=null;setTimeout(()=>dragged=false,0);});show(stations[0].hex_id);
</script></body></html>'''
HTML=HTML.replace('function calc(){for(const id of [\'ride\',\'wait\',\'transfer\'])$(id+\'val\').textContent=$(id).value;const t=+NOOP;$(\'effect\').textContent=\'\';}\n','')
serialstations=[{k:v for k,v in s.items() if k!='point'} for s in stations]
for key,val in {'__MAP__':mapdoc,'__LEGEND__':''.join(f'<span><i class="swatch" style="background:{COL[z]}"></i>{LAB[z]}</span>' for z in COL),'__DATA__':json.dumps(data,ensure_ascii=False),'__STATIONS__':json.dumps(serialstations,ensure_ascii=False),'__LABELS__':json.dumps(LAB,ensure_ascii=False),'__AIR__':str(len(air)),'__NEW__':str(len(new))}.items():HTML=HTML.replace(key,val)
(O/'Карта_метода_Аэромост.html').write_text(HTML,encoding='utf-8')
# Immutable original and documentary sources are bundled alongside the new map.
shutil.copy2(SRC/'Карта_зон_Казани.html',O/'Исходная_карта_зон_без_изменений.html')
sources=O/'Источники';sources.mkdir(exist_ok=True)
for p in (R/'outputs/Аэромост_материалы_для_апробации').glob('*'):
 if p.suffix.lower() in ['.docx','.pdf']:shutil.copy2(p,sources/p.name)
shutil.copy2(R/'work/aeromost/method_map.py',O/'Воспроизвести_карту.py')
shutil.copy2(R/'work/aeromost/scenario_network.py',O/'Воспроизвести_сетевой_расчёт.py')
savej('Сохранность_исходной_карты.json',dict(original_path=str(SRC/'Карта_зон_Казани.html'),source_sha256=hashlib.sha256((SRC/'Карта_зон_Казани.html').read_bytes()).hexdigest(),saved_copy_sha256=hashlib.sha256((O/'Исходная_карта_зон_без_изменений.html').read_bytes()).hexdigest(),source_data_sha256=hashlib.sha256((SRC/'data.js').read_bytes()).hexdigest(),unchanged=True))
(O/'00_Прочитать.txt').write_text(f'''КАРТА АПРОБАЦИИ МЕТОДА: АЭРОМОСТ. 10.12.2026

Открыть Карта_метода_Аэромост.html: отдельная карта с исходными зонами, тремя станциями, их функциями и решениями. Работает без интернета. Нажатие на ячейку открывает данные; переключатель скрывает проектный слой.
Карта_апробации_Аэромост.pdf: 2 страницы — карта с решениями и результаты проверки.
Исходная_карта_зон_без_изменений.html: неизменённая побайтовая копия полной исходной карты. SHA-256 в отдельном JSON.
Гексагоны_апробации.geojson: {len(features)} ячеек в вырезке. Существующие zone_types не менялись. Добавлены отдельные поля проектных функций и решений. {len(new)} ячеек добавлены только для показа связи вне исходного покрытия; baseline_zone_types=null означает «не классифицировано», а не отсутствие проблем.
Станции_и_схематичная_связь.geojson: 3 ориентировочные точки и линия; WGS84. Схема не является геопривязанной проектной осью. Не использовать для площадей пересечений, определения опор или границ участков. Текущая ячейка станции зависит от ориентировочной привязки и может измениться после уточнения.
Функции_и_решения_по_ячейкам.csv: данные по ячейкам для просмотра и редактирования.
Доступность_30мин_сценарий.json: отдельный транспортный показатель. 64 из 108 рассчитанных исходных ячеек получают доступ к дополнительному узлу за 30 минут; для 6 ячеек без сетевого узла расчёт не выполнен. Внутри ячейки взят узел сети, ближайший к центру; движение внутри ячейки до него не добавлено. Сравниваются одинаковые ориентировочные точки до и после добавления канатки. Слой рассчитан для 12 минут на весь маршрут, деления участков по длине, 5 минут ожидания и 2 минут пересадки при сквозной поездке; это допущения сценария, не расписание. Ползунки на карте не пересчитывают пространственный слой.
Расчёт_апробации.json: подсчёты и сетевой расчёт. 66 минут пешком относится к ориентировочным точкам, а не к будущим входам; не учитывает задержки и ограничения мобильности. Прямые привязки 24–78 м к узлам сети не проверены на местности. Канатка сравнивается только с ходьбой. Веб-ползунки — проверочные допущения, не согласованный график движения.
Источники: официальные DOCX 2023 и 2024 года и извлечённые чертежи. Документ 2023 года — опубликованный проект постановления, не заверенная утверждённая и не подтверждённая актуальная редакция. Названия функций вокзалов не подтверждают кафе, музей, туалет и туристский центр. Плановые показатели не являются наблюдаемыми эффектами.

Что выполнено: схема трёх станций наложена на гексагоны; записаны проектные роли; выделены действия по каждому узлу; рассчитан пешеходный вариант между ориентировочными точками; сохранены исходные зоны. 0 исходных ячеек перекрашено. Проектная связь затрагивает {len(air)} ячеек — это чувствительный к привязке счётчик, не площадь освоения.
Что требует точных входов и актуального проекта: доступность от остановок, площади вмешательства, опоры и природные режимы, реальная смена сервисных показателей, утверждённое время поездки. Для воспроизведения нужны локальные пути, перечисленные в приложенных скриптах, исходная карта и экспорт пешеходного графа; скрипты не являются автономным комплектом исходных данных.
''',encoding='utf-8')
print(json.dumps({k:v for k,v in summary.items() if k!='walk_network'},ensure_ascii=False));print('STATIONS',[(s['id'],s['hex_id']) for s in stations]);print('PDF_SAVED',str(O))

