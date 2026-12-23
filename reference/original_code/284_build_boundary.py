from pathlib import Path
import json,csv,shutil,hashlib,zipfile,math,html
from collections import defaultdict,Counter
from shapely.geometry import shape,mapping,Point,Polygon,MultiPolygon
from shapely.ops import transform,unary_union
from pyproj import Transformer
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase,QFontMetrics

BASE=Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name=='code' else Path(__file__).resolve().parents[2]
SRC=BASE/'outputs/Кингисепп_три_карты_гексагоны_250м_v5'
V3=BASE/'outputs/Кингисепп_туристские_данные_2026-12-10_v3'
V4=BASE/'outputs/Кингисепп_геопривязка_и_маршруты_2026-12-10_v4'
OUT=BASE/'outputs/Кингисепп_границы_каркаса_ОКУ_250м_v6'
for d in ['gis','maps/png','maps/pdf','tables','audit','code']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
inputs=[p for root in [SRC,V3,V4] for p in root.rglob('*') if p.is_file()]
before={str(p):sha(p) for p in inputs}
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def outcsv(name,rows,fields=None):
 with (OUT/'tables'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
def feat(g,**p):return dict(type='Feature',geometry=mapping(g),properties=p)
def gj(name,features):save(OUT/'gis'/name,dict(type='FeatureCollection',features=features))
T=Transformer.from_crs(4326,32635,always_xy=True).transform
R=Transformer.from_crs(32635,4326,always_xy=True).transform
cells=json.load(open(SRC/'gis/01_Гексагоны_250м_показатели.geojson',encoding='utf8'))['features']
grid={f['properties']['hex_id']:transform(T,shape(f['geometry'])) for f in cells}
metrics={r['hex_id']:r for r in read(SRC/'tables/01_Показатели_гексагонов.csv')}
places={p['place_id']:p for p in read(V4/'tables/01_Места_геопривязка_v4.csv')}
geoms={f['properties']['place_id']:transform(T,shape(f['geometry'])) for f in json.load(open(V4/'gis/01_Геопривязанные_места.geojson',encoding='utf8'))['features']}
positions=read(V4/'tables/03_Позиции_с_геометрией_v4.csv')
O=defaultdict(set);K=defaultdict(set);U=defaultdict(set)
for r in positions:
 if r['included_program']=='1' and r['role']=='основная позиция':(O if r['source']=='О' else K)[r['place_id']].add(r['program_id'])
for r in read(V3/'tables/07_Пары_отзыв_место_основной_корпус.csv'):U[r['place_id']].add(r['review_id'])
hexfor={r['place_id']:r['hex_id'] for r in read(SRC/'tables/02_Привязка_мест_к_ячейкам.csv') if r['hex_id']}
# Extent membership differs from a frequency. One named park can occupy several cells
# without asserting a visit or allocating program counts to those cells.
support=defaultdict(list);evidence=[];unresolved=[]
for source,d in [('О',O),('К',K),('У',U)]:
 for pid,ids in sorted(d.items()):
  g=geoms.get(pid)
  if g is None:
   for sid in sorted(ids):unresolved.append(dict(source=source,source_id=sid,place_id=pid,place=places[pid]['place'],reason='Геометрия не установлена; в границу не включено вымышленным местом'))
   continue
  if pid in hexfor:
   hxs=[hexfor[pid]];kind='Локализованное свидетельство (частота v5)'
  elif g.geom_type in ['Polygon','MultiPolygon']:
   hxs=[h for h,z in grid.items() if z.intersection(g).area>1e-4];kind='Территория именованного объекта; только присутствие для границы'
  else:
   hxs=[h for h,z in grid.items() if z.intersects(g)];kind='Общая/составная точка; положение ориентировочное' if pid=='P02' else 'Именованные точки комплекса; только присутствие для границы'
  for h in hxs:
   for sid in sorted(ids):
    row=dict(hex_id=h,source=source,source_id=sid,place_id=pid,place=places[pid]['place'],basis=kind,geometry_source=places[pid]['geometry_source'])
    support[h].append(row);evidence.append(row)
# Same source union for frequency-only reference and for the complete geographic extent.
strict={h for h,m in metrics.items() if int(m['O'])>0 or int(m['K'])>0 or int(m['U'])>0}
selected=set(support);assert strict<=selected
rows=[];outfeatures=[]
for h,g in grid.items():
 e=support[h];sources={r['source'] for r in e}
 r=dict(hex_id=h,O=int(metrics[h]['O']),K=int(metrics[h]['K']),U=int(metrics[h]['U']),O_present=int('О' in sources),K_present=int('К' in sources),U_present=int('У' in sources),framework=int(h in selected),frequency_support=int(h in strict),territory_only=int(h in selected and h not in strict),official_only=int(sources=={'О'}),place_ids=';'.join(sorted({r['place_id'] for r in e})),basis='Локализованные частоты' if h in strict else 'География именованных объектов' if h in selected else '',area_m2=round(g.area,3))
 rows.append(r);outfeatures.append(feat(transform(R,g),**r))
gj('10_Гексагоны_каркаса_ОКУ.geojson',[f for f in outfeatures if f['properties']['framework']])
gj('11_Все_гексагоны_присутствие_и_частоты.geojson',outfeatures)
outline=unary_union([grid[h] for h in selected]);strictgeom=unary_union([grid[h] for h in strict])
assert outline.is_valid
parts=list(outline.geoms) if hasattr(outline,'geoms') else [outline]
parts=sorted(parts,key=lambda p:(-p.area,p.centroid.x))
gj('12_Граница_туристского_каркаса_ОКУ.geojson',[feat(transform(R,outline),name='Туристский каркас Кингисеппа: граница О/К/У, сетка 250 м',rule='O_present OR K_present OR U_present',cells=len(selected),area_ha=round(outline.area/10000,3),status='Расчётная граница по собранным данным; не фактическая граница всех посещений')])
gj('13_Линия_границы_каркаса.geojson',[feat(transform(R,outline.boundary),role='Внешняя граница и границы внутренних исключений; без искусственного сглаживания')])
gj('14_Части_каркаса.geojson',[feat(transform(R,g),part_id=f'F{i+1}',cells=sum(g.intersection(grid[h]).area>1 for h in selected),area_ha=round(g.area/10000,3)) for i,g in enumerate(parts)])
gj('15_Контроль_только_локализованные_частоты.geojson',[feat(transform(R,strictgeom),cells=len(strict),role='Контрольный вариант: O>0 OR K>0 OR U>0 без территориального дополнения')])
outcsv('01_Показатели_и_принадлежность_каркасу.csv',rows)
outcsv('02_Основания_включения_каждой_ячейки.csv',evidence)
outcsv('03_Неустановленные_места_вне_расчёта.csv',unresolved)
outcsv('04_Части_каркаса.csv',[dict(part_id=f'F{i+1}',cells=sum(g.intersection(grid[h]).area>1 for h in selected),area_ha=round(g.area/10000,3)) for i,g in enumerate(parts)])
for f in (SRC/'gis').glob('*.geojson'):shutil.copy2(f,OUT/'gis'/f.name)
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for filename in ['arial.ttf','arialbd.ttf','ariali.ttf']:
 QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+filename)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();assert p.read(str(SRC/'gis/Кингисепп_три_карты_250м.qgz'))
