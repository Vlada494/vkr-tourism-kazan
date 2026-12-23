from pathlib import Path
import json,csv,math,hashlib,shutil,html,zipfile
from collections import defaultdict,Counter
from shapely.geometry import shape,Polygon,Point,mapping
from shapely.ops import transform,unary_union
from pyproj import Transformer
from qgis.core import *
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase
from qgis.PyQt.QtCore import Qt,QVariant

BASE=Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name=='code' else Path(__file__).resolve().parents[2]
V3=BASE/'outputs/Кингисепп_туристские_данные_2026-12-10_v3'
V4=BASE/'outputs/Кингисепп_геопривязка_и_маршруты_2026-12-10_v4'
KAZ=Path('C:/Users/Vlada/Documents/Codex/2026-12-02/new-chat/outputs/tourism_maps_20261205')
OUT=BASE/'outputs/Кингисепп_три_карты_гексагоны_250м_v5'
for d in ['gis','maps/png','maps/pdf','tables','audit','code']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sourcefiles=[p for root in [V3,V4] for p in root.rglob('*') if p.is_file()]+[KAZ/'code/format_three_maps.py',KAZ/'gis/tourism_series.gpkg',KAZ/'gis/Kazan_Three_Maps_20261205.qgz']
before={str(p):sha(p) for p in sourcefiles}
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def outcsv(name,rows,fields=None):
 with (OUT/'tables'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
def gj(name,features):save(OUT/'gis'/name,{'type':'FeatureCollection','features':features})
def feat(g,**p):return dict(type='Feature',geometry=mapping(g),properties=p)
T=Transformer.from_crs(4326,32635,always_xy=True).transform
R=Transformer.from_crs(32635,4326,always_xy=True).transform
boundaryfile=V3/'gis/Территория_поиска_сохранённая_граница.geojson'
city=unary_union([transform(T,shape(f['geometry'])) for f in json.load(open(boundaryfile,encoding='utf8'))['features']])
places={p['place_id']:p for p in read(V4/'tables/01_Места_геопривязка_v4.csv')}
geoms={f['properties']['place_id']:transform(T,shape(f['geometry'])) for f in json.load(open(V4/'gis/01_Геопривязанные_места.geojson',encoding='utf8'))['features']}
positions=read(V4/'tables/03_Позиции_с_геометрией_v4.csv')
programs=read(V3/'tables/01_Программы_и_территориальный_отбор.csv')
pairs=read(V3/'tables/07_Пары_отзыв_место_основной_корпус.csv')
# Same metric cell geometry as the Kazan reference: flat-to-flat 250 m, side 144.337567 m.
spacing=250.;radius=spacing/math.sqrt(3);step=1.5*radius
grid={};fullgrid={};xmin,ymin,xmax,ymax=city.bounds
for col in range(math.floor(xmin/step)-1,math.ceil(xmax/step)+2):
 shift=125*(col%2)
 for row in range(math.floor((ymin-shift)/250)-1,math.ceil((ymax-shift)/250)+2):
  x=col*step;y=row*250+shift
  g=Polygon([(x+radius*math.cos(math.radians(a)),y+radius*math.sin(math.radians(a))) for a in range(0,360,60)])
  if city.intersects(g):
   cut=g.intersection(city)
   if cut.area>1e-6:
    pid=f'KGS250_C{col}_R{row}';grid[pid]=cut;fullgrid[pid]=g
# Points at broad territories do not locate the actual visited hexagon.
# Compact polygons must be entirely within one cell, as in the Kazan calculation.
hexfor={};geoaudit=[]
for pid,p in places.items():
 g=geoms.get(pid);candidate=[];reason='Нет подтверждённой геометрии'
 if g is not None:
  if pid in ['P02','P08','P15','P25']:
   reason='Общая точка/протяжённая территория: частота не распределяется по ячейкам'
  elif g.geom_type in ['Point','MultiPoint']:
   candidate=[h for h,z in grid.items() if z.intersects(g)]
   reason='Единственная ячейка точной геометрии' if len(candidate)==1 else 'Точки комплекса / граница попадают в несколько ячеек'
  elif g.geom_type in ['Polygon','MultiPolygon'] and max(g.bounds[2]-g.bounds[0],g.bounds[3]-g.bounds[1])<=230:
   candidate=[h for h,z in grid.items() if z.contains(g)]
   reason='Компактный контур целиком в одной ячейке' if len(candidate)==1 else 'Контур пересекает границу ячеек; частоту не размножаем'
  else:reason='Протяжённая геометрия без однозначной ячейки'
 if len(candidate)==1:hexfor[pid]=candidate[0]
 geoaudit.append(dict(place_id=pid,place=p['place'],hex_id=hexfor.get(pid,''),status=reason,geometry_source=p['geometry_source']))
O=defaultdict(set);K=defaultdict(set);U=defaultdict(set)
for p in positions:
 if p['included_program']=='1' and p['role']=='основная позиция':(K if p['source']=='К' else O)[p['place_id']].add(p['program_id'])
for r in pairs:U[r['place_id']].add(r['review_id'])
Oh=defaultdict(set);Kh=defaultdict(set);Uh=defaultdict(set)
for d,hd in [(O,Oh),(K,Kh),(U,Uh)]:
 for p,ids in d.items():
  if p in hexfor:hd[hexfor[p]].update(ids)
metrics=[];features=[]
for hx,g in grid.items():
 o,k,u=len(Oh[hx]),len(Kh[hx]),len(Uh[hx]);r=dict(hex_id=hx,O=o,K=k,U=u,observed=int(k>0 or u>0),official_only=int(o>0 and not(k or u)),area_m2=round(g.area,3),edge_cell=int(g.area<54126.58))
 metrics.append(r);features.append(feat(transform(R,g),**r))
gj('01_Гексагоны_250м_показатели.geojson',features)
gj('02_Наблюдаемая_опора_ячейки.geojson',[f for f in features if f['properties']['observed']])
gj('03_Граница_поиска.geojson',[feat(transform(R,city),role='Муниципальная территория поиска, не туристский каркас')])
outcsv('01_Показатели_гексагонов.csv',metrics);outcsv('02_Привязка_мест_к_ячейкам.csv',geoaudit)
outcsv('03_Программы_по_ячейкам.csv',[dict(hex_id=h,source=s,program_id=p) for s,d in [('О',Oh),('К',Kh)] for h,ids in sorted(d.items()) for p in sorted(ids)])
outcsv('04_Отзывы_по_ячейкам.csv',[dict(hex_id=h,review_id=p) for h,ids in sorted(Uh.items()) for p in sorted(ids)])
unmapped=[]
for s,d in [('О',O),('К',K),('У',U)]:
 for pid,ids in sorted(d.items()):
  if pid not in hexfor:
   for sid in sorted(ids):unmapped.append(dict(source=s,source_id=sid,place_id=pid,place=places[pid]['place'],geometry_available=int(pid in geoms),reason=next(a['status'] for a in geoaudit if a['place_id']==pid)))
outcsv('05_Свидетельства_без_ячейки.csv',unmapped)
outcsv('06_Программы_исходный_отбор.csv',programs)
summary={'grid_cells':len(grid),'cells_O':sum(r['O']>0 for r in metrics),'cells_K':sum(r['K']>0 for r in metrics),'cells_U':sum(r['U']>0 for r in metrics),'cells_observed':sum(r['observed'] for r in metrics),'official_programs_included':sum(p['source']=='О' and p['included']=='1' for p in programs),'commercial_programs_included':sum(p['source']=='К' and p['included']=='1' for p in programs),'core_reviews':len(set(r['review_id'] for r in pairs)),'max_O':max(r['O'] for r in metrics),'max_K':max(r['K'] for r in metrics),'max_U':max(r['U'] for r in metrics),'unassigned_evidence':len(unmapped),'final_tourist_boundary':False}
save(OUT/'audit/Итоги.json',summary)
save(OUT/'audit/Паспорт_сетки.json',{'reference_kazan':str(KAZ),'flat_to_flat_m':250,'side_m':radius,'full_area_m2':3*math.sqrt(3)/2*radius**2,'horizontal_center_step_m':step,'vertical_center_step_m':250,'odd_column_offset_y_m':125,'origin_utm_m':[0,0],'crs':'EPSG:32635','kazan_crs':'EPSG:32639','clip_boundary_sha256':sha(boundaryfile),'cell_assignment':'Same unique-cell rule as Kazan; no arbitrary park centroid; compound point geometry must intersect exactly one hexagon','network_routes_used_for_hex_counts':False,'count_rule':'Unique program_id or review_id per hex_id; separate O/K/U; observed K>0 OR U>0'})
# Map context: existing OSM only, without proposed or modelled route lines.
osm=json.load(open(V4/'sources/OSM_сеть_2026-12-10.json',encoding='utf8'))['elements'];ns={e['id']:e for e in osm if e['type']=='node'}
roads=[];buildings=[]
for w in osm:
 if w['type']!='way' or not w.get('nodes'):continue
 t=w.get('tags',{});cs=[(ns[n]['lon'],ns[n]['lat']) for n in w['nodes']]
 if t.get('highway') and t['highway'] not in ['proposed','construction']:
  from shapely.geometry import LineString
  roads.append(feat(LineString(cs),highway=t['highway']))
 if t.get('building') and len(cs)>=4 and cs[0]==cs[-1]:
  g=Polygon(cs)
  if g.is_valid:buildings.append(feat(g))
gj('04_Улицы_существующие_OSM.geojson',roads);gj('05_Застройка_OSM.geojson',buildings)
shutil.copy2(Path('C:/Users/Vlada/Desktop/кингисепп/Кингисеппское городское поселение/river.geojson'),OUT/'gis/06_Вода.geojson')
widefeatures=[];labels=[]
short={'P01':'Краеведческий музей','P02':'Городище Ям','P03':'Екатерининский собор','P04':'Гостиные дворы','P05':'Манеж','P07':'Ратуша','P09':'Мемориал землякам','P11':'Эстонский корпус','P15':'Парк Романовка','P17':'Музей ЦИТ'}
for pid,g in geoms.items():
 if O[pid] or K[pid] or U[pid]:
  if pid not in hexfor:widefeatures.append(feat(transform(R,g),place_id=pid,name=places[pid]['place'],O=len(O[pid]),K=len(K[pid]),U=len(U[pid])))
  if pid in short:labels.append(feat(transform(R,g.representative_point()),place_id=pid,name=short[pid],O=len(O[pid]),K=len(K[pid]),U=len(U[pid])))
# Split by geometry type for reliable styling in GIS.
for name,types in [('07_Протяжённые_контуры.geojson',['Polygon','MultiPolygon']),('08_Неоднозначные_точки.geojson',['Point','MultiPoint'])]:gj(name,[f for f in widefeatures if f['geometry']['type'] in types])
gj('09_Ориентиры.geojson',labels)
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for f in ['arial.ttf','arialbd.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32635'))
def layer(file,name,subset=None):
 l=QgsVectorLayer(str(OUT/'gis'/file),name,'ogr');assert l.isValid(),file
 if subset:assert l.setSubsetString(subset)
 p.addMapLayer(l);return l
