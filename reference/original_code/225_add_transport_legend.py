from pathlib import Path
import json,shutil,html
from qgis.core import *
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase,QFontMetrics
root=Path(__file__).resolve().parents[1]/'outputs/Транспортная_основа_Казани_2026-12-06'
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Transport.qgz'))
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
assert QFontMetrics(QFont('Arial')).inFont('К')
layers={l.source().split('layername=')[-1]:l for l in p.mapLayers().values()}
spec={
 'routes_bus':('Автобусные маршруты','#388b58','line'),
 'routes_trolleybus':('Троллейбусные маршруты','#277fbc','line'),
 'routes_tram':('Трамвайные маршруты','#df842c','line'),
 'routes_subway':('Метро · маршруты','#a44896','line'),
 'stops':('Остановки и станции','#315a78','circle'),
 'metro_entrances':('Входы в метро','#a44896','diamond'),
 'drive_candidates':('Автомобильные дороги','#b8b8b8','line'),
 'rail_infrastructure':('Рельсовая инфраструктура','#7f658a','dash'),
 'kazan_boundary':('Граница Казани','#363e48','boundary'),
 'walk_candidates':('Пешеходные пути','#a58d62','dot'),
 'crossings':('Переходы и светофоры','#d5772b','triangle'),
 'barriers':('Барьеры и ограничения','#4d4d4d','cross2'),
 'parking':('Парковки · точки представления','#376c9b','square'),
 'roads_all':('Все улицы и пути · исходные OSM','#aaaaaa','line'),
 'tourism_hex250_reference':('Сетка 250 м · исходные К, У, О','#bbbbbb','grid')}
primary=['routes_bus','routes_trolleybus','routes_tram','routes_subway','stops','metro_entrances','drive_candidates','rail_infrastructure','kazan_boundary']
extra=['walk_candidates','crossings','barriers','parking','roads_all','tourism_hex250_reference']
for k,(name,col,kind) in spec.items():
 l=layers[k]
 if kind in {'circle','diamond','triangle','cross2','square'}:
  l.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':kind,'color':col,'outline_style':'no','size':'1.5' if k!='stops' else '1.3'}))
 elif kind in {'line','dash','dot'}:
  l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':col,'line_width':'0.65' if k.startswith('routes_') else '0.22','line_style':'dash' if kind=='dash' else 'dot' if kind=='dot' else 'solid'}))
for old in list(p.layoutManager().layouts()):
 if old.name()=='Транспортная основа · карта и легенда':p.layoutManager().removeLayout(old)
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Транспортная основа · карта и легенда');layout.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
def label(text,x,y,w,h,size=10,bold=False):
 item=QgsLayoutItemLabel(layout);item.setText(text);item.setFont(QFont('Arial',size,QFont.Bold if bold else QFont.Normal));item.setFontColor(QColor('#243646'));layout.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(x,y));item.attemptResize(QgsLayoutSize(w,h));return item
label('Транспортная основа Казани',10,7,395,12,20,True)
label('Подготовлено 06.12.2026  |  OpenStreetMap: снимок 03.11.2026',10,21,395,8,10)
mapitem=QgsLayoutItemMap(layout);layout.addLayoutItem(mapitem);mapitem.attemptMove(QgsLayoutPoint(10,34));mapitem.attemptResize(QgsLayoutSize(281,245));mapitem.setCrs(p.crs())
draw=['routes_subway','routes_tram','routes_trolleybus','routes_bus','metro_entrances','stops','rail_infrastructure','drive_candidates','kazan_boundary']
mapitem.setLayers([layers[k] for k in draw]);mapitem.setKeepLayerSet(True);mapitem.setKeepLayerStyles(True);mapitem.zoomToExtent(layers['kazan_boundary'].extent());mapitem.setFrameEnabled(True)
label('Условные обозначения',299,34,112,10,13,True)
def legend(keys,title,y):
 item=QgsLayoutItemLegend(layout);layout.addLayoutItem(item);item.setTitle(title);item.setLinkedMap(mapitem);item.setAutoUpdateModel(False);r=item.model().rootGroup();r.removeAllChildren()
 for k in keys:
  n=r.addLayer(layers[k]);n.setName(spec[k][0])
 item.setStyleFont(QgsLegendStyle.Title,QFont('Arial',10,QFont.Bold));item.setStyleFont(QgsLegendStyle.Subgroup,QFont('Arial',9));item.setStyleFont(QgsLegendStyle.SymbolLabel,QFont('Arial',9));item.setSymbolWidth(10);item.setSymbolHeight(4);item.setBoxSpace(1);item.setWrapString(' · ');item.attemptMove(QgsLayoutPoint(299,y));item.refresh();return item
