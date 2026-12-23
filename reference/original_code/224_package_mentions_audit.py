from pathlib import Path
import json,sqlite3,shutil,html
from collections import Counter
from qgis.core import *
ROOT=Path(__file__).resolve().parents[1]/'outputs/Проверка_полноты_туристского_слоя_2026-12-07'
audit=json.loads((ROOT/'Полная_проверка_мест.json').read_text(encoding='utf-8'));report=json.loads((ROOT/'Итоги_проверки.json').read_text(encoding='utf-8'));unresolved=json.loads((ROOT/'Неразрешённые_позиции.json').read_text(encoding='utf-8'))
assert sum(r['U'] for r in audit)==5169
assert sum(r['U']>0 for r in audit)==348
assert len(audit)==464 and len({r['place_id'] for r in audit})==464
assert not report['frequency_discrepancies']
keys=[k for k in audit[0] if k!='geometry_hex_ids'];db=sqlite3.connect(ROOT/'gis/Tourism_Completeness_Audit.gpkg')
for tab,rows in [('place_audit',audit),('missing_geometry',[r for r in audit if r['status']=='catalog_without_geometry'])]:
 db.execute('DROP TABLE IF EXISTS '+tab);db.execute('CREATE TABLE '+tab+' ('+','.join('"'+k+'" TEXT' for k in keys)+')');db.executemany('INSERT INTO '+tab+' VALUES ('+','.join('?' for k in keys)+')',[[str(r[k]) for k in keys] for r in rows]);db.execute('DELETE FROM gpkg_contents WHERE table_name=?',(tab,));db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description,srs_id) VALUES (?,'attributes',?,?,NULL)",(tab,tab,'All source place records, including non-spatial unresolved records'))
db.commit();assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close()
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
extent=None
for key in ['places_points','places_lines','places_areas']:
 l=QgsVectorLayer(str(ROOT/'gis/Tourism_Completeness_Audit.gpkg')+'|layername='+key,key,'ogr');assert l.isValid();l.setSubsetString("status IN ('not_counted_in_hexes','partially_counted_in_hexes')")
 if l.geometryType()==QgsWkbTypes.PolygonGeometry:l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'180,90,90,35','outline_color':'#a95d63','outline_width':'.30'}))
 elif l.geometryType()==QgsWkbTypes.LineGeometry:l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#a95d63','line_width':'.65'}))
 else:l.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#a95d63','size':'2'}))
 p.addMapLayer(l)
 if extent is None:extent=l.extent()
 else:extent.combineExtentWith(l.extent())
for key in ['place_audit','missing_geometry']:
 l=QgsVectorLayer(str(ROOT/'gis/Tourism_Completeness_Audit.gpkg')+'|layername='+key,key,'ogr');assert l.isValid();p.addMapLayer(l)