def fill(color,outline='transparent',width=.1,style='solid'):
 return QgsFillSymbol.createSimple(dict(color=color,outline_color=outline,outline_width=str(width),outline_style='no' if outline=='transparent' else style))
def line(color,width=.15,style='solid'):return QgsLineSymbol.createSimple(dict(line_color=color,line_width=str(width),line_style=style))
def symbol(l,s):l.setRenderer(QgsSingleSymbolRenderer(s));return l
cityline=symbol(layer('03_Граница_поиска.geojson','Граница поиска'),fill('transparent','#8e8e8e',.25))
streets=symbol(layer('04_Улицы_существующие_OSM.geojson','Существующие улицы и дорожки'),line('#b9b9b9',.12))
build=symbol(layer('05_Застройка_OSM.geojson','Застройка'),fill('#ededed','#d5d5d5',.06))
water=symbol(layer('06_Вода.geojson','Река Луга'),fill('#e2e2e2','#bdbdbd',.1))
gridbase=symbol(layer('01_Гексагоны_250м_показатели.geojson','Сетка 250 м · все ячейки'),fill('transparent','185,185,185,95',.08))
bg=[cityline,gridbase,streets,build,water]
palette={'O':['#D99BA9','#C46F86','#A54463','#7D2548','#50132E'],'K':['#FAE4C9','#F2C68D','#E39C55','#C3732F','#8F4316'],'U':['#E0F1DE','#B9DCB0','#7FBD8C','#409368','#176347']}
# Exact integer classes suit the small observed range; no 100-review gate or imported Kazan quantiles.
themes={};classes={};label_layers={}
for field,d in [('O',O),('K',K),('U',U)]:
 maximum=summary['max_'+field];classes[field]=list(range(1,maximum+1));colors=palette[field]
 l=layer('01_Гексагоны_250м_показатели.geojson',field+' · уникальные источники',f'"{field}">0')
 root=QgsRuleBasedRenderer.Rule(None)
 for i,v in enumerate(classes[field]):
  ix=0 if maximum==1 else round(i*4/(maximum-1));rr=QgsRuleBasedRenderer.Rule(fill(colors[ix],'#ffffff',.12));rr.setFilterExpression(f'"{field}" = {v}');rr.setLabel(str(v));root.appendChild(rr)
 l.setRenderer(QgsRuleBasedRenderer(root))
 contour=symbol(layer('07_Протяжённые_контуры.geojson',field+' · территории без частоты ячейки',f'"{field}">0'),fill('transparent',colors[3],.5,'dash'))
 uncertain=symbol(layer('08_Неоднозначные_точки.geojson',field+' · общие/составные точки без частоты',f'"{field}">0'),QgsMarkerSymbol.createSimple({'name':'circle','color':'transparent','outline_color':colors[3],'outline_width':'.4','size':'2'}))
 lab=layer('09_Ориентиры.geojson',field+' · подписи ориентиров',f'"{field}">0');symbol(lab,QgsMarkerSymbol.createSimple({'size':'.1','color':'transparent','outline_color':'transparent'}))
 ls=QgsPalLayerSettings();ls.fieldName='name';tf=QgsTextFormat();tf.setFont(QFont('Arial',9));tf.setSize(9);tf.setColor(QColor('#333333'));buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.75);buf.setColor(QColor('white'));tf.setBuffer(buf);ls.setFormat(tf);ls.dist=1.8;lab.setLabeling(QgsVectorLayerSimpleLabeling(ls));lab.setLabelsEnabled(True)
 themes[field]=[lab,uncertain,contour,l,*bg];label_layers[field]=lab
