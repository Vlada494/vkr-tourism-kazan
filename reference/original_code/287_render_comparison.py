from pathlib import Path
import json,csv,shutil,html
from qgis.core import *
from qgis.PyQt.QtGui import QFont,QColor,QFontDatabase,QFontMetrics

BASE=Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name=='code' else Path(__file__).resolve().parents[2]
OUT=BASE/'outputs/Кингисепп_проверка_методики_Казани_v7';V5=BASE/'outputs/Кингисепп_три_карты_гексагоны_250м_v5'
S=json.load(open(OUT/'audit/Итоги.json',encoding='utf8'))
for d in ['maps/png','maps/pdf']:(OUT/d).mkdir(parents=True,exist_ok=True)
for n in ['03_Граница_поиска.geojson','04_Улицы_существующие_OSM.geojson','05_Застройка_OSM.geojson','06_Вода.geojson','09_Ориентиры.geojson']:shutil.copy2(V5/'gis'/n,OUT/'gis'/n)
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32635'))
def load(f,n,subset=None):
 l=QgsVectorLayer(str(OUT/'gis'/f),n,'ogr');assert l.isValid(),n
 if subset:assert l.setSubsetString(subset)
 p.addMapLayer(l);return l
def fill(c,o='transparent',w=.1):return QgsFillSymbol.createSimple(dict(color=c,outline_color=o,outline_width=str(w),outline_style='no' if o=='transparent' else 'solid'))
def style(l,s):l.setRenderer(QgsSingleSymbolRenderer(s));return l
city=style(load('03_Граница_поиска.geojson','Граница муниципального охвата'),fill('transparent','#8a8a8a',.25))
street=style(load('04_Улицы_существующие_OSM.geojson','Существующие улицы и дорожки'),QgsLineSymbol.createSimple({'line_color':'#bcbcbc','line_width':'.12'}))
build=style(load('05_Застройка_OSM.geojson','Застройка'),fill('#ededed','#d5d5d5',.06))
water=style(load('06_Вода.geojson','Река Луга'),fill('#d4e4eb','#b6cdd6',.08))
allgrid=style(load('01_Все_ячейки_доли_и_отбор.geojson','Сетка 250 м'),fill('transparent','185,185,185,80',.08))
border=style(load('02_Граница_по_казанскому_правилу.geojson','Граница · исходные К/У и связи'),fill('transparent','#591c35',.8))
conn=style(load('01_Все_ячейки_доли_и_отбор.geojson','Связующие ячейки','"connector"=1'),fill('#eadbc1','#ffffff',.12))
official=style(load('01_Все_ячейки_доли_и_отбор.geojson','Официальное предложение вне каркаса','"official_only"=1 AND "included"=0'),fill('215,141,137,148','#b96b68',.12))
intensity=load('01_Все_ячейки_доли_и_отбор.geojson','Средняя доля упоминаний в источниках, %','"tourism"=1')
colors=['#e0f1de','#b9dcb0','#7fbd8c','#409368','#176347'];breaks=[(0,1,'До 1'),(1,5,'Более 1-5'),(5,10,'Более 5-10'),(10,20,'Более 10-20'),(20,100,'Более 20')]
root=QgsRuleBasedRenderer.Rule(None)
for (lo,hi,name),c in zip(breaks,colors):
 r=QgsRuleBasedRenderer.Rule(fill(c,'#7c9084',.08));r.setFilterExpression(f'"index_pct">{lo} AND "index_pct"<={hi}');r.setLabel(name);root.appendChild(r)
