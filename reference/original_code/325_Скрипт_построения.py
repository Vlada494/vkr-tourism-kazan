import sys,pathlib,json,math,sqlite3,shutil,hashlib,html,warnings,csv,zipfile,re
warnings.filterwarnings('ignore',category=DeprecationWarning)
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
import shapely
from shapely.geometry import shape,Point,LineString,box,mapping
from shapely.ops import transform,unary_union,substring,nearest_points
from pyproj import Transformer
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle

R=pathlib.Path.cwd();O=R/'outputs/Карта_апробации_Профсоюзная';O.mkdir(exist_ok=True)
SRC=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки')
D=json.loads((SRC/'data.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
F={f['properties']['hex_id']:f for f in D['hexes']['features']}
T=Transformer.from_crs(4326,32639,always_xy=True).transform;Ti=Transformer.from_crs(32639,4326,always_xy=True).transform
COL={'influence':'#557D96','potential':'#4C8D7D','local':'#C39132','conflict':'#B75F50','restriction':'#7D8193'}
LAB={'influence':'Туристское использование','potential':'Потенциал','local':'Места горожан','conflict':'Конфликты','restriction':'Ограничения'}
INK='#213944';PUR='#743DBA';AMBER='#A56408';CYAN='#007B88'
SOURCES=[{'id':'S1','title':'Публикация концепции, 08.10.2026','url':'https://www.business-gazeta.ru/news/713019','role':'Участок улицы; два участка автобусных карманов; проход между №22 и №26; благоустройство.'},
 {'id':'S2','title':'Рендеры и описание концепции, 08.10.2026','url':'https://tnv.ru/news/kazan/580257-v-kazani-predstavili-kontseptsiyu-obnovleniya-profsoyuznoy/','role':'Независимая сверка перечисленных проектных решений.'},
 {'id':'S3','title':'Обсуждение проекта, 17.10.2026','url':'https://kazanfirst.ru/articles/blagoustrojstvo-profsoyuznoj-v-kazani-vyzvalo-voprosy-u-predprinimatelej','role':'Разделение прохода и террас; обсуждение транспортной и пешеходной нагрузки.'},
 {'id':'M06','title':'Свидетельство ночных помех, 30.10.2026','url':'https://inkazan.ru/news/2026-10-30/chopovtsy-i-druzhinniki-prosledyat-za-pyanymi-kazantsami-5720819','role':'Шум и скопления людей; туристическое происхождение не установлено.'},
 {'id':'official','title':'Первоисточник мэрии, ссылка из публикации','url':'https://kzn.ru/meriya/press-tsentr/novosti/obnovlenie-beregov-verkhnego-kabana-i-novaya-svyazka-mezhdu-ulitsami-baumana-i-profsoyuznoy-/','role':'Прямое чтение через поисковый инструмент заблокировано; описание сверено по двум публикациям.'}]
def gpkg(b):return shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])
con=sqlite3.connect(r'C:\Users\Vlada\Desktop\вкр\Исходные данные\Транспортный слой\gis\Kazan_Transport.gpkg')
near=transform(T,box(49.103,55.785,49.126,55.798))
roads=[]
for b,n,k in con.execute('select geom,name,kind from roads_all'):
 g=gpkg(b)
 if g.intersects(near):roads.append((g,n,k))
con.close()
axis=shapely.line_merge(unary_union([g for g,n,k in roads if n=='Профсоюзная улица']))
assert axis.geom_type=='LineString'
# Use the existing street axis as a geographic reference, not as the construction boundary.
if transform(Ti,Point(axis.coords[0])).y<transform(Ti,Point(axis.coords[-1])).y:axis=LineString(list(axis.coords)[::-1])
bauman=unary_union([g for g,n,k in roads if n=='улица Баумана'])
chern=unary_union([g for g,n,k in roads if n and 'Чернышевского' in n]);cross=axis.intersection(chern)
assert cross.geom_type=='Point'
north=substring(axis,0,axis.project(cross))
bcon=sqlite3.connect(r'C:\Users\Vlada\Desktop\вкр\Актуальные материалы ВКР — 02.12.2026\03_Жители_Л1–Л4\Карты_и_база\01_QGIS\context_l21.gpkg')
buildings=[];anchors={}
for b,oid,n in bcon.execute('select geom,osm_id,name from buildings'):
 g=gpkg(b)
 if g.intersects(near):buildings.append((g,oid,n))
 if oid in ['way/119437986','way/275865324']:anchors[oid]=g
