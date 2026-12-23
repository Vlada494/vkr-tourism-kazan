from pathlib import Path
import json,shutil,math
from collections import Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant,Qt
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase
ROOT=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
ROOT.mkdir(exist_ok=True);(ROOT/'gis').mkdir(exist_ok=True);(ROOT/'code').mkdir(exist_ok=True)
GPKG=ROOT/'gis/Kazan_Tourism_Final.gpkg'
if GPKG.exists():
 assert not (ROOT/'gis/Kazan_Tourism_Final.qgz').exists(),'Do not overwrite a finished project'
 GPKG.unlink()
source=Path(__file__).resolve().parents[1]/'outputs/Границы_туристского_каркаса_2026-12-07/Пешеходный_вариант_15_мин/gis/Kazan_Walk15.gpkg'
shutil.copy2(source,GPKG)
app=QgsApplication([],False);app.initQgis()
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
def layer(key,title=None):
 l=QgsVectorLayer(str(GPKG)+'|layername='+key,title or key,'ogr');assert l.isValid(),key;return l
allhex=layer('hex_metrics');mem=QgsVectorLayer('MultiPolygon?crs=EPSG:32639','intensity','memory');pr=mem.dataProvider();extra=[QgsField(n,QVariant.Double) for n in ['pct_K','pct_U','pct_O','index_pct']];pr.addAttributes(list(allhex.fields())+extra);mem.updateFields();features=[];scores=[]
for f in allhex.getFeatures():
 k,u,o=int(f['K']),int(f['U']),int(f['O']);pk=100*k/26;pu=100*u/570;po=100*o/33;score=(pk+pu+po)/3
 assert bool(f['tourism'])==(k>0 or u>0)
 nf=QgsFeature(mem.fields());nf.setGeometry(f.geometry());nf.setAttributes(f.attributes()+[pk,pu,po,score if f['tourism'] else None]);features.append(nf)
 if f['tourism']:scores.append(score)
assert pr.addFeatures(features)[0]
op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName='hex_percent_metrics';op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
r=QgsVectorFileWriter.writeAsVectorFormatV3(mem,str(GPKG),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
intensity=layer('hex_percent_metrics','Туристская представленность · среднее трёх долей');intensity.setSubsetString('tourism=1')
breaks=[(0,1,'До 1'),(1,5,'Более 1–5'),(5,10,'Более 5–10'),(10,20,'Более 10–20'),(20,100,'Более 20')]
palette=['#e2eae3','#c3d4c7','#9ab7a3','#719785','#426e5b'];ranges=[];classcounts=[]
for (lo,hi,name),col in zip(breaks,palette):
 sym=QgsFillSymbol.createSimple({'color':col,'outline_color':'#7c9084','outline_width':'.08'});ranges.append(QgsRendererRange(lo,hi,sym,name));classcounts.append(sum(lo<s<=hi for s in scores))
intensity.setRenderer(QgsGraduatedSymbolRenderer('index_pct',ranges));intensity.setOpacity(.62)
connect=layer('connector_hex','Связующие ячейки · пешеходные пути до 15 минут');official=layer('official_only_hex','Только официальное предложение · вне каркаса');boundary=layer('walk15_extent','Граница туристского каркаса · расчётный вариант');paths=layer('walk15_paths','Выбранные пешеходные пути');city=layer('kazan_boundary','Граница Казани')
def fill(l,c,o='transparent',w='.1',style='solid'):
 l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':c,'outline_color':o,'outline_width':w,'outline_style':style}))
fill(connect,'#c1ad89','#9c8c73','.08');connect.setOpacity(.42);fill(official,'#b6a1b7','#958197','.10');official.setOpacity(.32)
boundary.renderer().setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#79384b','outline_width':'.40','joinstyle':'round'}))
fill(city,'transparent','#969b9d','.18','dash');paths.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'135,111,80,155','line_width':'.15'}))
water=layer('water','OSM · вода');fill(water,'#c3dce7','#9fc2d3','.08')
bg={key:layer('osm_'+key,'OSM · '+key) for key in ['streets','buildings','green','settlement','waterways']}
fill(bg['buildings'],'#dddddd','#cecece','.04');fill(bg['green'],'#eeeeee');fill(bg['settlement'],'#f7f7f7');bg['waterways'].renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#91b9cc','line_width':'.15'}))
cats=[]
for kind,color,width,style in [('arterial','#999999','.22','solid'),('street','#b3b3b3','.11','solid'),('walk','#b7b7b7','.08','dot')]:cats.append(QgsRendererCategory(kind,QgsLineSymbol.createSimple({'line_color':color,'line_width':width,'line_style':style}),kind))
bg['streets'].setRenderer(QgsCategorizedSymbolRenderer('kind',cats))
names=layer('osm_streets','Названия основных улиц');names.setSubsetString("kind='arterial' AND name IS NOT NULL");names.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'0,0,0,0','line_width':'.01'}))
def labeling(l,field,size,placement=None):
 pal=QgsPalLayerSettings();pal.fieldName=field
 if placement is not None:pal.placement=placement
 t=QgsTextFormat();t.setFont(QFont('Arial',size));t.setSize(size);t.setColor(QColor('#52595b'));b=QgsTextBufferSettings();b.setEnabled(True);b.setSize(.5);b.setColor(QColor(255,255,255,205));t.setBuffer(b);pal.setFormat(t);pal.dist=1.2;l.setLabeling(QgsVectorLayerSimpleLabeling(pal));l.setLabelsEnabled(True)