intensity.setRenderer(QgsRuleBasedRenderer(root));intensity.setOpacity(.62)
labels=load('09_Ориентиры.geojson','Ориентиры');style(labels,QgsMarkerSymbol.createSimple({'size':'.1','color':'transparent','outline_color':'transparent'}))
ls=QgsPalLayerSettings();ls.fieldName='name';tf=QgsTextFormat();tf.setFont(QFont('Arial',9));tf.setSize(9);tf.setColor(QColor('#333333'));buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.75);buf.setColor(QColor('white'));tf.setBuffer(buf);ls.setFormat(tf);ls.dist=1.5;labels.setLabeling(QgsVectorLayerSimpleLabeling(ls));labels.setLabelsEnabled(True)
bg=[city,allgrid,street,build,water]
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Кингисепп_по_правилам_Казани_07_12');layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
def txt(x,y,w,h,t,size=9,bold=False):
 i=QgsLayoutItemLabel(layout);i.setText(t);f=QFont('Arial');f.setPointSizeF(size);f.setBold(bold);i.setFont(f);i.setMargin(0);i.setFontColor(QColor('#26392f'));layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def box(x,y,w,h,s):
 i=QgsLayoutItemShape(layout);i.setSymbol(s);layout.addLayoutItem(i);i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h))
def mapi(x,y,w,h,ext,layers,key):
 m=QgsLayoutItemMap(layout);m.setId(key);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h));m.setCrs(p.crs());m.setLayers(layers);m.setKeepLayerSet(True);m.setFrameEnabled(True);m.setFrameStrokeColor(QColor('#8a8a8a'));m.zoomToExtent(ext)
 s=QgsLayoutItemScaleBar(layout);s.setStyle('Single Box');s.setLinkedMap(m);s.setUnits(Qgis.DistanceUnit.Meters);s.setNumberOfSegments(2);s.setNumberOfSegmentsLeft(0);s.setUnitLabel('м');s.setFont(QFont('Arial',8));s.setBackgroundEnabled(False);layout.addLayoutItem(s);s.attemptMove(QgsLayoutPoint(x+4,y+h-10));s.applyDefaultSize();s.setUnitsPerSegment(250 if ext.width()<5000 else 1000)
 txt(x+w-9,y+3,8,7,'С ↑',10,True);return m
txt(8,3,404,10,'Кингисепп · проверка туристского каркаса по правилам казанской версии 07.12.2026',12)
def mapextent(l):return QgsCoordinateTransform(l.crs(),p.crs(),p).transformBoundingBox(l.extent())
ext=mapextent(border);ext.combineExtentWith(mapextent(official));ext.grow(max(ext.width(),ext.height())*.08)
cityext=mapextent(city);cityext.grow(max(cityext.width(),cityext.height())*.02)
overview=mapi(8,17,96,230,cityext,[city,street,build,water],'city_overview')
main=mapi(112,17,300,230,ext,[labels,border,intensity,conn,official,*bg],'framework_main')
indicator=QgsLayoutItemMapOverview('Рамка увеличения',overview);indicator.setLinkedMap(main);indicator.setFrameSymbol(fill('transparent','#444444',.4));overview.overviews().addOverview(indicator)
txt(8,250,404,7,'Средняя доля упоминаний в источниках, % — цвет исходных ячеек; процентные классы не являются порогом включения',10,True)
for i,((lo,hi,name),c) in enumerate(zip(breaks,colors)):
 box(8+i*41,262,9,4,fill(c));txt(19+i*41,259,30,10,name,8.5)