bcon.close()
assert len(anchors)==2
gap=shapely.shortest_line(anchors['way/119437986'],anchors['way/275865324']).interpolate(.5,normalized=True)
entry=nearest_points(axis,gap)[0];exit=nearest_points(bauman,gap)[0];link=LineString([entry,gap,exit])
nogai=transform(T,Point(49.1150105,55.7915549));hotel_axis=nearest_points(axis,nogai)[0]
items=[
 dict(id='P0',label='Вся улица · благоустройство',symbol='УЛ',color=PUR,geometry=axis,kind='street_reference',certainty='Ось существующей улицы по OSM. Участок показа концепции, не граница работ.',functions=['Расширение тротуаров','Переустройство парковки','Озеленение и освещение'],
  project_effect='Предложено отдать часть ширины проезжей части пешеходам и заменить диагональную парковку параллельной.',
  test='Проверить свободный проход после размещения террас, озеленения и зон ожидания. Переустройство проезжей части само по себе не доказывает устранение ночных помех.',
  verdict='Адресует условия движения пешеходов. Фактическое улучшение и устранение конфликта не установлены.',source_ids=['S1','S2','S3']),
 dict(id='P1',label='А · северные автобусные карманы',symbol='А',color=AMBER,geometry=north,kind='described_street_segment',certainty='Северный участок между направлением к Ивановскому спуску и Чернышевского. Точные места, сторона и число карманов не установлены.',functions=['Посадка и высадка туристических групп'],
  project_effect='Предлагается вывести остановку туристических автобусов из полосы движения.',
  test='Раздельно проверить освобождение проезжей части и место сбора высаженной группы. Группа на тротуаре не исчезает после устройства кармана.',
  verdict='Есть обоснованная транспортная задача. Снижение пешеходной нагрузки этим решением не доказано.',source_ids=['S1']),
 dict(id='P2',label='Б · автобусная высадка у «Ногая»',symbol='Б',color=AMBER,geometry=hotel_axis,kind='landmark_marker',certainty='Маркер на оси улицы напротив ориентира «Ногай», OSM node/4268008045. Не точка остановки и не контур кармана.',functions=['Посадка и высадка туристических групп','Связь с гостиницей'],
  project_effect='Ещё один участок высадки предлагается возле гостиницы.',
  test='Показать площадку сбора группы, свободный проход и связь с входом в гостиницу. Сверить реальные входы и периоды местного использования.',
  verdict='Участок для адресной проверки совместимости потоков. Дополнительный конфликт не присвоен автоматически.',source_ids=['S1']),
 dict(id='P3',label='В · проход между №22 и №26',symbol='В',color=CYAN,geometry=link,kind='schematic_connection',certainty='Схема связи Профсоюзной с Баумана через промежуток между адресными зданиями. Реальная трасса, ступени и режим доступа не восстановлены.',functions=['Поперечная пешеходная связь с Баумана','Общественное пространство'],
  project_effect='Предлагается открыть дополнительный проход между параллельными улицами.',
  test='Установить общедоступность, часы открытия, наличие ступеней и пропускную ширину; затем сравнить маршруты. Возможное перераспределение потока пока не рассчитано.',
  verdict='Может расширить пешеходную сеть. Не считается уже открытым ребром сети и не отменяет конфликтный слой.',source_ids=['S1','S2'])]
x0,y0,x1,y1=axis.bounds;clip=box(x0-300,y0-260,x1+320,y1+280);x0,y0,x1,y1=clip.bounds
cells={hid:transform(T,shape(f['geometry'])) for hid,f in F.items() if transform(T,shape(f['geometry'])).intersects(clip)}
for it in items:
 it['hex_ids']=[hid for hid,g in cells.items() if g.intersects(it['geometry'])]
 it['source_zone_counts']={z:sum(z in F[hid]['properties']['zone_types'] for hid in it['hex_ids']) for z in COL}
 it['conflict_sources']=sorted({D['objects'][oid]['name'] for hid in it['hex_ids'] for oid in F[hid]['properties'].get('conflict_object_ids',[])})
origprof=D['objects']['profsoyuznaya'];r=origprof['resident_v6']
export=[];small={}
for hid,g in cells.items():
 p=dict(F[hid]['properties']);ids=[it['id'] for it in items if hid in it['hex_ids']]
 p.update(project_elements=ids,project_functions=sorted({f for it in items if it['id'] in ids for f in it['functions']}),project_stage='Опубликованная концепция 08.10.2026; реализация и окончательная геометрия не подтверждены',
          baseline_zone_types=list(p['zone_types']),scenario_zone_types=list(p['zone_types']),zone_change=False,
          profsoyuznaya_source_evidence_cell=hid in origprof['hexes'],
          conflict_source_names=[D['objects'][a]['name'] for a in p.get('conflict_object_ids',[])],
          project_actions=[it['test'] for it in items if it['id'] in ids],
          project_geometry_note='Улица и адресные ориентиры не являются проектными границами; пересечение геометрии не доказывает воздействие на всю ячейку.')
 export.append(dict(type='Feature',geometry=mapping(transform(Ti,g)),properties=p));small[hid]={k:p[k] for k in ['hex_id','zone_types','project_elements','project_functions','conflict_source_names','profsoyuznaya_source_evidence_cell','project_actions']}
