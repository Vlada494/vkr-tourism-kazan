from pathlib import Path
import json,shutil,hashlib,html
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase,QFontMetrics

BASE=Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name=='code' else Path(__file__).resolve().parents[2]
WORK=BASE/'work/kingisepp_v8';OUT=BASE/'outputs/Кингисепп_карты_единый_стиль_v8'
V4=BASE/'outputs/Кингисепп_геопривязка_и_маршруты_2026-12-10_v4';V5=BASE/'outputs/Кингисепп_три_карты_гексагоны_250м_v5';V6=BASE/'outputs/Кингисепп_границы_каркаса_ОКУ_250м_v6';V7=BASE/'outputs/Кингисепп_проверка_методики_Казани_v7'
for d in ['gis','maps/png','maps/pdf','archive/png','archive/pdf','audit','code','sources']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sourcefiles=[p for root in [V4,V5,V6,V7] for p in root.rglob('*') if p.is_file()];before={str(p):sha(p) for p in sourcefiles}
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def copy(src,name):shutil.copy2(src,OUT/'gis'/name)
for n in ['roads','buildings','parks','water','waterways']:copy(WORK/(n+'.geojson'),'osm_'+n+'.geojson')
shutil.copy2(WORK/'basemap_source.json',OUT/'sources/Подложка_OSM_источник.json');shutil.copy2(WORK/'osm_full_city.osm',OUT/'sources/OSM_полный_охват.osm')
for src,name in [(V7/'gis/01_Все_ячейки_доли_и_отбор.geojson','current_metrics.geojson'),(V7/'gis/02_Граница_по_казанскому_правилу.geojson','current_boundary.geojson'),(V5/'gis/01_Гексагоны_250м_показатели.geojson','early_metrics.geojson'),(V5/'gis/03_Граница_поиска.geojson','city_boundary.geojson'),(V5/'gis/06_Вода.geojson','luga_background.geojson'),(V4/'gis/01_Геопривязанные_места.geojson','v4_places_all.geojson'),(V4/'gis/07_Точки_мест.geojson','v4_points.geojson'),(V4/'gis/08_Территории_мест.geojson','v4_areas.geojson'),(V4/'gis/04_Реконструкции_по_сети.geojson','v4_routes.geojson'),(V4/'gis/06_Сценарные_полосы_20_40_80м.geojson','v4_corridor_scenarios.geojson'),(V6/'gis/10_Гексагоны_каркаса_ОКУ.geojson','v6_framework_hex.geojson'),(V6/'gis/12_Граница_туристского_каркаса_ОКУ.geojson','v6_boundary.geojson'),(V5/'gis/07_Протяжённые_контуры.geojson','early_wide_areas.geojson'),(V5/'gis/08_Неоднозначные_точки.geojson','early_wide_points.geojson')]:copy(src,name)
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32635'))
def load(f,n,subset=None):
 l=QgsVectorLayer(str(OUT/'gis'/f),n,'ogr');assert l.isValid(),n
 if subset:assert l.setSubsetString(subset)
 l.setLabelsEnabled(False);p.addMapLayer(l);return l