box(218,262,9,4,fill('#eadbc1'));txt(230,258,79,12,'Расчётные связи\n(без значения индекса)',8)
box(312,262,9,4,fill('215,141,137,148'));txt(324,258,87,12,'Только официальное\nпредложение вне каркаса',8)
txt(8,273,404,7,'I = (100К/2 + 100У/5 + 100О/4) / 3. Одна программа/публикация в каждой ячейке считается один раз. Проценты не равны посещаемости.',8.3)
txt(8,281,404,7,f'К > 0 или У > 0; минимальные сетевые связи до 1125 м. {S["seed_cells"]} исходных + {S["connector_cells"]} связующих = {S["total_cells"]} ячеек, {S["area_ha"]:.2f} га. Пути расчётные.',8.3)
txt(8,290,404,5,'НИР · апробация без изменения правила отбора · 10.12.2026 · география именованных объектов не доказывает посещения всех частей · © OpenStreetMap contributors',7)
p.layoutManager().addLayout(layout);p.setTitle('Кингисепп — проверка правила Казани 07.12');p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(main.extent(),p.crs()));assert p.write(str(OUT/'gis/Кингисепп_проверка_казанского_правила.qgz'))
ex=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
assert ex.exportToImage(str(OUT/'maps/png/Кингисепп_по_казанскому_правилу.png'),png)==QgsLayoutExporter.Success
assert ex.exportToPdf(str(OUT/'maps/pdf/Кингисепп_по_казанскому_правилу.pdf'),pdf)==QgsLayoutExporter.Success
method=f'''ПРОВЕРКА ПРАВИЛ КАЗАНИ ДЛЯ КИНГИСЕППА, v7

КРАТКИЙ ОТВЕТ
Нет, выпуск v6 с 22 ячейками был сформирован не по точному правилу последней найденной казанской версии. В нём использовалось объединение О/К/У и территориальное дополнение. Его нельзя считать подтверждением переноса казанской методики. Он сохранён для прослеживаемости и настоящим выпуском не перезаписывается.

НАЙДЕННЫЙ ЭТАЛОН
Источник: «Туристский каркас Казани — уточнённые участки — 07.12.2026», исправленная версия после отказа от распространения общих упоминаний на целые реки, озёра и улицы. В её README и коде заданы:
а) исходная туристская ячейка: К>0 ИЛИ У>0;
б) официальное предложение само по себе её не включает, но участвует в показателе интенсивности;
в) связь: минимальный остов по длинам существующей пешеходной сети, до 1125 м на одно соединение (15 модельных минут при 4,5 км/ч);
г) граница: объединение исходных и связующих ячеек без оболочки, заполнения пустот и сглаживания;
д) индекс: I=(100К/NК + 100У/NУ + 100О/NО)/3;
е) классы цвета: до 1; более 1–5; более 5–10; более 10–20; более 20%.
В этой версии проценты являются интенсивностью/цветом, а не минимальной долей, необходимой для включения. Процентного порога членства, который можно было бы просто перенести или снизить, в найденном эталоне нет. В более раннем Т3 использовались квантили и сочетание отзывов с предложением для ядра, а не процент от корпуса. Ядро, охват и интенсивность — разные результаты.

ПРОТИВОРЕЧИЕ, КОТОРОЕ НУЖНО СОХРАНИТЬ ЯВНО
Указание пользователя о самостоятельном включении официального предложения и найденная поздняя казанская версия различаются. Для проверки «те же правила, затем при необходимости адаптация» здесь показан найденный казанский базовый вариант. Самостоятельное О-включение не выдано за уже существующее правило Казани. Если метод должен включать О без К/У, это отдельное согласуемое изменение, а не техническая правка изображения. Данные и карты Казани не изменялись.

КИНГИСЕПП: ЗНАМЕНАТЕЛИ И ШАГ ШКАЛЫ
4 официальные программы; 2 коммерческие программы; 5 принятых публикаций отзывов. Доли считаются внутри каждого корпуса, а не от общей суммы 11 разнородных записей. В знаменатель О входят все четыре включённые программы, в том числе O03 без раскрытых остановок; неизвестная география не превращает знаменатель в три. Коммерческий порог числа отзывов адаптирован ранее и остаётся единственным различием отбора карточек, геометрические и расчётные правила проверяются здесь отдельно.
Одна официальная программа = 25% своего корпуса и 8,33 пункта среднего индекса.
Одна коммерческая программа = 50% своего корпуса и 16,67 пункта индекса.
Один отзыв = 20% своего корпуса и 6,67 пункта индекса.
Это арифметика малой выборки, не точность, доверительная вероятность, популярность у 20% всех туристов или основание приравнять источники по качеству. Доли ячеек не суммируются в 100%, одна запись может относиться к нескольким ячейкам.

РЕЗУЛЬТАТ БЕЗ ИЗМЕНЕНИЯ ПРАВИЛА ОТБОРА
{S['seed_cells']} исходных + {S['connector_cells']} связующих = {S['total_cells']} ячеек, площадь {S['area_ha']:.3f} га. Граница существует; снижать порог ради появления результата не требуется. Только официальные ячейки ({S['official_only_cells']}) не являются самостоятельными исходными, но могут оказаться на выбранном сетевом соединении. Для двух исходных ячеек не найдена позиция сети внутри ячейки: они сохранены как исходные, а отсутствие якоря не объявлено недоступностью территории.

ГЕОМЕТРИЧЕСКИЕ ПРАВИЛА
Сетка v5 сохранена — 250 м, EPSG:32635. Применён алгоритм пересечения подтверждённой геометрии именованного объекта с ячейкой из позднего казанского rebuild_qualified_base.py: площадь более 0,01 м² для полигонов, длина более 0,01 м для линий, непустое пересечение для точки; одиночная точка на границе назначается одной ближайшей к ней ячейке по центру. В частности, контур именованного парка Романовка участвует в частотах присутствия программы в затронутых ячейках, как ограниченные именованные территории в поздней казанской версии. Это отличается от более раннего v5, где широкие геометрии показывались только вне частот. Изменение не скрыто: геопривязка и пары источник–место–ячейка сохранены. Частоты — география источника об именованном объекте, а не независимые наблюдения в каждой части парка. Один program_id/review_id в каждой ячейке считается один раз.
P02 имеет опубликованную общую точку городища/парка: она принята как ориентировочная локализация именованного объекта, с явной оговоркой. Контур Летнего сада автоматически не подставлен. P06 и три неуточнённых памятника не расширяют каркас. У Ратуши используется подтверждённый контур. Линии v4 не принимались за фактические туристские треки.

СВЯЗИ
Использован снимок OSM Кингисеппа 10.12.2026 (Казань — 03.11.2026): разные даты отмечены, одинаковое время снимка не заявляется. Применены казанские типы пешеходных кандидатов, запреты доступа и барьеры, исходные node_id, односторонность foot и conveying. Непостроенный заброшенный мост дополнительно исключён по явному описанию существования — он не является допустимым существующим соединением. Веса — длины в метрах без штрафа 1,35 из v4. Якорь выбирается в ближайшей к центру позиции сети ВНУТРИ ячейки, сегмент разделяется в этой позиции. Между ячейками выбран минимальный остов связей не длиннее 1125 м. Порог на одно ребро, не на всю цепь. Автомобильные и транспортные связи не добавляются. Время ожидания, уклон и сезонность не моделируются; доступность требует проверки. Линии — расчёт, не доказанные перемещения туристов.

ПРОЦЕНТНЫЕ ТЕСТЫ — ДИАГНОСТИКА, НЕ НОВОЕ ПРАВИЛО
В таблице 08 показано, что было бы при отсечении исходных ячеек по I>1,5,10,20%. Это не пороги включения Казани и не утверждённые адаптации. При I>5% сохраняются 18 исходных ячеек; при I>10% — 17; при I>20% — 3. Сетевые связи в этих процентных тестах заново не пересчитывались. Для малого корпуса фиксированные цветовые классы укрупняют результат: наличие 1/5 отзывов само даёт 6,67 пункта I.

ЧУВСТВИТЕЛЬНОСТЬ
Изъятие четырёх из пяти отзывов по одному не меняет исходный состав благодаря пересечению источников; исключение отзыва о ЦИТ убирает его самостоятельную ячеечную опору. Изъятие C01 не меняет исходный состав; изъятие C05 Green Force убирает 15 исходных ячеек. Эти 15 ячеек происходят от одной программы, а не 15 независимых подтверждений. Таблица 09 проверяет исходный отбор; связи после исключения источника не пересчитывались, итоговый новый контур по этим тестам не заявляется. Две публикации об одном сообщённом посещении музея остаются публикациями по исходной единице счёта; независимость поездок этим не устанавливается.

ВЫВОД ДЛЯ МЕТОДИКИ
Сохранять найденное базовое правило для первичной апробации можно: результат не пустой. Пересмотр процента включения сейчас не требуется, поскольку такого порога в эталоне нет. Для малой выборки следует показывать абсолютные n вместе с долями, объём каждого корпуса, географическую неопределённость и зависимость от единичной программы/отзыва. Граница получается, но устойчивость отдельных частей низкая. Если будет выбрано иное правило, например самостоятельная опора О или обязательная доля корпуса, сначала нужно явно записать его и проверить оба города одинаково; настоящее исследование Казани не переотбиралось.

ПРОСЛЕЖИВАЕМОСТЬ
Эталонные README и код скопированы в reference. Их SHA256 и контроль сохранности источников — в audit. v3/v4/v5 и Казань не изменялись; v6 сохранён без правок. Студенческий проект не использован.
'''
(OUT/'Проверка_методики_и_знаменатели.txt').write_text(method,encoding='utf8')
report=f'<!doctype html><html lang="ru"><meta charset="utf-8"><title>Проверка методики Казани для Кингисеппа</title><style>body{{font:17px/1.6 Arial;max-width:1180px;margin:36px auto;padding:0 24px;color:#26392f}}img{{width:100%;border:1px solid #ddd}}pre{{white-space:pre-wrap;font:inherit}}a{{color:#245e89}}table{{border-collapse:collapse}}td,th{{border:1px solid #ddd;padding:10px}}</style><h1>Проверка методики Казани для Кингисеппа</h1><p><b>V6 не воспроизводил точное правило Казани.</b> Этот выпуск применяет найденную исправленную версию 07.12: К&gt;0 или У&gt;0, сетевые связи до 1125 м. Проценты задают интенсивность цвета, а не порог включения.</p><p><b>{S["seed_cells"]} исходных + {S["connector_cells"]} связующих = {S["total_cells"]} ячеек.</b> Площадь {S["area_ha"]:.2f} га. Правила менять ради появления контура не потребовалось.</p><p><a href="maps/pdf/Кингисепп_по_казанскому_правилу.pdf">Карта PDF A3</a> · <a href="gis/Кингисепп_проверка_казанского_правила.qgz">QGIS</a> · <a href="tables/01_Частоты_доли_и_отбор_все_ячейки.csv">Все ячейки: частоты, доли, отбор</a> · <a href="tables/09_Чувствительность_исключение_одной_записи.csv">Чувствительность</a></p><img src="maps/png/Кингисепп_по_казанскому_правилу.png" alt="Каркас по найденному казанскому правилу"><table><tr><th>Источник</th><th>Объём</th><th>Одна запись</th><th>Вклад в I</th></tr><tr><td>Официальные программы</td><td>4</td><td>25%</td><td>8,33 пункта</td></tr><tr><td>Коммерческие программы</td><td>2</td><td>50%</td><td>16,67 пункта</td></tr><tr><td>Отзывы</td><td>5</td><td>20%</td><td>6,67 пункта</td></tr></table><p>Единичный отзыв поддерживает ЦИТ; программа Green Force поддерживает 15 исходных ячеек. Высокая доля малого корпуса сама по себе не означает устойчивости.</p><h2>Проверка и ограничения</h2><pre>{html.escape(method)}</pre></html>'
(OUT/'00_Проверка_правил_Казани.html').write_text(report,encoding='utf8')
print('EXPORTED',OUT,flush=True)