labeling(names,'name',7,QgsPalLayerSettings.Line)
landmarks=layer('landmarks','Ориентиры');landmarks.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#425457','outline_color':'white','outline_width':'.2','size':'1.2'}));labeling(landmarks,'name',7)
base=[city,bg['streets'],bg['buildings'],bg['green'],bg['waterways'],water,bg['settlement']]
stack=[boundary,landmarks,names,paths,intensity,connect,official]+base
for l in reversed(stack):p.addMapLayer(l)
for key,title in [('hex_percent_metrics','Все ячейки · доли и сервисы'),('service_points','Сервисы · исходные точки'),('service_rest_areas','Территории отдыха')]:
 l=layer(key,title);p.addMapLayer(l);p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(False)
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Туристский каркас Казани · итоговая карта');layout.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
def label(text,x,y,w,h,size=8,bold=False):
 item=QgsLayoutItemLabel(layout);layout.addLayoutItem(item);item.setText(text);font=QFont('Arial',int(size),QFont.Bold if bold else QFont.Normal);font.setPointSizeF(size);item.setFont(font);item.setFontColor(QColor('#263d43'));item.attemptMove(QgsLayoutPoint(x,y));item.attemptResize(QgsLayoutSize(w,h));return item
label('ТУРИСТСКИЙ КАРКАС КАЗАНИ',9,5,400,8,13,True)
label('Представленность в коммерческих программах, туристских отзывах и официальном предложении',9,14,400,7,9)
def mapitem(x,y,w,h,layers,box,id):
 m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.setId(id);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.zoomToExtent(box);m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#7f898c'));m.setFrameStrokeWidth(QgsLayoutMeasurement(.15));return m
detailbox=QgsRectangle(boundary.extent());detailbox.scale(1.07)
main=mapitem(121,25,290,253,stack,detailbox,'detail')
# Extent after aspect-ratio fitting is the true footprint shown by the inset rectangle.
overviewbox=QgsRectangle(city.extent());overviewbox.combineExtentWith(main.extent());overviewbox.scale(1.04)
inset=mapitem(9,25,102,154,[boundary,intensity,connect]+base,overviewbox,'overview')
indicator=QgsLayoutItemMapOverview('Область увеличения',inset);inset.overviews().addOverview(indicator);indicator.setLinkedMap(main);indicator.setFrameSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':'#79384b','outline_width':'.35','outline_style':'dash'}))
label('Казань · рамка показывает область справа',9,180,102,6,7.4)
def scalebar(m,x,y,step):
 s=QgsLayoutItemScaleBar(layout);layout.addLayoutItem(s);s.setStyle('Single Box');s.setLinkedMap(m);s.applyDefaultSize();s.setUnits(QgsUnitTypes.DistanceKilometers);s.setUnitsPerSegment(step);s.setNumberOfSegments(2);s.setNumberOfSegmentsLeft(0);s.setUnitLabel('км');s.setFont(QFont('Arial',7));s.setHeight(1.3);s.setBackgroundEnabled(False);s.setBoxContentSpace(0);s.attemptMove(QgsLayoutPoint(x,y));return s
scalebar(inset,12,170,5);scalebar(main,125,268,2)
label('УСЛОВНЫЕ ОБОЗНАЧЕНИЯ',9,188,102,7,8.5,True)
label('Средняя представленность, баллы',9,196,102,6,8)
def swatch(x,y,color,text,alpha=1,outline='#829087',border=.10):
 b=QgsLayoutItemShape(layout);layout.addLayoutItem(b);b.setShapeType(QgsLayoutItemShape.Rectangle);c=QColor(color);c.setAlphaF(alpha);b.setSymbol(QgsFillSymbol.createSimple({'color':c.name(QColor.HexArgb) if False else f'{c.red()},{c.green()},{c.blue()},{c.alpha()}','outline_color':outline,'outline_width':str(border)}));b.attemptMove(QgsLayoutPoint(x,y));b.attemptResize(QgsLayoutSize(6,3.4));label(text,x+8,y-.8,94,5.5,7.8)