def txt(layout,x,y,w,h,text,size=9,bold=False):
 item=QgsLayoutItemLabel(layout);item.setText(text);font=QFont('Arial');font.setPointSizeF(size);font.setBold(bold);item.setFont(font);item.setMargin(0);item.setFontColor(QColor('#26392f'));layout.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(x,y));item.attemptResize(QgsLayoutSize(w,h));return item
def box(layout,x,y,w,h,color,outline='#ffffff'):
 i=QgsLayoutItemShape(layout);i.setSymbol(fill(color,outline,.1));layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h))
def mapitem(layout,x,y,w,h,ext,layers,key):
 m=QgsLayoutItemMap(layout);m.setId(key);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#8a8a8a'));m.zoomToExtent(ext)
 sb=QgsLayoutItemScaleBar(layout);sb.setStyle('Single Box');sb.setLinkedMap(m);sb.setUnits(Qgis.DistanceUnit.Meters);sb.setUnitsPerSegment(250 if ext.width()<5000 else 1000);sb.setNumberOfSegments(2);sb.setNumberOfSegmentsLeft(0);sb.setUnitLabel('м');sb.setFont(QFont('Arial',8));sb.setBackgroundEnabled(False);layout.addLayoutItem(sb);sb.attemptMove(QgsLayoutPoint(x+4,y+h-10));sb.applyDefaultSize();sb.setUnitsPerSegment(250 if ext.width()<5000 else 1000)
 txt(layout,x+w-10,y+3,8,7,'С ↑',10,True);return m
