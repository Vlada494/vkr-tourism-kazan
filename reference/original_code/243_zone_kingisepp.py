from pathlib import Path
import json,csv,hashlib,shutil,html,zipfile
from collections import Counter
from shapely.geometry import shape
from shapely.ops import unary_union,transform
from pyproj import Transformer
from qgis.core import *
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase,QFontMetrics

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/Кингисепп_зонирование'
BASE=Path(r'C:\Users\Vlada\Documents\Codex\2026-12-10\google\outputs')
SRC=BASE/'Кингисепп_этапы_алгоритма_2026-12-11'
MAP=BASE/'Кингисепп_сводная_диагностическая_карта_2026-12-11'
for d in ['gis','maps','tables','sources','audit','code']:(OUT/d).mkdir(parents=True,exist_ok=True)
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
inputs=[SRC/'gis/07_Гексагоны_диагностики.geojson',SRC/'gis/10_Исходный_каркас_без_изменений.geojson',MAP/'gis/Секторы_пяти_признаков.geojson',SRC/'reference/Расчёт_и_публикация.py']
before={str(p):digest(p) for p in inputs}
ORDER=['T','P','M','K','O']
NAMES={'T':'Туристское использование и восприятие','P':'Зона потенциала','M':'Значимые места горожан','K':'Конфликты и помехи','O':'Зона ограничений'}
COL={'T':'#72B7E5','P':'#6BCDB0','M':'#F2C45E','K':'#F39A91','O':'#B3A5DE'}
allfs=load(inputs[0])['features'];fs=sorted([f for f in allfs if f['properties']['in_framework']],key=lambda f:f['properties']['hex_id'])
ids={f['properties']['hex_id'] for f in fs};rows=[]
for i,f in enumerate(fs,1):
 p=f['properties'];p['map_no']=i;p['zone_codes']=';'.join(k for k in ORDER if p[k]);p['zone_names']='; '.join(NAMES[k] for k in ORDER if p[k])
 p['basis_T']=f"Официальные программы: {p['O_programs']}; коммерческие: {p['K_programs']}; отзывы: {p['U_reviews']}" if p['T'] else 'Нет зарегистрированного основания'
 p['basis_M']=f"Часто посещают: {p['M_respondents']} из {p['M_N']}; геопривязка территории места, не отдельных занятий во всей ячейке" if p['M'] else 'Нет геопривязанного основания'
 p['basis_P']=p['potential_roles'] or 'Нет зарегистрированного основания'
 p['basis_K']=p['K_status']
 p['basis_O']=p['restriction_basis'] or 'Нет зарегистрированного основания'
 p['restriction_status']='Датированный контекст; актуальность режима не установлена' if p['O_dated_action'] else 'Геометрическое условие' if p['O_geometric'] else 'Нет основания'
 rows.append({'№':i,'hex_id':p['hex_id'],'Зоны':p['zone_codes'],'Названия зон':p['zone_names'],**{k:p[k] for k in ORDER},'Т — основание':p['basis_T'],'П — основание':p['basis_P'],'М — основание':p['basis_M'],'К — основание':p['basis_K'],'О — основание':p['basis_O'],'Статус О':p['restriction_status'],'Доля воды, %':p['water_pct']})
save(OUT/'gis/Гексагоны_зоны.geojson',dict(type='FeatureCollection',features=fs))
with (OUT/'tables/Зоны_каждого_гексагона.csv').open('w',encoding='utf-8-sig',newline='') as h:
 w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
sectors=[f for f in load(inputs[2])['features'] if f['properties']['hex_id'] in ids]
for f in sectors:f['properties']['zone_name']=NAMES[f['properties']['zone']]
save(OUT/'gis/Секторы_зон.geojson',dict(type='FeatureCollection',features=sectors))
shutil.copy2(inputs[1],OUT/'gis/Исходный_каркас.geojson')
for n in ['06_Локальные_практики_по_местам.csv','07_Связь_анкета_место_практика.csv','18_Реестр_ограничений_по_действиям.csv','02_Ресурсные_точки_и_связь_с_каркасом.csv']:
 shutil.copy2(SRC/'tables'/n,OUT/'sources'/n)