p.setFilePathStorage(Qgis.FilePathType.Relative);p.setTitle('Аудит полноты: неучтённые туристские места');p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,p.crs()));assert p.write(str(ROOT/'gis/Tourism_Completeness_Audit.qgz'))
statuslabels={'counted_in_hexes':'Учтено в частотах гексагонов','not_counted_in_hexes':'Геометрия есть, прямого учёта в гексагонах нет','partially_counted_in_hexes':'Неполный учёт источников в гексагонах','catalog_without_geometry':'Геометрия отсутствует','outside_city_geometry':'Вне границы Казани','official_or_view_only':'Только официальное предложение / показ из транспорта'}
ordered=sorted(audit,key=lambda r:(r['status']=='counted_in_hexes',-r['U'],-r['K'],r['name']))
table=''.join('<tr><td>'+html.escape(r['name'])+'</td><td>'+str(r['U'])+'</td><td>'+str(r['K'])+'</td><td>'+str(r['O'])+'</td><td>'+html.escape(statuslabels[r['status']])+'</td><td>'+html.escape(r['precision'])+'</td></tr>' for r in ordered)
text='''ПРОВЕРКА ПОЛНОТЫ ТУРИСТСКОГО СЛОЯ. 07.12.2026
Вывод: текущая итоговая карта НЕ отражает весь сохранённый реестр туристских упоминаний. Её граница и индекс требуют пересчёта после исправления пространственного учёта.

ОБЪЁМ ПРОВЕРКИ
Проверены все 5169 сохранённых пар «отзыв — место», все 348 разных мест из отзывов, все строки реестра позиций официальных и коммерческих программ, 389 геометрий мест и все 11572 ячейки итоговой карты. Полный реестр проверки содержит 464 идентификатора мест, включая 75 без геометрии. Это сверка всей ранее извлечённой разметки, а НЕ повторное ручное чтение 570 оригинальных текстов. 556 отзывов имеют извлечённые места; оставшиеся 14 здесь не перечитывались. Исчерпывающая полнота извлечения из исходных текстов этой проверкой не доказана.

РЕЗУЛЬТАТ ПО 348 МЕСТАМ ИЗ ОТЗЫВОВ
148 — упоминания прямо учтены в частотах гексагонов.
123 — геометрия есть, но источники не полностью перенесены в частоты (119 без прямого учёта, 4 с неполным учётом источников).
75 — записи есть в каталоге, геометрии нет.
2 — геометрии вне границы Казани.
2923 пары «отзыв — место» не имеют прямого назначения в ячейку по идентификатору места. Это НЕ 2923 разных отзыва и НЕ число туристов. Один отзыв может относиться к нескольким местам, а соседние объекты могут дать тому же отзыву представление в ячейке.
Числовые частоты на карте совпадают с использованными таблицами по ячейкам. Ошибка не в арифметике: таблицы по ячейкам охватывают лишь часть географии мест, а отдельный слой протяжённых объектов при сборке итоговой карты был пропущен.

ПРИМЕРЫ
Набережная озера Кабан: 44 отзыва, 8 официальных программ, нет назначения в ячейки; геометрия — ориентировочный береговой контур, точный участок в отзывах не установлен.
Мост Миллениум: 55 отзывов, 2 официальные программы, нет назначения в ячейки. Геометрия пересекает 5 ячеек, все 5 вне нынешней границы.
Озеро Нижний Кабан: 107 отзывов, 2 коммерческие программы. Упоминание озера не доказывает использование всей акватории или всей набережной.
Казанский Кремль: 438 отзывов; улица Баумана: 366. Их территории оказались внутри нынешней границы за счёт других мест и связей, но общие упоминания этих объектов не перенесены непосредственно в частоты. Поэтому затронут и цвет, а не только граница.
Парк Горького: 23 отзыва; геометрия пересекает 12 ячеек, все вне нынешней границы.

ЧТО СОХРАНЕНО
00_Полный_реестр_проверки.html — читаемый список всех 464 записей с частотами, статусами и точностью привязки.
Полная_проверка_мест.json — все записи и пересечённые ячейки.
Итоги_проверки.json — итоги и примеры.
Неразрешённые_позиции.json — 32 позиции программ без надёжной привязки или состава.
gis/Tourism_Completeness_Audit.gpkg — исходные геометрии со статусами и полные таблицы place_audit, missing_geometry.
gis/Tourism_Completeness_Audit.qgz — проект для просмотра геометрий, не полностью учтённых в гексагонах.

ПРАВИЛО ИСПРАВЛЕНИЯ НУЖНО ЗАФИКСИРОВАТЬ ДО НОВОЙ ГРАНИЦЫ
Точечные объекты следует привязать к реальным координатам, здания и ограниченные территории — к их геометрии, улицы/мосты/набережные — к проверенным линиям или территориям. Общие упоминания воды и больших районов требуют отдельного признака пространственной неопределённости; нельзя автоматически объявить всю акваторию посещённой. Число отзывов объекта нельзя без пояснения размножать на каждую пересечённую ячейку и трактовать как точное внимание к каждому её участку. После исправления геопривязки нужны новое назначение источников, пересчёт К/У/О по уникальным ID, повторный отбор ячеек, расчёт связей и границы.
'''
(ROOT/'00_РЕЗУЛЬТАТ_ПРОВЕРКИ.txt').write_text(text,encoding='utf-8')
(ROOT/'00_Полный_реестр_проверки.html').write_text('<!doctype html><meta charset="utf-8"><title>Проверка полноты туристского слоя</title><style>body{font:15px Arial;margin:32px;color:#263d43}pre{white-space:pre-wrap;line-height:1.5;max-width:1100px}table{border-collapse:collapse;font-size:13px}td,th{padding:8px;border:1px solid #ddd;vertical-align:top}th{position:sticky;top:0;background:#eee}tr:nth-child(even){background:#fafafa}</style><h1>Проверка полноты туристского слоя</h1><pre>'+html.escape(text)+'</pre><h2>Все 464 записи</h2><table><thead><tr><th>Место</th><th>У</th><th>К</th><th>О</th><th>Результат</th><th>Точность / основание</th></tr></thead><tbody>'+table+'</tbody></table>',encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
finalroot=Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
(finalroot/'ВАЖНО_ПОЛНОТА_КАРТЫ.txt').write_text('Проверка 07.12.2026 выявила неполноту пространственного учёта. Карта не отражает весь реестр туристских упоминаний; граница и индекс требуют пересчёта. Подробности: соседний комплект «Проверка_полноты_туристского_слоя_2026-12-07», 00_РЕЗУЛЬТАТ_ПРОВЕРКИ.txt. Текущая карта сохранена для сверки; автоматически расширять границу на всю геометрию неопределённых объектов нельзя.\n',encoding='utf-8')
print('AUDIT_PACKAGE_COMPLETE',len(audit),sum(r['U'] for r in audit),flush=True)
