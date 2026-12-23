from pathlib import Path
import json,shutil,hashlib,html
from qgis.core import *
from qgis.PyQt.QtGui import QFontDatabase,QFont,QFontMetrics

BASE=Path(__file__).resolve().parents[2];WORK=BASE/'work/kingisepp_v9';SRC=BASE/'outputs/Кингисепп_карты_единый_стиль_v8';OUT=BASE/'outputs/Кингисепп_четыре_карты_картографическая_подложка_v9'
for d in ['gis','maps/png','maps/pdf','audit','code','sources']:(OUT/d).mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before={str(p):sha(p)for p in SRC.rglob('*')if p.is_file()}
for n in ['current_metrics.geojson','current_boundary.geojson','city_boundary.geojson']:shutil.copy2(SRC/'gis'/n,OUT/'gis'/n)
for src,dst in [(WORK/'OpenFreeMap_Kingisepp.mbtiles',OUT/'gis/OpenFreeMap_Kingisepp.mbtiles'),(WORK/'basemap_provenance.json',OUT/'sources/Подложка_происхождение.json'),(WORK/'positron_original.json',OUT/'sources/Positron_исходный_стиль.json')]:shutil.copy2(src,dst)
app=QgsApplication([],False);app.initQgis();app.setMaxThreads(1)
for f in ['arial.ttf','arialbd.ttf','ariali.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
assert QFontMetrics(QFont('Arial')).inFont('К')
p=QgsProject.instance();assert p.read(str(SRC/'gis/Кингисепп_единый_стиль.qgz'))
kept=[]
for layout in list(p.layoutManager().layouts()):
 if layout.name()[:2]in ['01','02','03','04']:kept.append(layout)
 else:p.layoutManager().removeLayout(layout)
assert len(kept)==4
uri=QgsDataSourceUri();uri.setParam('type','mbtiles');uri.setParam('url',str(OUT/'gis/OpenFreeMap_Kingisepp.mbtiles'))
basemap=QgsVectorTileLayer(bytes(uri.encodedUri()).decode(),'Картографическая подложка OSM · OpenFreeMap Positron');assert basemap.isValid(),basemap.error().summary()
style=json.load(open(WORK/'positron_original.json',encoding='utf8'))
# Keep the provider's complete cartographic geometry style; omit label layers as requested.
style['layers']=[l for l in style['layers']if l.get('type')not in ['symbol','raster']]
converter=QgsMapBoxGlStyleConverter();result=converter.convert(style);assert result==QgsMapBoxGlStyleConverter.Success,converter.errorMessage()
renderer=converter.renderer().clone()
# QGIS 3.40 translates MapLibre geometry-type to an empty field name.
# Repair that conversion, retaining the provider's source rules and cartography.
render_styles=renderer.styles()
for rs in render_styles:
 if '""' in rs.filterExpression():rs.setFilterExpression(rs.filterExpression().replace('""','geometry_type($geometry)'))
renderer.setStyles(render_styles)
basemap.setRenderer(renderer);basemap.setLabelsEnabled(False);p.addMapLayer(basemap)
(OUT/'sources/Positron_без_подписей.json').write_text(json.dumps(style,ensure_ascii=False,indent=2),encoding='utf8')
bg_names={'Муниципальная граница','OSM · улицы и дорожки','OSM · здания','OSM · зелёные территории','OSM · водоёмы','Луга · сохранённая геометрия OSM','OSM · водотоки','Сетка 250 м · без подписей'}
used={basemap.id()}
for layout in kept:
 for item in layout.items():
  if isinstance(item,QgsLayoutItemMap):
   old=item.layers();thematic=[l for l in old if l.name()not in bg_names]
   city=[l for l in old if l.name()=='Муниципальная граница']
   layers=thematic+city+[basemap];item.setLayers(layers);item.setKeepLayerSet(True);used.update(l.id()for l in layers)
  elif isinstance(item,QgsLayoutItemLabel)and item.text().startswith('Подложка:'):
   item.setText('Подложка: OpenFreeMap · © OpenMapTiles · © OpenStreetMap contributors')
for lid in list(p.mapLayers()):
 if lid not in used:p.removeMapLayer(lid)
for l in p.mapLayers().values():
 if isinstance(l,QgsVectorLayer):
  file=Path(l.source().split('|')[0]);assert (OUT/'gis'/file.name).exists(),file
  subset=l.subsetString();l.setDataSource(str(OUT/'gis'/file.name),l.name(),'ogr')
  if subset:assert l.setSubsetString(subset)
  l.setLabelsEnabled(False);assert l.isValid()
for l in p.mapLayers().values():p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(l.name()in {'Каркас v7 · граница','Каркас v7 · средняя доля','Каркас v7 · связи','Каркас v7 · О вне границы','Муниципальная граница',basemap.name()})
p.setTitle('Кингисепп — четыре карты по казанской методике');p.setFilePathStorage(Qgis.FilePathType.Relative);assert p.write(str(OUT/'gis/Кингисепп_четыре_карты.qgz'))
print('BASEMAP',basemap.isValid(),'STYLE RULES',len(style['layers']),'WARNINGS',converter.warnings(),flush=True)
for layout in sorted(kept,key=lambda l:l.name()):
 stem=layout.name();ex=QgsLayoutExporter(layout);png=QgsLayoutExporter.ImageExportSettings();png.dpi=300;pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=300;pdf.rasterizeWholeImage=True
 assert ex.exportToImage(str(OUT/'maps/png'/(stem+'.png')),png)==QgsLayoutExporter.Success
 assert ex.exportToPdf(str(OUT/'maps/pdf'/(stem+'.pdf')),pdf)==QgsLayoutExporter.Success
 print('EXPORTED',stem,flush=True)
assert before=={str(Path(f)):sha(Path(f))for f in before}
assert all(sha(OUT/'gis'/n)==sha(SRC/'gis'/n)for n in ['current_metrics.geojson','current_boundary.geojson'])
record=dict(only_four_kazan_series_maps=True,archived_experiments_not_included=True,scenario_band_not_included=True,student_project_not_used=True,analytic_data_and_boundary_unchanged=True,source_files_unchanged=True,source_files_checked=len(before),basemap_provider='OpenFreeMap Positron / OpenMapTiles / OSM',basemap_style_rules=len(style['layers']),basemap_label_layers_omitted=True,style_conversion_warnings=converter.warnings())
(OUT/'audit/Оформление_и_сохранность.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
notes='''КИНГИСЕПП: ЧЕТЫРЕ КАРТЫ ПО КАЗАНСКОЙ СХЕМЕ

01 — официальное туристское предложение; 02 — коммерческие экскурсии; 03 — туристские отзывы; 04 — итоговый туристский каркас. Использованы ранее рассчитанные данные v7. Контур, частоты, доли и соединения не пересчитывались. Итоговый каркас: 18 исходных ячеек К>0 или У>0 и 8 ячеек сетевых соединений по казанскому правилу до 1125 м на одну связь. Это модельные соединения, а не наблюдённые или студенческие маршруты. Официальное предложение входит в показатель интенсивности; только О само по себе не создаёт исходную туристскую ячейку.

В этот комплект не входят пробная сценарная полоса ±40 м, карта реконструкций v4, ранний контур О/К/У v6 и архивные сравнения. Они не используются для обоснования итоговой карты. Студенческий проект не использован; исходники и предыдущие выпуски сохранены без изменений.

Подложка заменена полностью: готовый картографический стиль Positron, OpenFreeMap, схема OpenMapTiles на данных OpenStreetMap. Это полноценная тайловая карта с иерархией и оформлением дорог, застройкой, землепользованием, лесами, парками, железной дорогой и гидрографией. Ранее вручную собранный фон из отдельных GeoJSON больше не используется. По просьбе пользователя слои названий подложки отключены, как и дополнительные подписи объектов. На листах оставлены название, карта и условные обозначения.

Для двух окон карты сохранены 18 векторных тайлов в локальной подложке MBTiles. Условия OpenFreeMap допускают скачивание до 3000 тайлов / 50 МБ с максимум четырьмя запросами одновременно; фактический объём и URL сохранены в sources. Источник геометрии тайлов — снимок OpenFreeMap 20261122, фиксация 10.12.2026. Подложка не является обновлением аналитического OSM-графа. Атрибуция: OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors. https://openfreemap.org/quick_start/ ; https://openfreemap.org/ ; https://www.openstreetmap.org/copyright

PDF и PNG A3 300 dpi; редактируемый QGIS-проект с четырьмя макетами и относительными путями. Переносить всю папку; подложка для сохранённых окон работает без интернета. Сохранены только необходимые масштабные уровни и два окна оформления, а не карта для произвольного приближения по всей области.
'''
(OUT/'Пояснения_к_четырём_картам.txt').write_text(notes,encoding='utf8')
titles=[('01_Официальные_программы','Официальное туристское предложение'),('02_Коммерческие_программы','Коммерческие экскурсии'),('03_Туристские_отзывы','Туристские отзывы'),('04_Туристский_каркас','Итоговый туристский каркас')]
report='<!doctype html><html lang="ru"><meta charset="utf-8"><title>Кингисепп — четыре карты</title><style>body{font:17px/1.6 Arial;max-width:1180px;margin:36px auto;padding:0 24px;color:#26392f}img{width:100%;border:1px solid #ddd}pre{white-space:pre-wrap;font:inherit}a{color:#245e89}article{margin:28px 0 42px}</style><h1>Кингисепп: четыре карты по казанской схеме</h1><p>Полноценная картографическая подложка OSM в готовом стиле OpenFreeMap Positron. Название, карта и легенда; без подписей объектов.</p><p><a href="gis/Кингисепп_четыре_карты.qgz">Проект QGIS</a> · <a href="Пояснения_к_четырём_картам.txt">Методические пояснения</a></p>'
for stem,title in titles:report+=f'<article><h2>{title}</h2><p><a href="maps/pdf/{stem}.pdf">PDF A3</a> · <a href="maps/png/{stem}.png">PNG 300 dpi</a></p><img src="maps/png/{stem}.png" loading="lazy" alt="{title}"></article>'
report+='<h2>Состав и источники</h2><pre>'+html.escape(notes)+'</pre></html>'
(OUT/'00_Четыре_карты_Кингисеппа.html').write_text(report,encoding='utf8')
for f in WORK.glob('*.py'):shutil.copy2(f,OUT/'code'/f.name)