def extent(g,padding=.12):
 a,b,c,d=g.bounds;w=c-a;h=d-b;return QgsRectangle(a-max(w,h)*padding,b-max(w,h)*padding,c+max(w,h)*padding,d+max(w,h)*padding)
cityext=extent(city,.03)
layouts=[];checks=[]
for field,title,stem in [('O','Официальные туристские маршруты Кингисеппа · 4 программы','01_Официальные_маршруты'),('K','Городские коммерческие экскурсии Кингисеппа · 2 программы','02_Коммерческие_экскурсии'),('U','Городские места в туристских отзывах о Кингисеппе · 5 публикаций','03_Упоминания_в_отзывах')]:
 layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName(stem);layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297));txt(layout,8,3,404,10,title,12)
 d={'O':O,'K':K,'U':U}[field];allgeom=[geoms[pid] for pid,v in d.items() if v and pid in geoms]+[grid[h] for h in grid if len({'O':Oh,'K':Kh,'U':Uh}[field][h])>0]
 detail=extent(unary_union(allgeom),.12)
 if field!='U':
  main=mapitem(layout,8,17,404,232,detail,themes[field],'main_'+field)
  overview=mapitem(layout,12,22,55,82,cityext,[cityline,streets,build,water],'locator_'+field);overview.setZValue(20)
 else:
  overview=mapitem(layout,8,17,182,232,cityext,[l for l in themes[field] if l!=label_layers[field]],'reviews_city')
  main=mapitem(layout,198,17,214,232,detail,themes[field],'reviews_detail')
 indicator=QgsLayoutItemMapOverview('Рамка основного вида',overview);indicator.setLinkedMap(main);indicator.setFrameSymbol(fill('transparent','#444444',.4));overview.overviews().addOverview(indicator)
 txt(layout,8,252,404,8,'Количество '+('официальных программ' if field=='O' else 'коммерческих программ' if field=='K' else 'уникальных отзывов')+' в ячейке сетки 250 м:',10,True)
 for i,v in enumerate(classes[field]):
  ix=0 if len(classes[field])==1 else round(i*4/(len(classes[field])-1));box(layout,8+i*35,264,9,4,palette[field][ix]);txt(layout,20+i*35,261,20,9,str(v),10)
 box(layout,155,264,9,4,'transparent','#b9b9b9');txt(layout,168,260,235,12,'Без окраски: нет локализованного свидетельства в собранных данных.\nКонтуры / пустые кружки: именованные места без однозначной ячейки.',8.4)
 notes={'O':'Учтены локализованные позиции программ; одна программа в ячейке учитывается один раз. У O03 остановки не раскрыты.','K':'Для малого города порог числа отзывов не применяется. Учтены основные остановки; сервисы и необязательные активности исключены.','U':'Корпус: 5 принятых публикаций. Повторы места не увеличивают счёт. Упоминание не является доказательством посещения.'}
 txt(layout,8,276,404,10,notes[field]+'\nОбщие точки городища и протяжённые парки не распределены по сетке. Расчётные пути v4 не создают частот ячеек.',8.3)
 txt(layout,8,288,404,5,'НИР · апробация метода Казани · 10.12.2026 · сетка 250 м · подложка © OpenStreetMap contributors, ODbL 1.0',7.4)
 highlighted=[grid[h] for h in grid if len({'O':Oh,'K':Kh,'U':Uh}[field][h])>0]
 assert all(main.extent().contains(QgsRectangle(*g.bounds)) for g in highlighted)
 p.layoutManager().addLayout(layout);layouts.append((layout,stem));checks.append(dict(map=stem,all_highlighted_cells_in_detail=True,locator_has_no_results=field!='U',unique_counts=True))