def fill(c,o='transparent',w=.1,style='solid'):return QgsFillSymbol.createSimple(dict(color=c,outline_color=o,outline_width=str(w),outline_style='no' if o=='transparent' else style))
def line(c,w=.2,style='solid'):return QgsLineSymbol.createSimple(dict(line_color=c,line_width=str(w),line_style=style))
def style(l,s):l.setRenderer(QgsSingleSymbolRenderer(s));return l
def dot(c,size=2,o='white'):return QgsMarkerSymbol.createSimple(dict(name='circle',color=c,size=str(size),outline_color=o,outline_width='.22'))
city=style(load('city_boundary.geojson','Муниципальная граница'),fill('transparent','#8e8e8e',.25))
roads=style(load('osm_roads.geojson','OSM · улицы и дорожки'),line('#b9b9b9',.12))
buildings=style(load('osm_buildings.geojson','OSM · здания'),fill('#ededed','#d5d5d5',.06))
parks=style(load('osm_parks.geojson','OSM · зелёные территории'),fill('#f1f3ef'))
water=style(load('osm_water.geojson','OSM · водоёмы'),fill('#d4e4eb','#b6cdd6',.08))
luga=style(load('luga_background.geojson','Луга · сохранённая геометрия OSM'),fill('#d4e4eb','#b6cdd6',.08))
waterways=style(load('osm_waterways.geojson','OSM · водотоки'),line('#b6cdd6',.18))
grid=style(load('current_metrics.geojson','Сетка 250 м · без подписей'),fill('transparent','185,185,185,70',.075))
bg=[city,grid,roads,buildings,water,luga,waterways,parks];overviewbg=[city,roads,buildings,water,luga,waterways,parks]
pal={'O':['#d99ba9','#c46f86','#a54463','#7d2548','#50132e'],'K':['#fae4c9','#f2c68d','#e39c55','#c3732f','#8f4316'],'U':['#e0f1de','#b9dcb0','#7fbd8c','#409368','#176347']}
def integers(file,field,name):
 l=load(file,name,f'"{field}">0');vals=sorted({int(f[field]) for f in l.getFeatures()});root=QgsRuleBasedRenderer.Rule(None);legend=[]
 for i,v in enumerate(vals):
  c=pal[field][0 if len(vals)==1 else round(4*i/(len(vals)-1))];r=QgsRuleBasedRenderer.Rule(fill(c,'#ffffff',.12));r.setFilterExpression(f'"{field}"={v}');r.setLabel(str(v));root.appendChild(r);legend.append((str(v),fill(c,'#ffffff',.12)))
 l.setRenderer(QgsRuleBasedRenderer(root));l.setOpacity(.72);return l,legend
def extent(l):return QgsCoordinateTransform(l.crs(),p.crs(),p).transformBoundingBox(l.extent())
ext=extent(load('current_boundary.geojson','Расчётный охват для оформления'))
ext.combineExtentWith(extent(load('v6_boundary.geojson','Сравнительный охват для оформления')))
ext.combineExtentWith(extent(load('v4_routes.geojson','Охват связей для оформления')))
ext.grow(max(ext.width(),ext.height())*.08);cityext=extent(city);cityext.grow(max(cityext.width(),cityext.height())*.025)
for l in list(p.mapLayers().values()):
 if 'охват для оформления' in l.name().lower():p.removeMapLayer(l)
def txt(layout,x,y,w,h,t,size=9,bold=False):
 i=QgsLayoutItemLabel(layout);i.setText(t);f=QFont('Arial');f.setPointSizeF(size);f.setBold(bold);i.setFont(f);i.setMargin(0);i.setFontColor(QColor('#26392f'));layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def box(layout,x,y,w,h,s):
 i=QgsLayoutItemShape(layout);i.setSymbol(s);layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h))
def mapitem(layout,x,y,w,h,e,layers,key):
 m=QgsLayoutItemMap(layout);m.setId(key);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#939393'));m.zoomToExtent(e);return m
maps=[];checks=[]
def sheet(stem,title,layers,unit,items,archive=False):
 l=QgsPrintLayout(p);l.initializeDefaults();l.setName(stem);l.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
 txt(l,8,3,404,10,title,12)
 ov=mapitem(l,8,17,96,230,cityext,overviewbg,'city_overview');main=mapitem(l,112,17,300,230,ext,[*layers,*bg],'detail')
 ind=QgsLayoutItemMapOverview('Рамка увеличения',ov);ind.setLinkedMap(main);ind.setFrameSymbol(fill('transparent','#444444',.4));ov.overviews().addOverview(ind)
 txt(l,8,252,404,7,unit,10,True)
 # Two legend rows allow the five fixed classes plus semantic keys without dense text.
 count=len(items);columns=min(count,5);cw=404/columns
 for i,(label,symbol) in enumerate(items):
  row=i//columns;col=i%columns;x=8+col*cw;y=264+row*13
  if isinstance(symbol,QgsLineSymbol):
   from qgis.PyQt.QtCore import QPointF
   from qgis.PyQt.QtGui import QPolygonF
   item=QgsLayoutItemPolyline(QPolygonF([QPointF(x,y+2),QPointF(x+9,y+2)]),l);item.setSymbol(symbol);l.addLayoutItem(item)
  elif isinstance(symbol,QgsMarkerSymbol):
   item=QgsLayoutItemMarker(l);item.setSymbol(symbol);l.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(x+4,y+2))
  else:box(l,x,y,9,4,symbol)
  txt(l,x+12,y-4,cw-14,12,label,8.5)
 txt(l,8,289,404,5,'Подложка: © OpenStreetMap contributors, ODbL 1.0',6.8)
 p.layoutManager().addLayout(l);maps.append((l,stem,title,archive));checks.append(dict(map=stem,archive=archive,object_labels=False,extra_explanation_labels=False,common_detail_extent=main.extent().toString(),full_city_osm_background=True))
 return l
