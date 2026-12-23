"""Три самостоятельных картографических листа. Данные не пересчитываются."""
from pathlib import Path
import os, sys, json, shutil, argparse
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase, QFont, QColor, QFontMetrics

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--source',type=Path,default=ROOT/'outputs/tourism_20261204')
parser.add_argument('--output',type=Path,default=ROOT/'outputs/tourism_maps_20261205')
args=parser.parse_args(); SRC=args.source.resolve(); OUT=args.output.resolve()
assert SRC!=OUT
for directory in ['gis','maps/pdf','maps/png','tables','code']:(OUT/directory).mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(SRC/'code'))
from maps_m import txt, rect, stroke, frame, north, overview_indicator, dot, line_symbol
from series_layout import linked_scale

app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for filename in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+filename)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();assert p.read(str(SRC/'gis/Kazan_Tourism_20261204.qgz'))
lm=p.layoutManager()
old_offer=next(l for l in lm.layouts() if l.name().startswith('01б'))
old_reviews=next(l for l in lm.layouts() if l.name().startswith('02'))
bg_names={'Граница Казани · только контур','Основные дороги · обзор','Основные дороги · фрагменты','Второстепенные улицы · обзор','Второстепенные улицы · фрагменты','Пешеходные дорожки','Застройка','Реки и каналы · оси','Вода · полные полигоны','Жилые и промышленные кварталы','Природные территории'}
citybg=[l for l in old_reviews.itemById('T2_overview').layers() if l.name() in bg_names]
detailbg=[l for l in old_reviews.itemById('T2_detail').layers() if l.name() in bg_names]
cityextent=QgsRectangle(old_reviews.itemById('T2_overview').extent())
review_detail_extent=QgsRectangle(old_reviews.itemById('T2_detail').extent())
themes={field:[l for l in old_offer.itemById('T1_'+str(index)).layers() if l.name() not in bg_names] for index,field in enumerate(['O','K'])}
review_themes=[l for l in old_reviews.itemById('T2_detail').layers() if l.name() not in bg_names]
review_no_labels=[l for l in review_themes if not l.name().startswith('Ориентиры') and l.name()!='Основные ориентиры']
hexes={field:next(l for l in p.mapLayers().values() if l.name()==field+' · локализованные позиции') for field in ['O','K','U']}

# Переносимый проект: все источники находятся рядом, прежний выпуск не меняется.
for layer in p.mapLayers().values():
 raw=layer.source(); source=Path(raw.split('|')[0]); target=OUT/'gis'/source.name
 if source.is_file() and not target.exists():shutil.copy2(source,target)
 if source.is_file():layer.setDataSource(str(target)+raw[len(str(source)):],layer.name(),layer.providerType())
 assert layer.isValid(),layer.name()
for layout in list(lm.layouts()):lm.removeLayout(layout)

def sheet(name,title):
 layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName(name)
 layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
 txt(layout,8,4,404,9,title,12,False,'#26392F')
 return layout

def scale(layout,map_item,x,y):
 before={id(i) for i in layout.items()};linked_scale(layout,map_item,x,y)
 scales=[i for i in layout.items() if isinstance(i,QgsLayoutItemScaleBar) and id(i) not in before]
 # SIP wrappers may be recreated: disable the background on every scale bar.
 for item in layout.items():
  if isinstance(item,QgsLayoutItemScaleBar):item.setBackgroundEnabled(False);item.setFrameEnabled(False)

def mapitem(layout,x,y,w,h,extent,layers,key):
 item=frame(layout,x,y,w,h,extent,layers,key)
 scale(layout,item,x+4,y+h-10);north(layout,x+w-7,y+8)
 return item

def inset(layout,detail):
 # Small city locator has no results and no object labels.
 locator=frame(layout,12,23,63,76,cityextent,citybg,'city_locator')
 locator.setZValue(20)
 overview_indicator(locator,detail)
 return locator

def legend(layout,title,classes,colors,other=False,linecolor='#387C62'):
 txt(layout,8,253,404,7,title,10,True)
 for i,((a,b),color) in enumerate(zip(classes,colors)):
  x=8+i*47;rect(layout,x,263,9,4,color,'#FFFFFF',.1)
  tag=str(a) if a==b else f'{a}-{b}' if i<4 else (f'{a}+' if b==100 else f'{a}-{b}')
  txt(layout,x+12,260,32,8,tag,10)
 stroke(layout,[(253,265),(265,265)],linecolor,.4,'dash')
 txt(layout,269,259,143,11,'Протяжённые места: контуры и линии\n(без распределения частоты по ячейкам)',8.3)
 if other:
  marker=QgsLayoutItemShape(layout);marker.setShapeType(QgsLayoutItemShape.Ellipse)
  marker.setSymbol(QgsFillSymbol.createSimple({'color':'255,255,255,0','outline_color':'#C08458','outline_width':'.25'}))
  layout.addLayoutItem(marker);marker.attemptMove(QgsLayoutPoint(253,273));marker.attemptResize(QgsLayoutSize(2,2))
  txt(layout,258,270,154,7,'Показ из транспорта / необязательная остановка',8.3)