shutil.copy2(inputs[3],OUT/'sources/Казанские_правила_исходная_реализация.py')
shutil.copy2(MAP/'gis/OpenFreeMap_Kingisepp.mbtiles',OUT/'gis/OpenFreeMap_Kingisepp.mbtiles')
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for fontfile in ['arial.ttf','arialbd.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+fontfile)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();assert p.read(str(MAP/'gis/Кингисепп_сводная_диагностика.qgz'))
bg0=next(l for l in p.mapLayers().values() if isinstance(l,QgsVectorTileLayer));renderer=bg0.renderer().clone();p.clear();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32635'))
uri=QgsDataSourceUri();uri.setParam('type','mbtiles');uri.setParam('url',str(OUT/'gis/OpenFreeMap_Kingisepp.mbtiles'))
bg=QgsVectorTileLayer(bytes(uri.encodedUri()).decode(),'OSM · OpenFreeMap');bg.setRenderer(renderer);bg.setLabelsEnabled(False);assert bg.isValid();p.addMapLayer(bg)
def layer(file,name):
 l=QgsVectorLayer(str(OUT/'gis'/file),name,'ogr');assert l.isValid();p.addMapLayer(l);return l
def fill(c,o='white',w=.15):return QgsFillSymbol.createSimple(dict(color=c,outline_color=o,outline_width=str(w)))
sec=layer('Секторы_зон.geojson','Пять зон · сочетания');sec.setRenderer(QgsCategorizedSymbolRenderer('zone',[QgsRendererCategory(k,fill(COL[k],'#ffffff',.12),NAMES[k]) for k in ORDER]))
sec.setOpacity(0.55)
grid=layer('Гексагоны_зоны.geojson','26 гексагонов исходного каркаса');grid.setRenderer(QgsSingleSymbolRenderer(fill('transparent','#59616a',.18)))
ls=QgsPalLayerSettings();ls.fieldName='map_no';ls.placement=Qgis.LabelPlacement.OverPoint
fmt=QgsTextFormat();fmt.setFont(QFont('Arial',10));fmt.setSize(10);fmt.setColor(QColor('#18242d'));buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.8);buf.setColor(QColor('white'));fmt.setBuffer(buf);ls.setFormat(fmt);grid.setLabeling(QgsVectorLayerSimpleLabeling(ls));grid.setLabelsEnabled(True)
border=layer('Исходный_каркас.geojson','Исходная граница каркаса');border.setRenderer(QgsSingleSymbolRenderer(fill('transparent','#426F68',.65)))
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(320,180))
def text(x,y,w,h,t,size=9,bold=False):
 l=QgsLayoutItemLabel(layout);l.setText(t);font=QFont('Arial',int(size),QFont.Bold if bold else QFont.Normal);font.setPointSizeF(size);l.setFont(font);layout.addLayoutItem(l);l.attemptMove(QgsLayoutPoint(x,y));l.attemptResize(QgsLayoutSize(w,h));return l
text(7,3,308,10,'Кингисепп · зонирование туристского каркаса',16,True)
text(7,14,308,7,'Апробация казанской методики · 26 гексагонов · сетка 250 м',9)
m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(7,25));m.attemptResize(QgsLayoutSize(220,133));m.setCrs(p.crs());e=QgsCoordinateTransform(grid.crs(),p.crs(),p).transformBoundingBox(grid.extent());e.grow(180);m.zoomToExtent(e);m.setLayers([grid,border,sec,bg]);m.setKeepLayerSet(True)
text(233,25,81,8,'Зоны и число гексагонов',10,True)
counts={k:sum(f['properties'][k] for f in fs) for k in ORDER}
legend=['Т · Туристское использование\nи восприятие — 18','П · Зона потенциала — 8','М · Значимые места\nгорожан — 20','К · Конфликты и помехи — 0','О · Зона ограничений* — 17']
for j,k in enumerate(ORDER):
 box=QgsLayoutItemShape(layout);box.setShapeType(QgsLayoutItemShape.Rectangle);box.setSymbol(fill(COL[k]));layout.addLayoutItem(box);box.attemptMove(QgsLayoutPoint(234,38+j*17));box.attemptResize(QgsLayoutSize(5,5));text(242,34+j*17,72,16,legend[j],9)