# Current source maps take their already-calculated frequencies from v7, matching the latest framework.
for f,title,stem in [('O','Официальное туристское предложение Кингисеппа','01_Официальные_программы'),('K','Коммерческие экскурсии Кингисеппа','02_Коммерческие_программы'),('U','Упоминания Кингисеппа в туристских отзывах','03_Туристские_отзывы')]:
 l,legend=integers('current_metrics.geojson',f,stem);sheet(stem,title,[l],'Количество '+('официальных программ' if f=='O' else 'коммерческих программ' if f=='K' else 'уникальных публикаций')+' в ячейке 250 м',legend)
border=style(load('current_boundary.geojson','Каркас v7 · граница'),fill('transparent','#591c35',.8))
con=style(load('current_metrics.geojson','Каркас v7 · связи','"connector"=1'),fill('#eadbc1','#ffffff',.12))
off=style(load('current_metrics.geojson','Каркас v7 · О вне границы','"official_only"=1 AND "included"=0'),fill('215,141,137,148','#b96b68',.12))
inten=load('current_metrics.geojson','Каркас v7 · средняя доля','"tourism"=1');root=QgsRuleBasedRenderer.Rule(None);legend=[]
for (lo,hi,label),c in zip([(0,1,'До 1'),(1,5,'Более 1-5'),(5,10,'Более 5-10'),(10,20,'Более 10-20'),(20,100,'Более 20')],pal['U']):
 r=QgsRuleBasedRenderer.Rule(fill(c,'#7c9084',.08));r.setFilterExpression(f'"index_pct">{lo} AND "index_pct"<={hi}');root.appendChild(r);legend.append((label,fill(c)))