legend(primary,'На обзорной карте',48)
legend(extra,'Дополнительные слои',145)
label('Дополнительные слои можно включить\nв панели «Слои» проекта QGIS.\n\nЦвет показывает вид транспорта\nили тип объекта, а не интенсивность\nдвижения и не туристский поток.',299,216,112,37,9)
label('Маршруты OSM не сверены с действующим расписанием. Дороги и пути требуют проверки перед маршрутизацией.',10,282,400,6,8)
label('© OpenStreetMap contributors · ODbL · Граница Казани и сетка из принятого туристского проекта.',10,288,400,6,8)
p.layoutManager().addLayout(layout);assert p.write(str(root/'gis/Kazan_Transport.qgz'))
exporter=QgsLayoutExporter(layout);settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=160
assert exporter.exportToImage(str(root/'Транспортная_основа_обзор.png'),settings)==QgsLayoutExporter.Success
rows=[]
for keys,title in [(primary,'На обзорной карте'),(extra,'Дополнительные слои — включаются в QGIS')]:
 rows.append('<h3>'+title+'</h3><div class="legend-list">')
 for k in keys:
  name,col,kind=spec[k]
  shapes={'circle':f'<circle cx="18" cy="10" r="4" fill="{col}"/>','diamond':f'<path d="M18 4 L24 10 L18 16 L12 10Z" fill="{col}"/>','triangle':f'<path d="M18 4 L24 15 L12 15Z" fill="{col}"/>','square':f'<rect x="13" y="5" width="10" height="10" fill="{col}"/>','cross2':f'<path d="M13 5 L23 15 M23 5 L13 15" stroke="{col}" stroke-width="3"/>','grid':f'<path d="M12 5 L23 5 L28 10 L23 15 L12 15 L7 10Z" fill="none" stroke="{col}"/>'}
  dash=' stroke-dasharray="5 3"' if kind=='dash' else ' stroke-dasharray="1 3"' if kind=='dot' else ''
  svg=shapes.get(kind,f'<line x1="3" y1="10" x2="34" y2="10" stroke="{col}" stroke-width="3"{dash}/>')
  rows.append('<div><svg width="40" height="20" viewBox="0 0 40 20">'+svg+'</svg>'+html.escape(name)+'</div>')
 rows.append('</div>')
page=root/'00_Открыть_комплект.html';s=page.read_text(encoding='utf-8');start=s.find('<!-- LEGEND_START -->');end=s.find('<!-- LEGEND_END -->')
if start>=0:s=s[:start]+s[end+len('<!-- LEGEND_END -->'):]
block='<!-- LEGEND_START --><section><h2>Условные обозначения</h2>'+''.join(rows)+'<p>Цвет обозначает вид транспорта или тип объекта. Он не показывает интенсивность движения или туристский поток.</p></section><!-- LEGEND_END -->'
s=s.replace('<img src="Транспортная_основа_обзор.png">',block+'<img src="Транспортная_основа_обзор.png">')
s=s.replace('</style>','.legend-list{display:grid;grid-template-columns:1fr 1fr;gap:10px}.legend-list div{display:flex;align-items:center;gap:8px}section{background:white;padding:16px;border:1px solid #ddd;margin:20px 0}</style>');page.write_text(s,encoding='utf-8')
readme=root/'00_ПРОЧИТАТЬ.txt';s=readme.read_text(encoding='utf-8');addition='\nУсловные обозначения добавлены на обзорную карту и HTML-страницу. В QGIS есть макет «Транспортная основа · карта и легенда». Зелёный — автобус; синий — троллейбус; оранжевый — трамвай; фиолетовый — метро. Тёмно-синие кружки — остановочные объекты; фиолетовые ромбы — входы в метро.\n'
if 'Условные обозначения добавлены' not in s:readme.write_text(s+addition,encoding='utf-8')
shutil.copy2(Path(__file__),root/'code'/Path(__file__).name)
print('LEGEND_ADDED',flush=True)