def clean(it):return {k:v for k,v in it.items() if k!='geometry'}
def savej(name,a): (O/name).write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf-8')
savej('Проектные_элементы.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',geometry=mapping(transform(Ti,it['geometry'])),properties=clean(it)) for it in items]))
savej('Гексагоны_апробации.geojson',dict(type='FeatureCollection',features=export))
savej('Источники_и_свидетельства.json',dict(sources=SOURCES,project_elements=[clean(it) for it in items],resident_evidence=r,object_name=origprof['name'],source_object_hexes=origprof['hexes'],used_osm_addresses=dict(Prof22='way/119437986',Prof26='way/275865324',Nogai='node/4268008045'),coordinate_source='Существующая локальная сеть OSM и контуры зданий; адреса сверены с публичной выдачей Overpass 10.12.2026. Схема прохода построена аналитически, не извлечена из чертежа.',geometry_scope='Географическая привязка опубликованного описания; не полный проектный альбом.'))
summary=dict(source_cells=len(F),crop_cells=len(cells),project_axis_m=round(axis.length),project_axis_cells=len(items[0]['hex_ids']),source_profsoyuznaya_cells=len(origprof['hexes']),mapped_project_elements=4,reclassified_source_cells=0,exact_project_boundaries=False,project_implementation_confirmed=False,source_map_unchanged=True)
savej('Сводка_апробации.json',summary)
with (O/'Элементы_и_решения.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['id','элемент','функции','точность','гексагоны','проверка','вывод'])
 for it in items:w.writerow([it['id'],it['label'],'; '.join(it['functions']),it['certainty'],'; '.join(it['hex_ids']),it['test'],it['verdict']])

# A single drawing routine makes the static PDF and the vector map for the web edition.
pdfmetrics.registerFont(TTFont('Arial',r'C:\Windows\Fonts\arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold',r'C:\Windows\Fonts\arialbd.ttf'));pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
W,H=1500,1100;C=canvas.Canvas(str(O/'Карта_Профсоюзная.pdf'),pagesize=(W,H));C.setTitle('Профсоюзная: проект поверх диагностических зон')
SVG=[];left,top,pw,ph=35,135,900,840
scale=min(pw/(x1-x0),ph/(y1-y0));dx=left+(pw-(x1-x0)*scale)/2;dy=top+(ph-(y1-y0)*scale)/2
def pt(x,y):return dx+(x-x0)*scale,dy+(y1-y)*scale
def text(x,y,t,size=15,color=INK,bold=False):
 C.setFillColor(HexColor(color));C.setFont('ArialBold' if bold else 'Arial',size);C.drawString(x,H-y,t);SVG.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}">{html.escape(t)}</text>')
def rect(x,y,w,h,fill='#ffffff',stroke=None,radius=0):
 C.setFillColor(HexColor(fill));C.setStrokeColor(HexColor(stroke or fill));C.setLineWidth(.7);C.roundRect(x,H-y-h,w,h,radius,fill=1,stroke=bool(stroke));SVG.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke or fill}"/>')
def para(x,y,w,txt,size=16,leading=22):
 s=ParagraphStyle('p',fontName='Arial',fontSize=size,leading=leading,textColor=HexColor(INK));p=Paragraph(txt,s);ww,hh=p.wrap(w,1000);p.drawOn(C,x,H-y-hh);return hh