inten.setRenderer(QgsRuleBasedRenderer(root));inten.setOpacity(.62)
legend.extend([('Граница каркаса',line('#591c35',.8)),('Связующие ячейки',fill('#eadbc1')),('Официальное предложение\nвне каркаса',fill('215,141,137,148'))])
sheet('04_Туристский_каркас','Туристский каркас Кингисеппа',[border,inten,con,off],'Средняя доля упоминаний в источниках, %',legend)
points=style(load('v4_points.geojson','Геопривязка v4 · показанные точки',"place_id IN ('P01','P02','P03','P04','P05','P09','P11','P17')"),dot('#4c5b62',2.2))
areas=style(load('v4_areas.geojson','Геопривязка v4 · именованные территории',"place_id IN ('P07','P08','P15','P25')"),fill('148,180,136,35','#8fa984',.2))
corr=style(load('v4_corridor_scenarios.geojson','Геопривязка v4 · сценарная полоса','"half_width_m"=40'),fill('226,175,97,65','#d8b576',.15))
ro=style(load('v4_routes.geojson','Геопривязка v4 · официальные связи',"program IN ('O01','O04')"),line('#7d2548',.6))
rk=style(load('v4_routes.geojson','Геопривязка v4 · коммерческие связи',"program IN ('C01','C05')"),line('#a36d3b',.6))
sheet('05_Геопривязка_и_расчётные_связи','Геопривязка мест и расчётные связи Кингисеппа',[points,ro,rk,corr,areas],'Условные обозначения',[('Геопривязанные места',dot('#4c5b62',2.2)),('Официальные программы:\nрасчётные связи',line('#7d2548',.6)),('Коммерческие программы:\nрасчётные связи',line('#a36d3b',.6)),('Сценарная полоса ±40 м',fill('226,175,97,65')),('Именованные территории',fill('148,180,136,35','#8fa984',.2))])
# Every distinct earlier map is retained in a separate comparison section, without silently replacing it.
vb=style(load('v6_boundary.geojson','Сравнение v6 · граница'),fill('transparent','#591c35',.8))
vf=style(load('v6_framework_hex.geojson','Сравнение v6 · точные частоты','"frequency_support"=1'),fill('167,80,111,85','#ffffff',.12))
vt=style(load('v6_framework_hex.geojson','Сравнение v6 · территориальная опора','"territory_only"=1'),fill('240,210,182,115','#ffffff',.12))
sheet('06_Сравнение_контур_ОКУ_v6','Объединённый охват О/К/У Кингисеппа — сравнительный вариант',[vb,vf,vt],'Условные обозначения',[('Контур объединённого охвата',line('#591c35',.8)),('Локализованные свидетельства',fill('167,80,111,85')),('Именованные территории',fill('240,210,182,115'))],True)
for f,title,stem in [('O','Официальное предложение — ранняя геопривязка','07_Сравнение_официальные_v5'),('K','Коммерческие экскурсии — ранняя геопривязка','08_Сравнение_коммерческие_v5'),('U','Туристские отзывы — ранняя геопривязка','09_Сравнение_отзывы_v5')]:
 l,legend=integers('early_metrics.geojson',f,stem)
 wide=style(load('early_wide_areas.geojson',stem+' · контуры',f'"{f}">0'),fill('transparent',pal[f][3],.4,'dash'))
 vague=style(load('early_wide_points.geojson',stem+' · общие точки',f'"{f}">0'),dot('transparent',2,pal[f][3]))
 legend.extend([('Территория без частоты ячейки',line(pal[f][3],.4,'dash')),('Общая точка / комплекс',dot('transparent',2,pal[f][3]))])
 sheet(stem,'Кингисепп. '+title,[vague,wide,l],'Количество '+('официальных программ' if f=='O' else 'коммерческих программ' if f=='K' else 'уникальных публикаций')+' в ячейке 250 м',legend,True)