p.setTitle('Кингисепп — три карты исходных туристских данных · гексагоны 250 м');p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(layouts[0][0].itemById('main_O').extent(),p.crs()));assert p.write(str(OUT/'gis/Кингисепп_три_карты_250м.qgz'))
for layout,stem in layouts:
 exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
 assert exporter.exportToImage(str(OUT/'maps/png'/(stem+'.png')),png)==QgsLayoutExporter.Success
 assert exporter.exportToPdf(str(OUT/'maps/pdf'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
 print('EXPORTED',stem,flush=True)
method='''КИНГИСЕПП: ТРИ КАРТЫ НА ГЕКСАГОНАЛЬНОЙ СЕТКЕ, v5

Исправлен формат представления относительно v4: основные результаты агрегированы по гексагонам, как в казанской серии 05.12.2026. Сохранены три самостоятельных листа и их палитры: О — бордовая, К — коричневая, У — зелёная. Подложка ахроматическая, подпись сверху небольшая, легенда снизу, схема охвата и редактируемые макеты QGIS. Числовые классы легенды — целые наблюдаемые значения для малого корпуса, а не перенесённые пороги Казани.

РАЗМЕР И ПРОИСХОЖДЕНИЕ СЕТКИ
Размер 250 м означает расстояние между противоположными сторонами, а не длину ребра. Ребро 144,337567 м, площадь полного гексагона 54 126,587737 м². Ориентация и смещения центров соответствуют казанскому паспорту: шаг по X 216,506351 м, по Y 250 м, нечётные столбцы смещены на 125 м. Проекция для Кингисеппа UTM35N (EPSG:32635), для Казани — UTM39N. Начало сетки фиксировано в метрической системе (0,0), идентификаторы воспроизводимы. Сетка пересечена с ранее сохранённой границей поселения. Административный охват не объявлен границей туристского каркаса. Сетка 250 м сохраняется для сопоставимости; её оптимальность для малого города отдельно не доказана.

ЧАСТОТЫ
O — число разных официальных программ с однозначно локализованной позицией; K — число разных действующих коммерческих программ с такой позицией; U — число уникальных принятых публикаций основного корпуса. Одна программа/публикация учитывается в одной ячейке один раз независимо от числа её мест и повторов. В таблицах сохранены связи source_id–hex_id. Частоты нельзя интерпретировать как турпоток.

ГЕОГРАФИЧЕСКАЯ НЕОПРЕДЕЛЁННОСТЬ
Правило Казани сохранено: точечная геометрия должна попадать ровно в одну ячейку; компактный полигон не более 230 м по габариту — целиком содержаться в одной ячейке. Это условие перенесено из расчётного кода Казани, а не введено как новый порог отзывов. Несколько точек одного комплекса не размножают частоту; если они пересекают несколько ячеек, комплекс остаётся без однозначной ячейки. Общая точка городища P02 обозначает территорию Летнего сада/городища, а не точное место наблюдения: её нельзя выдавать за локализованную ячейку. P15 Романовка — протяжённая территория: полный контур показан отдельно, без переноса частоты на все пересечённые ячейки и без произвольного центроида. Это отличается от расчётного якоря маршрутизации v4: якорь не становится новым свидетельством посещения.

Неопределённые точки и территории имеют собственные знаки, а все неотнесённые свидетельства сохранены в таблице 05. Места без геометрии (включая P06) не получили выдуманной позиции. Неподсвеченная ячейка означает отсутствие локализованного свидетельства в текущем корпусе, а не доказанное отсутствие туристской деятельности. Вне bbox снимка OSM базовые улицы и застройка отсутствуют; муниципальная граница и водный слой продолжаются. Фоновая сетка покрывает весь муниципальный охват.

ГРАНИЦЫ КАРКАСА
Сохранён критерий наблюдаемой ячеечной опоры K>0 ИЛИ U>0; официальное предложение — отдельный слой. Файл 02 содержит такие ячейки, без выпуклой оболочки, заполнения разрывов или обязательной непрерывности. Это предварительная ячеечная опора, а не окончательная внешняя граница: Романовка и городище представлены вне точных ячеечных частот, P06 не уточнён. Расчётные связи v4 остаются вспомогательным материалом: они не подтверждённые GPS-треки и не основание подсвечивать пересечённые гексагоны. Сценарные буферы v4 не используются как основной результат. Установление окончательного каркаса требует уточнения географии и подтверждения проходов. Местный опрос не ограничивается туристскими ячейками и не добавляется к U.

ОТБОР
Включены 4 официальные программы; одна (O03) без именованных остановок, поэтому не создаёт частот. Включены 2 действующие коммерческие программы без порога отзывов; O/K различаются от ролей сервисов. Основной корпус — 5 принятых публикаций, 8 пар публикация–место; дополнительные отзывы из v3 отдельно и не смешиваются с U. Казанский коммерческий отбор с порогом 100 отзывов не изменён. Различие отбора явно фиксируется при сравнении городов.

СОХРАННОСТЬ
Исходные файлы, выпуски v3/v4 и казанские материалы не редактировались. Файлы контрольной проверки сохранены в audit. Новая версия — самостоятельный комплект, а не замена исходников. Студенческий проект и предложенные в нём пути не использованы. Основные источники остановок и отзывов — реестры v3, геометрия — v4; источник оформления — tourism_maps_20261205. Полные исходные публикации не копировались в этот выпуск.
'''
(OUT/'Методика_и_отличия_от_v4.txt').write_text(method,encoding='utf8')
cards=''.join(f'<h2>{title}</h2><p><a href="maps/pdf/{stem}.pdf">PDF A3</a> · <a href="maps/png/{stem}.png">PNG 300 dpi</a></p><img src="maps/png/{stem}.png" alt="{title}">' for _,title,stem in [('O','Официальные маршруты','01_Официальные_маршруты'),('K','Коммерческие экскурсии','02_Коммерческие_экскурсии'),('U','Упоминания в отзывах','03_Упоминания_в_отзывах')])
report=f'<!doctype html><html lang="ru"><meta charset="utf-8"><title>Кингисепп — три карты по гексагонам</title><style>body{{font:17px/1.6 Arial;max-width:1180px;margin:36px auto;padding:0 24px;color:#26392f}}img{{width:100%;border:1px solid #ddd}}pre{{white-space:pre-wrap;font:inherit}}a{{color:#245e89}}</style><h1>Кингисепп: три карты на сетке 250 м</h1><p>Исправлено представление результатов: используется схема Казани — О, К и У по гексагонам. Частоты парков не размножаются по территории; расчётные пути не окрашивают ячейки.</p><p>{summary["grid_cells"]} ячеек в муниципальном охвате; с данными О — {summary["cells_O"]}, К — {summary["cells_K"]}, У — {summary["cells_U"]}. Это география локализованных свидетельств, а не окончательные границы всего каркаса.</p><p><a href="gis/Кингисепп_три_карты_250м.qgz">Проект QGIS</a> · <a href="tables/01_Показатели_гексагонов.csv">Показатели ячеек</a> · <a href="tables/05_Свидетельства_без_ячейки.csv">Свидетельства без ячейки</a></p>{cards}<h2>Методика и ограничения</h2><pre>{html.escape(method)}</pre></html>'
(OUT/'00_Обзор_трёх_карт.html').write_text(report,encoding='utf8')
union=unary_union(list(grid.values()));overlap=sum(g.area for g in grid.values())-union.area
assert city.symmetric_difference(union).area<.01 and abs(overlap)<.01
assert all(g.is_valid and not g.is_empty for g in grid.values())
assert len({r['hex_id'] for r in metrics})==len(metrics)
after={str(f):sha(f) for f in sourcefiles};assert before==after
save(OUT/'audit/Проверки.json',dict(grid_valid=True,covered_city_difference_m2=city.symmetric_difference(union).area,overlap_m2=overlap,unique_ids=True,source_files_checked=len(before),previous_packages_and_kazan_unchanged=before==after,layouts=checks))
save(OUT/'audit/Исходники_контрольные_суммы.json',before)
shutil.copy2(Path(__file__),OUT/'code/build_hex_maps.py')
print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