for l in p.mapLayers().values():
 path=Path(l.source().split('|')[0]);assert (OUT/'gis'/path.name).exists(),path
 subset=l.subsetString()
 l.setDataSource(str(OUT/'gis'/path.name),l.name(),'ogr');assert l.isValid()
 if subset:assert l.setSubsetString(subset)
def layer(file,name,subset=None):
 l=QgsVectorLayer(str(OUT/'gis'/file),name,'ogr');assert l.isValid()
 if subset:assert l.setSubsetString(subset)
 p.addMapLayer(l);return l
def fill(color,outline='transparent',width=.1,style='solid'):return QgsFillSymbol.createSimple(dict(color=color,outline_color=outline,outline_width=str(width),outline_style='no' if outline=='transparent' else style))
def symbol(l,s):l.setRenderer(QgsSingleSymbolRenderer(s));return l
border=symbol(layer('12_Граница_туристского_каркаса_ОКУ.geojson','ГРАНИЦА КАРКАСА · объединение О/К/У'),fill('transparent','#591c35',.8))
freq=symbol(layer('10_Гексагоны_каркаса_ОКУ.geojson','Локализованные свидетельства О/К/У','"frequency_support"=1'),fill('167,80,111,85','#ffffff',.12))
terr=symbol(layer('10_Гексагоны_каркаса_ОКУ.geojson','Территориальная опора без частоты ячейки','"territory_only"=1'),fill('240,210,182,115','#ffffff',.12))
source=layer('10_Гексагоны_каркаса_ОКУ.geojson','Состав источников: О/К/У')
root=QgsRuleBasedRenderer.Rule(None)
for condition,color,tag in [('"O_present"=1 AND "K_present"=0 AND "U_present"=0','#d99ba9','Только официальное предложение'),('"K_present"=1 AND "U_present"=0','#f2c68d','Коммерческая опора (возможно О)'),('"U_present"=1','#7fbd8c','Есть отзывы (возможно О/К)')]:
 r=QgsRuleBasedRenderer.Rule(fill(color,'#ffffff',.12));r.setFilterExpression(condition);r.setLabel(tag);root.appendChild(r)