def notes(layout,text):
 txt(layout,8,278,404,8,text,8.4,False,'#46554B')
 txt(layout,8,288,404,5,'Данные: выпуск 04.12.2026. Оформление: 05.12.2026. Подложка © OpenStreetMap contributors.',7.3,False,'#58635C')

palette={'O':['#D99BA9','#C46F86','#A54463','#7D2548','#50132E'],'K':['#FAE4C9','#F2C68D','#E39C55','#C3732F','#8F4316'],'U':['#E0F1DE','#B9DCB0','#7FBD8C','#409368','#176347']}
# Бордовая палитра применяется и к данным карты, и к легенде.
renderer=hexes['O'].renderer()
for index,color in enumerate(palette['O']):
 rule=renderer.rootRule().children()[index]
 symbol=rule.symbol().clone();symbol.setColor(QColor(color));rule.setSymbol(symbol)
for layer in themes['O']:
 if layer.name().startswith('O · именованные'):
  symbol=layer.renderer().symbol()
  if layer.geometryType()==QgsWkbTypes.PolygonGeometry:
   symbol.symbolLayer(0).setStrokeColor(QColor('#7D2548'))
  else:symbol.setColor(QColor('#7D2548'))
classes={'O':[(1,1),(2,3),(4,6),(7,12),(13,100)],'K':[(1,1),(2,3),(4,7),(8,12),(13,100)],'U':[(1,4),(5,14),(15,39),(40,99),(100,570)]}
maps=[];checks=[]
for field,title,stem in [('O','Официальные туристские маршруты Казани (33 маршрута)','01_Официальные_маршруты'),('K','Городские коммерческие экскурсии Казани (26 программ)','02_Коммерческие_экскурсии')]:
 layout=sheet(stem,title)
 extent=QgsRectangle(hexes[field].extent());extent.grow(max(extent.width(),extent.height())*.07)
 main=mapitem(layout,8,17,404,232,extent,[*themes[field],*detailbg],'main_'+field)
 locator=inset(layout,main)
 legend(layout,'Количество '+('официальных маршрутов' if field=='O' else 'коммерческих программ')+' в ячейке сетки 250 м:',classes[field],palette[field],field=='K','#7D2548' if field=='O' else '#A36D3B')
 notes(layout,'Учтены локализованные позиции программ; пунктир и контуры не восстанавливают трассу маршрута.' if field=='O' else 'Отбор: не менее 100 отзывов за 2024-2026 годы и отзыв 2026 года. Показ из транспорта и необязательные остановки не входят в частоту ячейки.')
 # Every highlighted hexagon is fully inside the main map.
 covered=all(main.extent().contains(feature.geometry().boundingBox()) for feature in hexes[field].getFeatures())
 assert covered
 checks.append({'map':stem,'all_highlighted_cells_in_main':covered,'city_locator_without_results':all(l.name() in bg_names for l in locator.layers()),'extent_indicator_linked':locator.overviews().asList()[0].linkedMap()==main})
 lm.addLayout(layout);maps.append((layout,stem))

layout=sheet('03_Упоминания_в_отзывах','Городские места в туристских отзывах о Казани')
overview=mapitem(layout,8,17,182,232,cityextent,[*review_no_labels,*citybg],'reviews_city')
detail=mapitem(layout,198,17,214,232,review_detail_extent,[*review_themes,*detailbg],'reviews_detail')
overview_indicator(overview,detail)
legend(layout,'Количество упоминаний в ячейке сетки 250 м (уникальных отзывов):',classes['U'],palette['U'])
notes(layout,'Корпус: 570 отзывов. Повтор названия в одном отзыве не увеличивает счёт. Рамка на общем виде показывает увеличенный фрагмент справа.\nУпоминание места не является подтверждением посещения.')
checks.append({'map':'03_Упоминания_в_отзывах','overview_object_labels_removed':not any(l.labelsEnabled() for l in overview.layers()),'extent_indicator_linked':overview.overviews().asList()[0].linkedMap()==detail})
lm.addLayout(layout);maps.append((layout,'03_Упоминания_в_отзывах'))

used=set()
for layout,stem in maps:
 for item in layout.items():
  if isinstance(item,QgsLayoutItemMap):used.update(l.id() for l in item.layers())
  if isinstance(item,QgsLayoutItemScaleBar):assert not item.hasBackground()
for key in list(p.mapLayers()):
 if key not in used:p.removeMapLayer(key)
p.setTitle('Три карты исходных туристских данных · 05.12.2026')
p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(maps[0][0].itemById('main_O').extent(),p.crs()))
p.setFileName(str(OUT/'gis/Kazan_Three_Maps_20261205.qgz'));assert p.write()
for layout,stem in maps:
 layout.renderContext().setDpi(300);exporter=QgsLayoutExporter(layout)
 pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
 png=QgsLayoutExporter.ImageExportSettings();png.dpi=300
 assert exporter.exportToPdf(str(OUT/'maps/pdf'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
 assert exporter.exportToImage(str(OUT/'maps/png'/(stem+'.png')),png)==QgsLayoutExporter.Success
 print('EXPORTED',stem,flush=True)
(OUT/'tables/Проверка_оформления.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
for source in (SRC/'tables').glob('*.csv'):shutil.copy2(source,OUT/'tables'/source.name)
shutil.copy2(Path(__file__),OUT/'code/format_three_maps.py')
print('DONE',flush=True)