for i,((lo,hi,name),col) in enumerate(zip(breaks,palette)):swatch(9,204+i*6,col,name,.62)
swatch(9,236,'#c1ad89','Связующие ячейки · до 15 минут',.42)
swatch(9,243,'#b6a1b7','Только официальное предложение',.32)
swatch(9,250,'#ffffff','Граница расчётного каркаса',0,'#79384b',.4)
label('К > 0 или У > 0 — исходный отбор.\n95 исходных + 39 связующих = 134 ячейки.\nГексагоны: 250 м между сторонами.',9,258,103,17,7.5)
label('I = (100К/26 + 100У/570 + 100О/33) / 3. Это индекс по выборкам, а не доля туристов. Связующим ячейкам интенсивность не присваивается.',9,281,402,5,7.2)
label('Связи: модель до 1125 м при 4,5 км/ч, без ожидания на переходах и поправок на уклон; минимальное соединение по сети. Сервисы сохранены в атрибутах.',9,286,402,5,7.2)
label('Туристские данные: выпуск 05.12.2026. OSM-подложка и транспорт: снимок 03.11.2026. © OpenStreetMap contributors, ODbL. Составлено 07.12.2026.',9,291,402,5,7.1)
p.layoutManager().addLayout(layout);p.setTitle('Туристский каркас Казани · доли источников · К > 0 или У > 0');p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(main.extent(),p.crs()));assert p.write(str(ROOT/'gis/Kazan_Tourism_Final.qgz'))
exporter=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;assert exporter.exportToImage(str(ROOT/'Туристский_каркас_Казани.png'),png)==QgsLayoutExporter.Success
pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.forceVectorOutput=False;pdf.exportMetadata=True;assert exporter.exportToPdf(str(ROOT/'Туристский_каркас_Казани.pdf'),pdf)==QgsLayoutExporter.Success
assert main.extent().contains(boundary.extent());assert inset.extent().contains(city.extent())
report={'date':'2026-12-07','selection_rule':'K>0 OR U>0','tourist_hexes':95,'connector_hexes':39,'total_hexes':134,'denominators':{'K':26,'U':570,'O':33},'index':'(100*K/26 + 100*U/570 + 100*O/33)/3; NULL for cells without K/U','score_min':min(scores),'score_max':max(scores),'class_intervals':[name for lo,hi,name in breaks],'class_counts':classcounts,'services_in_index':False,'services_note':'Available in attributes; no weight agreed, no implicit service weighting introduced','all_boundary_in_detail_extent':True,'all_city_in_overview_extent':True,'detail_extent':main.extent().toString(),'overview_extent':inset.extent().toString(),'coverage_indicator':'linked to actual detail extent','scale_bars':'transparent background; lower-left of each map','legend':'fixed thresholds, reusable in another city','files':['Туристский_каркас_Казани.png','Туристский_каркас_Казани.pdf','gis/Kazan_Tourism_Final.gpkg','gis/Kazan_Tourism_Final.qgz']}
(ROOT/'Параметры_и_проверка.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'00_ПРОЧИТАТЬ.txt').write_text('ТУРИСТСКИЙ КАРКАС КАЗАНИ. 07.12.2026\nКарта A3: PNG 300 dpi и PDF. Редактируемый проект: gis/Kazan_Tourism_Final.qgz; все слои находятся в соседнем GeoPackage.\nСлева вся Казань и связанная с правым видом рамка. Справа все 134 ячейки расчётного каркаса без обрезки; пустоты и отдельные фрагменты сохранены. Масштабные линейки на прозрачном фоне в левом нижнем углу каждого вида.\nОтбор исходных: К > 0 ИЛИ У > 0; 95 ячеек. Связующие: 39 ячеек по выбранным путям до 1125 м (15 модельных минут при 4,5 км/ч). Граница — объединение этих 134 ячеек, не внешняя выпуклая оболочка.\nЦвет исходных ячеек: I = (100К/26 + 100У/570 + 100О/33)/3. Три источника имеют одинаковый вес. Числа 26,570,33 — объёмы исходных выборок. Доли по ячейкам не суммируются в 100%, потому что одна программа или один отзыв может относиться к нескольким ячейкам. I — сводный индекс, не фактическая посещаемость и не процент туристов. Поля pct_K, pct_U, pct_O и index_pct сохранены в hex_percent_metrics; для ячеек без К/У index_pct=NULL.\nФиксированные классы: до 1; более 1–5; более 5–10; более 10–20; более 20 баллов. Один цветовой ряд, непрозрачность 62%; подложка серая, вода голубая. Бежевые ячейки — связи; лиловые — только официальное предложение вне каркаса. Бордовая линия — граница.\nСервисные поля и исходные геометрии сохранены. Сервисы не включены в индекс: их вес не определён, произвольная надбавка не вводилась. Отдельной карты сервисов нет. Доступность и режим работы сервисов могут быть неизвестными.\nИсточники и ограничения: туристские выборки выпуска 05.12.2026, транспорт и сервисы OSM на 03.11.2026. Пешеходная модель не учитывает ожидание на переходах и уклон. Связи — минимальный расчётный вариант, не наблюдаемые туристские траектории. © OpenStreetMap contributors, ODbL.\n',encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
print(json.dumps(report,ensure_ascii=False),flush=True)