source.setRenderer(QgsRuleBasedRenderer(root));p.layerTreeRoot().findLayer(source.id()).setItemVisibilityChecked(False)
bg=[next(l for l in p.mapLayers().values() if l.name()==name) for name in ['Граница поиска','Сетка 250 м · все ячейки','Существующие улицы и дорожки','Застройка','Река Луга']]
lab=layer('09_Ориентиры.geojson','Ориентиры каркаса');symbol(lab,QgsMarkerSymbol.createSimple({'size':'.1','color':'transparent','outline_color':'transparent'}))
ls=QgsPalLayerSettings();ls.fieldName='name';tf=QgsTextFormat();tf.setFont(QFont('Arial',9));tf.setSize(9);tf.setColor(QColor('#333333'));buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.75);buf.setColor(QColor('white'));tf.setBuffer(buf);ls.setFormat(tf);ls.dist=1.5;lab.setLabeling(QgsVectorLayerSimpleLabeling(ls));lab.setLabelsEnabled(True)
def txt(layout,x,y,w,h,text,size=9,bold=False):
 i=QgsLayoutItemLabel(layout);i.setText(text);font=QFont('Arial');font.setPointSizeF(size);font.setBold(bold);i.setFont(font);i.setMargin(0);i.setFontColor(QColor('#26392f'));layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def box(layout,x,y,w,h,s):
 i=QgsLayoutItemShape(layout);i.setSymbol(s);layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h))
def mapi(layout,x,y,w,h,ext,layers,key):
 m=QgsLayoutItemMap(layout);m.setId(key);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#8a8a8a'));m.zoomToExtent(ext)
 s=QgsLayoutItemScaleBar(layout);s.setStyle('Single Box');s.setLinkedMap(m);s.setUnits(Qgis.DistanceUnit.Meters);s.setNumberOfSegments(2);s.setNumberOfSegmentsLeft(0);s.setUnitLabel('м');s.setFont(QFont('Arial',8));s.setBackgroundEnabled(False);layout.addLayoutItem(s);s.attemptMove(QgsLayoutPoint(x+4,y+h-10));s.applyDefaultSize();s.setUnitsPerSegment(250 if ext.width()<5000 else 1000)
 txt(layout,x+w-10,y+3,8,7,'С ↑',10,True);return m