text(233,124,80,31,'* Контекст сезонного режима\nвыхода на лёд. Актуальность\nне установлена; ограничение\nотносится к водному занятию.',8)
text(7,161,308,7,'Равные секторы — сочетания зон. Номера соответствуют строкам таблицы; площади секторов не измеряют интенсивность.',7.4)
text(7,170,308,7,'Данные: 11.12.2026 · Исходный каркас сохранён · Подложка: OpenFreeMap · © OpenMapTiles · © OpenStreetMap contributors',7)
p.layoutManager().addLayout(layout);p.setTitle('Кингисепп — зонирование по казанской методике');p.setFilePathStorage(Qgis.FilePathType.Relative)
assert p.write(str(OUT/'gis/Кингисепп_зоны.qgz'))
export=QgsLayoutExporter(layout);settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=220;assert export.exportToImage(str(OUT/'maps/Кингисепп_зоны.png'),settings)==QgsLayoutExporter.Success
settings.dpi=110;assert export.exportToImage(str(OUT/'maps/Предпросмотр.png'),settings)==QgsLayoutExporter.Success
notes='''Зонирование выполнено для каждого из 26 гексагонов исходного туристского каркаса. Сохранены пять казанских зон и принцип независимого присутствия основания: один гексагон может относиться к нескольким зонам. Сумма чисел по зонам превышает число гексагонов.
Т: хотя бы одно присутствие в официальных программах, коммерческих предложениях или отзывах. П: связующие ячейки исходного каркаса; вне его — ресурс с расчётным подходом до 15 минут либо короткая связь до 10 минут. М: прямое свидетельство практики, ценности или сохранения места; в Кингисеппе доступна геопривязка ответов «5 — часто посещаю», база 74 анкеты. К: адресное свидетельство конкретной помехи. О: полностью водная ячейка без зарегистрированного пешеходного моста либо документированный режим конкретного действия. Использована актуальная казанская редакция с минимум одним основанием, а не ранние пороги процентилей.
Пять зон — названия методики; доступные данные для их обоснования в городах различаются. М здесь показывает зарегистрированные практики, а не измеренную привязанность или согласие на туризм. Свидетельство о территории распространяется на пересекающие её ячейки и не становится отдельным опросным подтверждением в каждой из них. Частоты туристских источников не являются измерением потока.
Все 17 ячеек О внутри каркаса имеют датированный контекст водного занятия; ни одна из них не является полностью водной по геометрическому критерию. Постановление 11.12.2025 №4220 и сообщение 02.02.2026 не подтверждают действующий запрет на 11.12.2026. Сохранён казанский способ учитывать датированное основание с явной отметкой статуса. Это не запрет на посещение всего гексагона или прогулку по берегу. Если показывать только актуально подтверждённые правовые режимы, текущая база их для этих ячеек не устанавливает.
Внутри каркаса нет зарегистрированного адресного случая К. Найденный случай у автостанции — вне исходной границы. Ноль не доказывает отсутствия помех. Внешние кандидаты потенциала не включены в эти 26 ячеек и не расширяют исходную границу.
Исходные файлы не изменены. Координаты GeoJSON: WGS84; карта и метрические проверки: EPSG:32635. Номера на карте — ключ к таблице; исходные hex_id сохранены. Файлы QGIS и подложка работают локально на сохранённых масштабах.
'''
(OUT/'Пояснения.txt').write_text(notes,encoding='utf-8')
headers=list(rows[0]);table='<table><thead><tr>'+''.join('<th>'+html.escape(k)+'</th>' for k in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]))+'</td>' for k in headers)+'</tr>' for r in rows)+'</tbody></table>'
report='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Кингисепп — зонирование</title><style>body{font:16px/1.5 Arial;margin:28px;color:#243640}a{color:#176181}img{width:100%;max-width:1600px}pre{white-space:pre-wrap;font:inherit;max-width:1100px}.scroll{overflow:auto}table{border-collapse:collapse;font-size:13px}th,td{border:1px solid #ccc;padding:8px;min-width:80px;vertical-align:top}th{background:#e8f0f3}td:nth-child(4){min-width:240px}</style><h1>Кингисепп: зоны каждого гексагона</h1><p>26 из 26 ячеек получили хотя бы одну зону. Пересечения сохранены по методике Казани.</p><p><a href="maps/Кингисепп_зоны.png">Карта PNG</a> · <a href="tables/Зоны_каждого_гексагона.csv">Таблица CSV</a> · <a href="gis/Гексагоны_зоны.geojson">GeoJSON</a> · <a href="gis/Кингисепп_зоны.qgz">QGIS</a></p><img src="maps/Кингисепп_зоны.png"><h2>Правила и границы интерпретации</h2><pre>'''+html.escape(notes)+'''</pre><h2>Все гексагоны и основания</h2><div class="scroll">'''+table+'</div></html>'
(OUT/'Открыть_результат.html').write_text(report,encoding='utf-8')
assert len(fs)==26 and len(ids)==26 and all(f['properties']['zone_codes'] for f in fs)
metric=Transformer.from_crs(4326,32635,always_xy=True).transform
partition_errors=[]
for f in fs:
 pp=[shape(s['geometry']) for s in sectors if s['properties']['hex_id']==f['properties']['hex_id']]
 assert len(pp)==sum(f['properties'][k] for k in ORDER)
 err=unary_union([transform(metric,g) for g in pp]).symmetric_difference(transform(metric,shape(f['geometry']))).area
 partition_errors.append(err);assert err<.02,err
assert before=={str(f):digest(f) for f in inputs}
assert digest(OUT/'gis/Исходный_каркас.geojson')==digest(inputs[1])
assert not any(f['properties']['O_geometric'] for f in fs)
assert p.read(str(OUT/'gis/Кингисепп_зоны.qgz')) and all(l.isValid() for l in p.mapLayers().values())
audit=dict(frame_hexes=len(fs),assigned=26,counts=counts,combinations=dict(Counter(f['properties']['zone_codes'] for f in fs)),inputs_sha256=before,inputs_unchanged=True,boundary_unchanged=True,sector_partition_verified=True,qgis_reopened_all_layers_valid=True,restriction_current_applicability='Не установлена',restriction_geometric_cells=0)
save(OUT/'audit/Проверка.json',audit);shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
with zipfile.ZipFile(OUT/'Кингисепп_зоны_комплект.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in OUT.rglob('*'):
  if f.is_file() and f.suffix not in ['.zip','.qgz~']:z.write(f,f.relative_to(OUT))
print(json.dumps(audit,ensure_ascii=False),flush=True)