# All labels are disabled, including layers hidden from the print layouts.
for l in p.mapLayers().values():l.setLabelsEnabled(False)
p.setTitle('Кингисепп — единый стиль карт, v8');p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext,p.crs()));assert p.write(str(OUT/'gis/Кингисепп_единый_стиль.qgz'))
for layout,stem,title,archive in maps:
 folder='archive' if archive else 'maps';ex=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
 assert ex.exportToImage(str(OUT/folder/'png'/(stem+'.png')),png)==QgsLayoutExporter.Success
 assert ex.exportToPdf(str(OUT/folder/'pdf'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
 print('EXPORTED',stem,flush=True)
assert before=={str(f):sha(f) for f in sourcefiles}
manifest=[]
for layout,stem,title,archive in maps:
 manifest.append(dict(map=stem,title=title,archive=archive,source_version='v7' if stem[:2] in ['01','02','03','04'] else 'v4' if stem.startswith('05') else 'v6' if stem.startswith('06') else 'v5',labels=False))
save(OUT/'audit/Реестр_карт.json',manifest);save(OUT/'audit/Оформление_и_сохранность.json',dict(only_presentation_changed=True,analytical_sources_unchanged=True,source_files_checked=len(before),all_layers_labels_disabled=all(not l.labelsEnabled() for l in p.mapLayers().values()),maps=checks));save(OUT/'audit/Исходники_контрольные_суммы.json',before)
for f in WORK.glob('*.py'):shutil.copy2(f,OUT/'code'/f.name)
notes='''ЕДИНАЯ СТИЛИСТИКА КАРТ КИНГИСЕППА, v8

На листах оставлены карта (обзор города слева и общий увеличенный фрагмент справа), название сверху, условные обозначения снизу. Подписи объектов, числовые подписи на карте, северные стрелки, масштабные линейки, формулы, методические абзацы и служебные подписи удалены. Атрибуция OSM оставлена внутри нижнего блока легенды. Все листы A3, PNG 300 dpi и PDF. Размер окон, охват, шрифты, подложка и оформление рамок едины.

ОСНОВНОЙ КОМПЛЕКТ — 5 карт
01–03: официальные программы, коммерческие программы и отзывы по уже рассчитанным данным v7; таким образом, они согласованы с последним туристским каркасом. Это не повторное изменение методики и не новые частоты: использованы готовые поля v7. Палитры — бордовая, коричневая, зелёная. Исходные частоты и слои сохранены в gis/current_metrics.geojson.
04: последний каркас v7, 18 исходных и 8 связующих ячеек; частоты, доли, контур и правила включения не изменены.
05: геопривязка и расчётные связи v4; девять участков сохранены как расчётные, сценарная полоса ±40 м не превращена в границу каркаса.

АРХИВНЫЕ СРАВНЕНИЯ — 4 карты
06: контур О/К/У v6 (22 ячейки), самостоятельный сравнительный вариант. Он не переименован в результат казанской методики.
07–09: три ранние карты v5 с первоначальными частотами и отдельными знаками протяжённых территорий. Их данные сохранены без изменений. Они отличаются от основного комплекта географическими правилами прежнего выпуска и не подменяют v7.

ПОДЛОЖКА
Единая векторная подложка OpenStreetMap: улицы, дорожки, здания, зелёные территории, водотоки и водоёмы. Снимок API 10.12.2026 расширен до всего муниципального охвата и небольшого запаса; источник, bbox, хеш и лицензия в sources. Сохранённая геометрия Луги дополняет водный фон. Новая выгрузка используется только для оформления, аналитическая сеть и значения не пересчитывались. Неполнота OSM остаётся возможной. Это офлайн-векторная подложка, интернет-подключение при открытии QGIS не требуется.

В PDF масштаб не подписан по просьбе пользователя: для измерений использовать проект QGIS или геоданные. Единицы гексагональной сетки сохранены в легендах. Сервисные и методические тексты не нанесены на карты. © OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright

ПРОЕКТ
gis/Кингисепп_единый_стиль.qgz — 9 редактируемых макетов, относительные пути. Переносить всю папку. Первоначальные пакеты v4–v7 не изменены; контрольные суммы повторно проверены. Студенческий проект не использован.
'''
(OUT/'Пояснения_к_комплекту.txt').write_text(notes,encoding='utf8')
def card(stem,title,archive):
 folder='archive' if archive else 'maps';return f'<article><h2>{html.escape(title)}</h2><p><a href="{folder}/pdf/{stem}.pdf">PDF A3</a> · <a href="{folder}/png/{stem}.png">PNG 300 dpi</a></p><img src="{folder}/png/{stem}.png" loading="lazy" alt="{html.escape(title)}"></article>'
report='<!doctype html><html lang="ru"><meta charset="utf-8"><title>Кингисепп — карты в едином стиле</title><style>body{font:17px/1.6 Arial;max-width:1180px;margin:36px auto;padding:0 24px;color:#26392f}img{width:100%;border:1px solid #ddd}pre{white-space:pre-wrap;font:inherit}a{color:#245e89}article{margin:28px 0 42px}</style><h1>Кингисепп: карты в едином стиле</h1><p>Название, карта и легенда. Без подписей объектов и методических абзацев. На каждом листе — подложка OpenStreetMap всего города.</p><p><a href="gis/Кингисепп_единый_стиль.qgz">Проект QGIS с девятью макетами</a> · <a href="Пояснения_к_комплекту.txt">Пояснения к версиям</a></p><h2>Основной комплект</h2>'
report+=''.join(card(stem,title,archive) for _,stem,title,archive in maps if not archive)
report+='<h2>Архивные сравнения</h2><p>Эти карты переоформлены для прослеживаемости. Они сохраняют прежние географические правила и не подменяют последний каркас.</p>'
report+=''.join(card(stem,title,archive) for _,stem,title,archive in maps if archive)
report+='<h2>Источники и оформление</h2><pre>'+html.escape(notes)+'</pre></html>'
(OUT/'00_Все_карты_Кингисеппа.html').write_text(report,encoding='utf8')
print('DONE',len(maps),'layouts',flush=True)