extent=QgsRectangle(*outline.bounds);extent.grow(max(extent.width(),extent.height())*.11)
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('04_Границы_туристского_каркаса_ОКУ');layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
txt(layout,8,3,404,10,'Кингисепп · границы туристского каркаса по официальным программам, коммерческим экскурсиям и отзывам',12)
main=mapi(layout,8,17,404,232,extent,[lab,border,freq,terr,*bg],'framework_main')
cityext=next(l for l in p.layoutManager().layouts() if l.name().startswith('01')).itemById('locator_O').extent()
locator=mapi(layout,12,22,55,82,cityext,[bg[0],*bg[2:]],'locator_framework');locator.setZValue(20)
indicator=QgsLayoutItemMapOverview('Рамка основного вида',locator);indicator.setLinkedMap(main);indicator.setFrameSymbol(fill('transparent','#444444',.4));locator.overviews().addOverview(indicator)
txt(layout,8,251,404,8,'Граница: объединение гексагонов с подтверждённой пространственной опорой хотя бы одного из трёх источников',10,True)
box(layout,8,264,11,5,fill('transparent','#591c35',.8));txt(layout,23,260,90,12,'Граница каркаса О/К/У',9)
box(layout,118,264,11,5,fill('167,80,111,85','#ffffff',.12));txt(layout,133,259,118,14,'Локализованные свидетельства\nО > 0 или К > 0 или У > 0',8.5)
box(layout,258,264,11,5,fill('240,210,182,115','#ffffff',.12));txt(layout,273,259,137,14,'Именованные территории объектов\n(присутствие без переноса частот)',8.5)
txt(layout,8,277,404,10,f'Сетка 250 м · {len(selected)} ячеек · площадь {outline.area/10000:.2f} га · {len(parts)} разобщённых частей. Разрывы не соединены вымышленными коридорами.\nКонтур — расчётное обобщение географии источников; не кадастровая граница и не площадь фактических посещений.',8.4)
txt(layout,8,289,404,5,'НИР · апробация метода Казани · 10.12.2026 · студенческий проект не используется · © OpenStreetMap contributors, ODbL 1.0',7.4)
p.layoutManager().addLayout(layout);p.setTitle('Кингисепп — границы туристского каркаса О/К/У · 250 м');p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(main.extent(),p.crs()));assert p.write(str(OUT/'gis/Кингисепп_границы_ОКУ_250м.qgz'))
# Export the boundary map and the three source maps from the same portable project.
for l in p.layoutManager().layouts():
 stem=l.name();ex=QgsLayoutExporter(l);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
 assert ex.exportToImage(str(OUT/'maps/png'/(stem+'.png')),png)==QgsLayoutExporter.Success
 assert ex.exportToPdf(str(OUT/'maps/pdf'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
 print('EXPORTED',stem,flush=True)
method=f'''КИНГИСЕПП: ГРАНИЦЫ КАРКАСА ПО ТРЁМ ИСТОЧНИКАМ, v6

ОСНОВНОЙ РЕЗУЛЬТАТ
Граница сформирована, а не оставлена перечнем точек: это объединение {len(selected)} гексагонов 250 м общей площадью {outline.area/10000:.3f} га. Получено {len(parts)} разобщённых частей. Основная карта — 04_Границы_туристского_каркаса_ОКУ. Главный контур показан толстой бордовой линией. GIS содержит и полигон, и линию границы, и каждую составляющую ячейку с основаниями её отбора.

ИСПРАВЛЕНИЕ ПРАВИЛА
По уточнению пользователя официальное предложение является полноправным источником пространственной опоры каркаса. Используется объединение О ИЛИ К ИЛИ У, а не прежнее К ИЛИ У. Карта включает официальные места без коммерческих программ и отзывов. Не требуется одновременное наличие всех трёх источников. Порог 100 отзывов не применяется к Кингисеппу. Сам казанский набор данных этим выпуском не изменён.

ДВА ПРИЗНАКА, ОДНА ГРАНИЦА
1. Локализованные частоты сохранены из v5: уникальные программа–ячейка и отзыв–ячейка. Их объединение О>0 ИЛИ К>0 ИЛИ У>0 составляет {len(strict)} ячеек. Эти частоты не пересчитывались и не увеличивались.
2. Для формирования полного пространственного охвата дополнительно учтено присутствие именованных объектов, которые нельзя однозначно отнести к одной ячейке: подтверждённые контуры Романовки и Ратуши. Ячейки с положительной площадью пересечения контура имеют булев признак источника. Общая точка городища сохранена как ориентировочная локализация: фактический контур крепости не подменён Летним садом. Это не распределение частот по территории и не доказательство посещения каждого её участка.

Формула границы: framework = O_present OR K_present OR U_present. O_present/K_present/U_present — наличие привязанного свидетельства или геометрии именованного объекта данного источника. Числовые O/K/U описывают только локализованные частоты. Поэтому в территориальной ячейке возможны K_present=1 и K=0: это различие качества географии, а не противоречие. В таблице 02 для каждой ячейки сохранены источник, program_id/review_id, place_id, основание и URL геометрии.

Применение контуров к булевому охвату — явно зафиксированное дополнение к v5. Оно необходимо, чтобы известная Романовка не исчезала из границ только из-за отсутствия точной позиции внутри парка. В казанской серии протяжённые территории показывались отдельно от частот ячеек; их полигональные площади нельзя напрямую сравнивать с новым охватом без одинакового правила. Частотные показатели v5 остаются сопоставимыми по правилу подсчёта.

ГЕОМЕТРИЯ
Размер гексагона, ориентация, начало сетки и проекция не изменены: 250 м между противоположными сторонами, EPSG:32635, начало (0,0). В GIS GeoJSON геометрия записана в WGS84. Полигон получен растворением смежных выбранных ячеек. Внутренние границы удалены; разрывы между частями и внутренние исключения сохранены. Сглаживание, выпуклая оболочка и буферы маршрутов не применялись. Смежность ячеек на карте не доказывает пешеходную связность через воду или ограды. Ячейки, пересекающие берег, могут включать воду в силу пространственного разрешения 250 м; это не утверждение доступности акватории. Разобщённость отражает данные и правило отбора, а не отсутствие связей в реальности.

КАК НАЗЫВАТЬ РЕЗУЛЬТАТ
«Расчётные границы туристского каркаса Кингисеппа по объединённой географии официальных программ, коммерческих экскурсий и туристских отзывов на сетке 250 м». Это завершённый расчёт границы для зафиксированного корпуса и правила, а не исчерпывающая физическая граница всей туристской активности города.

НЕОПРЕДЕЛЁННОСТИ
P06: состав исторических зданий проспекта и пределы участка не раскрыты. P10, P12 и P13: точные координаты не установлены. O03: остановки не опубликованы. Эти пробелы не восполнены произвольными точками или коридорами, реестр сохранён в таблице 03. Точка P02 ориентировочная; расширение до всего Летнего сада не выполнялось. Полный контур Романовки обозначает охват именованной территории и может быть шире участка показа. Местный опрос, гостиница, ресторан, неназванные активности и резервные отзывы не создают новую опору О/К/У. Расчётные маршруты v4 не использованы для добавления ячеек.

СОХРАННОСТЬ
Файлы v3/v4/v5 и исходные материалы не редактировались. Данные и геометрии взяты из этих выпусков; контрольные суммы и код сохранены. Пакет v6 самостоятельный, со всеми четырьмя картами и переносимым проектом QGIS. Основные частоты О/К/У v5 сохранены без изменений. Студенческий проект не использован.
'''
(OUT/'Методика_границ_и_исправление_ОКУ.txt').write_text(method,encoding='utf8')
stem='04_Границы_туристского_каркаса_ОКУ'
report=f'<!doctype html><html lang="ru"><meta charset="utf-8"><title>Кингисепп — границы туристского каркаса</title><style>body{{font:17px/1.6 Arial;max-width:1180px;margin:36px auto;padding:0 24px;color:#26392f}}img{{width:100%;border:1px solid #ddd}}pre{{white-space:pre-wrap;font:inherit}}a{{color:#245e89}}</style><h1>Границы туристского каркаса Кингисеппа</h1><p><b>Официальные программы ∪ коммерческие программы ∪ туристские отзывы.</b> {len(selected)} гексагонов · {outline.area/10000:.2f} га · {len(parts)} разобщённых частей.</p><p><a href="maps/pdf/{stem}.pdf">Основная карта PDF A3</a> · <a href="maps/png/{stem}.png">PNG 300 dpi</a> · <a href="gis/Кингисепп_границы_ОКУ_250м.qgz">Проект QGIS</a> · <a href="gis/12_Граница_туристского_каркаса_ОКУ.geojson">Полигон границы</a> · <a href="tables/02_Основания_включения_каждой_ячейки.csv">Основание каждой ячейки</a></p><img src="maps/png/{stem}.png" alt="Граница объединённого туристского каркаса"><p>Бордовая линия — итоговая расчётная граница. Розовые ячейки имеют локализованные свидетельства; бежевые дополнены по географии именованных объектов. Их частоты не размножаются по площади. Разрывы не соединены вымышленными маршрутами.</p><h2>Три исходных слоя</h2>'+''.join(f'<p><a href="maps/pdf/{s}.pdf">{t}</a></p>' for s,t in [('01_Официальные_маршруты','Официальные программы'),('02_Коммерческие_экскурсии','Коммерческие программы'),('03_Упоминания_в_отзывах','Туристские отзывы')])+f'<h2>Методика</h2><pre>{html.escape(method)}</pre></html>'
(OUT/'00_Границы_туристского_каркаса.html').write_text(report,encoding='utf8')
assert before=={str(f):sha(f) for f in inputs}
assert all(int(r['O'])==int(metrics[r['hex_id']]['O']) and int(r['K'])==int(metrics[r['hex_id']]['K']) and int(r['U'])==int(metrics[r['hex_id']]['U']) for r in rows)
assert all(main.extent().contains(QgsRectangle(*grid[h].bounds)) for h in selected)
summary=dict(cells=len(selected),frequency_union_cells=len(strict),territorial_additional_cells=len(selected-strict),area_ha=round(outline.area/10000,3),parts=len(parts),rule='O_present OR K_present OR U_present',previous_wrong_rule='K>0 OR U>0',numeric_O_K_U_unchanged=True,source_files_unchanged=True,source_files_checked=len(inputs),boundary_valid=outline.is_valid,source_support_per_cell=True)
save(OUT/'audit/Итоги_и_проверки.json',summary);save(OUT/'audit/Исходники_контрольные_суммы.json',before)
shutil.copy2(Path(__file__),OUT/'code/build_boundary.py')
print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