def geom(g,fill=None,stroke=None,width=1,alpha=1,dash=False,extra=''):
 if g.is_empty:return
 if g.geom_type in ['MultiPolygon','MultiLineString','GeometryCollection']:
  for gg in g.geoms:geom(gg,fill,stroke,width,alpha,dash,extra)
  return
 if g.geom_type not in ['Polygon','LineString','LinearRing']:return
 rings=[g.exterior]+list(g.interiors) if g.geom_type=='Polygon' else [g];path=C.beginPath();ss=[]
 for r in rings:
  xy=[pt(*a[:2]) for a in r.coords];path.moveTo(xy[0][0],H-xy[0][1]);[path.lineTo(x,H-y) for x,y in xy[1:]]
  if g.geom_type=='Polygon':path.close()
  ss.append('M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in xy)+(' Z' if g.geom_type=='Polygon' else ''))
 C.saveState();C.setFillColor(HexColor(fill or '#ffffff'));C.setStrokeColor(HexColor(stroke or '#ffffff'));C.setLineWidth(width);C.setFillAlpha(alpha);C.setStrokeAlpha(alpha);C.setDash([8,5] if dash else []);C.drawPath(path,stroke=bool(stroke),fill=bool(fill),fillMode=0);C.restoreState();SVG.append(f'<path d="{" ".join(ss)}" fill="{fill or "none"}" fill-rule="evenodd" stroke="{stroke or "none"}" stroke-width="{width}" opacity="{alpha}" {extra}'+(' stroke-dasharray="8 5"' if dash else '')+'/>')
def marker(p,letter,col):
 x,y=pt(p.x,p.y);C.setFillColor(HexColor('#ffffff'));C.setStrokeColor(HexColor(col));C.setLineWidth(3);C.circle(x,H-y,16,fill=1,stroke=1);SVG.append(f'<circle cx="{x}" cy="{y}" r="16" fill="white" stroke="{col}" stroke-width="3"/>');text(x-5,y+5,letter,15,col,True)
def label(p,t,ox,oy,color=INK,size=15):
 x,y=pt(p.x,p.y);lx=x+ox;ly=y+oy;bw=pdfmetrics.stringWidth(t,'ArialBold',size)+22
 C.setStrokeColor(HexColor(color));C.setLineWidth(.9);C.line(x,H-y,lx+(bw if ox<0 else 0),H-ly-6);SVG.append(f'<path d="M{x},{y} L{lx+(bw if ox<0 else 0)},{ly+6}" stroke="{color}" fill="none"/>');rect(lx,ly-16,bw,30,'#ffffff',color,4);text(lx+11,ly+5,t,size,color,True)
rect(0,0,W,H,'#f7f8f5');text(35,45,'ПРОФСОЮЗНАЯ · КАРТА АПРОБАЦИИ МЕТОДА',29,bold=True)
text(35,77,'Проектные решения поверх существующих зон туристского каркаса Казани · 10.12.2026',17)
text(35,105,'Привязка по описанию концепции 08.10.2026 и адресам. Точные границы работ, карманов и трасса прохода не установлены.',14,'#63517a')
rect(left,top,pw,ph,'#eef2ed','#d5ddda',10);start=len(SVG)
for hid,g in cells.items():
 for z in F[hid]['properties'].get('zone_parts',[]):geom(transform(T,shape(z['geometry'])).intersection(clip),COL[z['zone']],alpha=.65)
 geom(g.intersection(clip),None,'#ffffff',.9)
for g,oid,n in buildings:
 if g.intersects(clip):geom(g.intersection(clip),'#f8f8f5','#7f8b86',.45,.64)
for g,n,k in roads:
 if not g.intersects(clip):continue
 if k in ['tertiary','secondary','primary','residential','pedestrian']:geom(g.intersection(clip),None,'#ffffff',3 if k in ['primary','secondary','tertiary'] else 1.4,.85)
for f in D['boundary']['features']:geom(transform(T,shape(f['geometry'])).intersection(clip),None,INK,1.3,.5)
geom(bauman.intersection(clip),None,'#2F647E',2.2,.9)
for hid,g in cells.items():geom(g.intersection(clip),None,INK,0,0,extra=f'class="hexhit" data-hex="{hid}" style="pointer-events:all;cursor:pointer"')
base_end=len(SVG);SVG.append('<g id="project">')
for it in items:
 SVG.append(f'<g class="element" data-item="{it["id"]}">')
 if it['id']=='P0':geom(it['geometry'],None,'#ffffff',10);geom(it['geometry'],None,it['color'],5)
 elif it['id']=='P1':geom(it['geometry'],None,it['color'],7,dash=True);marker(it['geometry'].interpolate(.45,normalized=True),'А',AMBER)
 elif it['id']=='P2':marker(it['geometry'],'Б',AMBER)
 else:geom(it['geometry'],None,'#ffffff',8);geom(it['geometry'],None,CYAN,4,dash=True);marker(gap,'В',CYAN)
 SVG.append('</g>')
for oid,g in anchors.items():
 geom(g,None,INK,1.4);p=g.representative_point();label(p,'№22' if '119437986' in oid else '№26',55 if '119437986' in oid else 65,-50 if '119437986' in oid else -10,INK,12)
label(north.interpolate(.45,normalized=True),'А · северные карманы',60,-12,AMBER)
label(hotel_axis,'Б · у «Ногая»',-250,-45,AMBER)
label(gap,'В · новый проход',-260,65,CYAN)
SVG.append('</g>')
# Geographic labels are retained when the project layer is hidden.
label(axis.interpolate(.80,normalized=True),'Профсоюзная',70,-5,PUR)
bp=nearest_points(bauman,gap)[0];label(bp,'Баумана',-180,-40,'#2F647E')
for name,title,ox,oy in [('Чернышевского','ул. Чернышевского',60,25),('Астрономическая','Астрономическая',70,40),('Пушкина','ул. Пушкина',55,-10)]:
 gg=unary_union([g for g,n,k in roads if n and name in n]);q=gg.intersection(axis)
 if q.geom_type=='Point':label(q,title,ox,oy,'#43545b',13)
map_end=len(SVG)
text(65,180,'С',17,bold=True);C.setStrokeColor(HexColor(INK));C.setLineWidth(2);C.line(72,H-217,72,H-188);C.line(72,H-188,67,H-198);C.line(72,H-188,77,H-198);SVG.append('<path d="M72,217 V188 L67,198 M72,188 L77,198" fill="none" stroke="#213944" stroke-width="2"/>')
C.setLineWidth(4);C.line(65,H-945,65+200*scale,H-945);text(65,934,'200 м',13)
for i,it in enumerate(items):
 y=137+i*194;rect(965,y,500,179,'#ffffff','#d7dfdc',9);text(982,y+29,it['label'],19,it['color'],True)
 para(982,y+43,465,it['project_effect'],15,21);para(982,y+94,465,'<b>Проверка:</b> '+it['test'],14,20)
rect(965,929,500,145,'#eee7f6',None,9)
para(982,945,466,'<b>Что фиксирует метод</b><br/>Автобусный карман может освободить проезжую часть, сохранив скопление людей на тротуаре. Новый проход может расширить сеть, не устраняя ночные помехи. Эти эффекты проверяются раздельно.',15,21)
x=35
for z in COL:
 rect(x,1000,13,13,COL[z]);text(x+20,1012,LAB[z],12);x+=len(LAB[z])*6.8+33
text(35,1040,'Фиолетовый — ось улицы; охра — участки автобусной высадки; бирюзовый пунктир — схема нового прохода.',13)
text(35,1063,'А и Б — ориентиры для проверки, не контуры карманов. В — не подтверждённый открытый маршрут. Исходные цвета сохранены.',12)
text(35,1084,'Основа: карта зон 10.12.2026; локальная сеть OSM 03.11.2026; опубликованные материалы концепции 08–17.10.2026.',12)
mapdoc='<svg id="map" xmlns="http://www.w3.org/2000/svg" viewBox="35 135 900 840" role="img" aria-label="Проект Профсоюзной поверх зон"><style>text{font-family:Arial,sans-serif}.hexhit:hover{opacity:1;stroke:#213944;stroke-width:3;fill:#fff;fill-opacity:.12}#project{pointer-events:none}</style><g id="view">'+''.join(SVG[start:map_end])+f'<g pointer-events="none"><text x="65" y="180" font-size="17" fill="#213944">С</text><path d="M72,217 V188 L67,198 M72,188 L77,198" fill="none" stroke="#213944" stroke-width="2"/><path d="M65,945 h{200*scale}" stroke="#213944" stroke-width="4"/><text x="65" y="934" font-size="13" fill="#213944">200 м</text></g></g></svg>'
C.showPage();SVG=[]
rect(0,0,W,H,'#f7f8f5');text(45,50,'ЧТО УСТАНОВЛЕНО НАЛОЖЕНИЕМ И ЧТО НУЖНО ПРОВЕРИТЬ',27,bold=True)
y=88
parts=[('География проекта',f'На существующую ось Профсоюзной длиной около {round(axis.length/100)*100:.0f} м нанесены северный участок автобусных карманов, ориентир высадки у «Ногая» и схема прохода между домами №22 и №26 к Баумана. Ось пересекает {len(items[0]["hex_ids"])} исходных ячеек. Это географическая привязка описания, не восстановленный рабочий чертёж.'),
 ('Особенность исходной диагностики',f'Все 9 ячеек оси совмещают туристский и местный признаки; в 7 присутствует конфликтный признак, источники которого включают не только Профсоюзную, но и соседние объекты. В исходном объекте «Профсоюзная» свидетельства привязаны к {len(origprof["hexes"])} ячейкам; геометрия составлена из отдельных точек и отрезков. Упоминание улицы жителем не локализует его опыт у конкретного кармана или входа. Переносить конфликт ячейки на каждый проектный элемент нельзя.'),
 ('Повседневное использование и конфликт',f'Улица названа как используемое место {r["practice_n"]} из 67 нынешних жителей в корпусе. Это не доля всех пользователей улицы. Есть одно упоминание чрезмерного числа туристов. Отдельный источник M06 описывает ночные скопления, шум и помехи движению; туристическое происхождение этих помех не установлено. Общий конфликт улицы не доказывает конфликт у каждого проектного элемента.'),
 ('Проверка, которую нельзя заменить общей рекомендацией', 'Для А и Б нужно различать два результата: освобождение автомобильной полосы и сохранение пешеходного прохода при высадке группы. Для В — различать появление поперечной связи и перераспределение нагрузки на Профсоюзную. На следующем плане необходимо совместить место высадки, площадку сбора группы, входы заведений, террасы и непрерывный проход, а также сопоставить время их использования.'),
 ('Статус вывода', 'Проект пространственно сопоставлен с зонами и функциями. Доказанного нового конфликта, снижения шума, изменения числа туристов или выигрыша времени не установлено. Исходные зоны не перекрашены. Условный новый проход не добавлен в действующий граф: точная трасса, перепады и часы доступа неизвестны. Для окончательной оценки нужны актуальный план, поперечные профили и организация высадки.'),
 ('Источники и предел точности', 'Использованы опубликованные описания и рендеры концепции от 08–17.10.2026, исходная карта зон и локальные геоданные. Контуры зданий №22 и №26 взяты из локального OSM; адреса и ориентир «Ногай» сверены по публичным данным OSM. Полный актуальный альбом не обнаружен; окончательная стадия реализации не подтверждена. Показанные линии не позволяют вычислять площадь строительства или точное пересечение кармана с зоной.')]
for title,body in parts:
 text(45,y+22,title,20,PUR,True);hh=para(45,y+37,1390,body,17,24);y+=hh+66
para(45,1003,1390,'Онлайн-источники и первичные свидетельства приведены в интерактивной карте и файле «Источники_и_свидетельства.json». Исходная карта сохранена без изменений. Наложение показывает, где нужна адресная проверка; оно не является прогнозом поведения горожан.',13,18)
C.save()

PAGE='''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Профсоюзная — карта апробации</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f3;color:#213944;font:16px/1.5 Arial,sans-serif}header{background:white;padding:22px 26px;border-bottom:1px solid #d5ded9}h1{font-size:27px;margin:0 0 8px}p{margin:8px 0}.note{font-size:14px;color:#625775}.layout{display:grid;grid-template-columns:minmax(530px,1.4fr) minmax(390px,1fr);gap:18px;padding:18px 26px}.mapbox{position:sticky;top:10px;align-self:start;background:#eef2ed;border:1px solid #cfdad5;border-radius:12px;overflow:hidden}#map{display:block;width:100%;height:min(75vh,950px);touch-action:none}nav,.legend{display:flex;flex-wrap:wrap;gap:7px;padding:10px;background:white}button{font:inherit;padding:8px 11px;background:white;border:1px solid #b5c3c4;border-radius:7px;cursor:pointer}button.active{background:#743dba;color:white;border-color:#743dba}button:focus-visible{outline:3px solid #213944}.legend{font-size:12px;gap:11px}.swatch{display:inline-block;width:11px;height:11px;margin-right:5px}.card{background:white;border:1px solid #d6dfdb;border-radius:12px;padding:18px;margin-bottom:15px}h2{font-size:20px;margin:0 0 8px;color:#743dba}h3{font-size:16px;margin:14px 0 4px}small{font-size:13px;color:#52666b}.badge{display:inline-block;font-size:12px;background:#eee7f6;color:#633699;padding:3px 7px;border-radius:5px}#selected{border:2px solid #743dba}a{color:#633699}footer{padding:10px 26px 30px}details{margin:12px 0}summary{cursor:pointer}table{border-collapse:collapse;font-size:14px;width:100%}td,th{border-bottom:1px solid #dce2df;padding:7px;text-align:left}@media(max-width:980px){.layout{grid-template-columns:1fr;padding:12px}.mapbox{position:relative;top:0}#map{height:65vh}}@media print{.layout{display:block}.mapbox{position:static}nav{display:none}.card{break-inside:avoid}#map{height:900px}}
</style></head><body><header><h1>Профсоюзная · карта апробации метода</h1><p>Благоустройство улицы, участки автобусной высадки и новая связь с Баумана поверх исходных диагностических зон.</p><p class="note">Привязка по опубликованному описанию концепции 08.10.2026. Ось улицы и адресные ориентиры установлены; точные границы работ, карманов и трасса прохода неизвестны. Исходная карта сохранена отдельно.</p></header><main class="layout"><section class="mapbox"><nav><button id="before">Исходные зоны</button><button id="after" class="active">С проектом</button><button id="all">Весь фрагмент</button><button id="zin" aria-label="Увеличить">+</button><button id="zout" aria-label="Уменьшить">−</button></nav>__MAP__<div class="legend">__LEGEND__<span style="color:#743dba">Линия — ось улицы</span><span style="color:#a56408">А / Б — участки высадки</span><span style="color:#007b88">В — схема связи с Баумана</span></div><div style="font-size:13px;background:white;padding:8px 12px">Нажмите гексагон для исходных признаков и функций проекта. Выберите А, Б или В в карточках справа. Колесо и кнопки меняют масштаб; фон можно перетаскивать.</div></section><aside><section id="selected" class="card" aria-live="polite"></section><section class="card"><h2>Что обнаружено при наложении</h2><p>Проект показан вдоль всей оси улицы: __N__ ячеек. Все 9 совмещают туристский и местный признаки; в 7 есть конфликтный признак, который может относиться к соседнему объекту. Свидетельства исходного объекта «Профсоюзная» привязаны к __OLD__ ячейкам. Упоминание улицы не означает точную локализацию опыта у каждого входа.</p><p>Названия источников конфликтного признака приведены в каждой ячейке. Помехи соседнего объекта не переносятся автоматически на автобусный карман или новый проход.</p><p><b>Перекрашено исходных ячеек: 0.</b> Проектные функции записаны отдельно от наблюдаемых признаков.</p></section><div id="items"></div><section class="card"><h2>Повседневное использование</h2><p>Профсоюзная названа как используемое место <b>8 из 67</b> нынешних жителей в корпусе. Это не доля всех пользователей улицы. Есть одно упоминание чрезмерного числа туристов.</p><p>Источник M06 описывает ночной шум, скопления людей и помехи движению. Туристическое происхождение этих помех не установлено. Время и точка опыта респондента не восстанавливаются по цвету ячейки.</p><details><summary>Посмотреть свидетельства</summary>__EVIDENCE__</details></section><section class="card"><h2>Какой результат проверять</h2><p><b>А и Б:</b> отдельно оценить освобождение полосы движения и сохранение прохода при высадке группы.</p><p><b>В:</b> проверить, появляется ли общедоступная связь и куда направляется поток после выхода на Профсоюзную. Открытие прохода не равнозначно устранению ночных помех.</p><p>Точные маршруты, прирост потока и снижение шума не рассчитаны. Для следующего шага нужны актуальный план, профили, входы и режимы доступа. Гексагоны 250 м задают участок проверки; ширина прохода проверяется на подробном плане.</p></section></aside></main><footer><p><a href="Исходная_карта_зон_без_изменений.html">Сохранённая исходная карта</a> · <a href="Карта_Профсоюзная.pdf">Карта и результаты в PDF</a> · <a href="Проектные_элементы.geojson">Элементы для ГИС</a> · <a href="Гексагоны_апробации.geojson">Гексагоны с функциями</a></p><details><summary>Источники и точность</summary>__SOURCES__<p>Полный актуальный альбом не найден. Б и В показаны схематично по адресам; А — участок из описания. Длины и площади вмешательства по этим линиям считать нельзя. Линия В не добавлена в действующую пешеходную сеть.</p></details></footer><script>
const cells=__DATA__,items=__ITEMS__,labels=__LABELS__;const $=id=>document.getElementById(id);const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function showHex(id){const p=cells[id];if(!p)return;$('selected').innerHTML='<span class="badge">'+esc(id)+'</span><h2 style="margin-top:9px">Исходная ячейка и проект</h2><p><b>Зоны:</b> '+p.zone_types.map(z=>labels[z]).join(' + ')+'</p><p><b>Элементы:</b> '+(p.project_elements.map(a=>esc(items.find(i=>i.id===a).label)).join('; ')||'в ячейке не заданы')+'</p><p><b>Функции:</b> '+esc(p.project_functions.join('; ')||'не заданы')+'</p><p><b>Источники конфликтного признака:</b> '+esc(p.conflict_source_names.join('; ')||'нет')+'</p><small>Конфликтный сектор не означает доказанного конфликта каждого объекта. Ячейка '+(p.profsoyuznaya_source_evidence_cell?'входит':'не входит')+' в исходную привязку свидетельств объекта «Профсоюзная».</small>';}
function showItem(id){const it=items.find(a=>a.id===id);if(!it)return;project(true);$('selected').innerHTML='<span class="badge">Проектный элемент</span><h2 style="margin-top:9px;color:'+it.color+'">'+esc(it.label)+'</h2><p><b>Функции:</b> '+esc(it.functions.join('; '))+'</p><p><b>Привязка:</b> '+esc(it.certainty)+'</p><p><b>Ячейки схемы:</b> '+it.hex_ids.map(esc).join('; ')+'</p><p><b>Источники конфликтных секторов этих ячеек:</b> '+esc(it.conflict_sources.join('; ')||'нет')+'</p><h3>Что проверить</h3><p>'+esc(it.test)+'</p><p><b>Предварительный вывод:</b> '+esc(it.verdict)+'</p><small>Пересечение относится к показанной опорной геометрии, а не к точным границам проекта.</small>';}
$('items').innerHTML=items.map(it=>'<section class="card"><h2><button class="pick" data-item="'+it.id+'">'+esc(it.symbol)+'</button> '+esc(it.label)+'</h2><p>'+esc(it.project_effect)+'</p><p><b>Проверка:</b> '+esc(it.test)+'</p><small>'+esc(it.certainty)+'</small></section>').join('');
document.querySelectorAll('.pick').forEach(e=>e.onclick=()=>showItem(e.dataset.item));document.querySelectorAll('.hexhit').forEach(e=>e.addEventListener('click',ev=>{if(dragged)return;showHex(e.dataset.hex);ev.stopPropagation();}));
function project(v){$('project').style.display=v?'':'none';$('before').classList.toggle('active',!v);$('after').classList.toggle('active',v);}$('before').onclick=()=>project(false);$('after').onclick=()=>project(true);
const svg=$('map'),view=$('view');let k=1,tx=0,ty=0,drag=null,dragged=false;function apply(){view.setAttribute('transform',`translate(${tx} ${ty}) scale(${k})`);}function zoom(f){const nk=Math.min(6,Math.max(1,k*f)),cx=485,cy=555;tx=cx-(cx-tx)*nk/k;ty=cy-(cy-ty)*nk/k;k=nk;apply();}$('zin').onclick=()=>zoom(1.35);$('zout').onclick=()=>zoom(1/1.35);$('all').onclick=()=>{k=1;tx=ty=0;apply();};svg.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?1.15:1/1.15)},{passive:false});svg.addEventListener('pointerdown',e=>{dragged=false;drag={x:e.clientX,y:e.clientY,tx,ty};});svg.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>5)dragged=true;if(dragged){const r=svg.getBoundingClientRect();tx=drag.tx+dx*900/r.width;ty=drag.ty+dy*840/r.height;apply();}});window.addEventListener('pointerup',()=>{drag=null;setTimeout(()=>dragged=false,0);});showItem('P3');
</script></body></html>'''
evidence=''.join('<p><b>'+html.escape(e.get('actor',''))+' · '+html.escape(e.get('question',e.get('source','')))+':</b> '+html.escape(e['quote'])+'</p>' for e in r['evidence'] if e.get('kind') in ['practice','burden'])
for key,val in {'__MAP__':mapdoc,'__LEGEND__':''.join(f'<span><i class="swatch" style="background:{COL[z]}"></i>{LAB[z]}</span>' for z in COL),'__DATA__':json.dumps(small,ensure_ascii=False),'__ITEMS__':json.dumps([clean(it) for it in items],ensure_ascii=False),'__LABELS__':json.dumps(LAB,ensure_ascii=False),'__SOURCES__':''.join(f'<p><a href="{html.escape(s["url"])}">{html.escape(s["title"])}</a>. {html.escape(s["role"])}</p>' for s in SOURCES),'__EVIDENCE__':evidence,'__N__':str(len(items[0]['hex_ids'])),'__OLD__':str(len(origprof['hexes']))}.items():PAGE=PAGE.replace(key,val)
(O/'Карта_Профсоюзная.html').write_text(PAGE,encoding='utf-8')
shutil.copy2(SRC/'Карта_зон_Казани.html',O/'Исходная_карта_зон_без_изменений.html');shutil.copy2(R/'work/prof_map.py',O/'Скрипт_построения.py')
savej('Сохранность_исходной_карты.json',dict(source_path=str(SRC/'Карта_зон_Казани.html'),source_sha256=hashlib.sha256((SRC/'Карта_зон_Казани.html').read_bytes()).hexdigest(),saved_copy_sha256=hashlib.sha256((O/'Исходная_карта_зон_без_изменений.html').read_bytes()).hexdigest(),source_data_sha256=hashlib.sha256((SRC/'data.js').read_bytes()).hexdigest()))
(O/'00_Прочитать.txt').write_text(f'''ПРОФСОЮЗНАЯ — КАРТА АПРОБАЦИИ. 10.12.2026

Открыть Карта_Профсоюзная.html. Карта работает без интернета; источники открываются по внешним ссылкам. Есть переключатель исходных зон / проекта, масштаб и карточки элементов и ячеек. PDF содержит карту и результаты на двух страницах.
Нанесены: ось улицы; северный участок автобусных карманов (А); ориентир высадки у «Ногая» (Б); схематичная связь между №22 и №26 с Баумана (В). Все проектные функции записаны в гексагонах отдельно от исходных зон.
Это географическая привязка опубликованного описания концепции, не полный проектный альбом. Не установлены границы работ, точные места и количество карманов, сторона высадки, площадки сбора групп, реальные входы и трасса нового прохода. По схеме нельзя считать площадь вмешательства или открывать ребро в действующем пешеходном графе. Полный актуальный альбом не обнаружен, стадия реализации окончательно не подтверждена.
Ось улицы пересекает {len(items[0]['hex_ids'])} ячеек. В исходном объекте «Профсоюзная» свидетельства привязаны к {len(origprof['hexes'])} ячейкам; это разные области. Все атрибуты исходных ячеек сохранены. Упоминание улицы жителем не определяет точку его опыта; конфликт соседнего объекта не присваивается проектному элементу автоматически. 0 ячеек перекрашено.
Гексагоны_апробации.geojson — {len(cells)} ячеек вырезки с исходными атрибутами и проектными функциями; Проектные_элементы.geojson — 4 элемента, координаты WGS84. Элементы_и_решения.csv — таблица. Источники_и_свидетельства.json содержит первичные свидетельства и описание точности геометрии.
Исходная_карта_зон_без_изменений.html — побайтовая копия полной исходной карты; контрольные суммы записаны отдельно.
Скрипт_построения.py рассчитан на текущую рабочую папку и локальные исходники, перечисленные в нём; это не автономный комплект геоданных.
''',encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False));print(json.dumps([dict(id=it['id'],hexes=it['hex_ids'],zones=it['source_zone_counts'],conflicts=it['conflict_sources'])for it in items],ensure_ascii=False));print('OUTPUT',str(O))

