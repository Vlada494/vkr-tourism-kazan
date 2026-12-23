import sys, pathlib, json, csv, hashlib, collections, shutil, zipfile, re, warnings
warnings.filterwarnings('ignore')
sys.path[:0]=['work/pythonlib',r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\work\geo-lib']
from shapely.geometry import shape
import fitz
R=pathlib.Path.cwd(); O=R/'outputs/Карта_задач_развития_каркаса_2026-12-11'
S=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки')
C=R/'outputs/Сравнительный_анализ_каркаса_2026-12-10'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
tasks=read(O/'Участки_и_действия.json'); summary=read(O/'Сводка_карты.json')
source=json.loads((S/'data.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
obj=read(C/'Места_и_свидетельства.json'); res=read(C/'Внешние_ресурсы_с_проверкой_качества.json')
cells=read(O/'Гексагоны_с_задачами.geojson')['features']; areas=read(O/'Участки_задач.geojson')['features']; routes=read(O/'Расчётные_связи.geojson')['features']
original={f['properties']['hex_id']:f for f in source['hexes']['features']}
ids={t['id']:t for t in tasks}
assert len(tasks)==len(ids)==171
assert dict(collections.Counter(t['category'] for t in tasks))=={'preserve':48,'conflict':20,'connect':103}
assert dict(collections.Counter(t['subtype'] for t in tasks))=={'named_place':68,'resource':77,'bridge':22,'link':4}
for t in tasks:
 assert len(t['actions'])>=2 and all(a.strip() for a in t['actions'])
 assert t['verification'] and t['evidence'] and t['condition']
 assert set(t['hex_ids'])<=original.keys()
 assert t['rule_ids'] and all(i in {f'D{n:02}' for n in range(1,11)} for i in t['rule_ids'])
 if t['category']=='preserve': assert obj[t['source_id']]['types']['local'] and not obj[t['source_id']]['types']['conflict']
 if t['category']=='conflict': assert obj[t['source_id']]['types']['conflict']
assert {t['source_id'] for t in tasks if t['category']=='preserve'}.isdisjoint({t['source_id'] for t in tasks if t['category']=='conflict'})
rids={rid for t in tasks if t['subtype']=='resource' for rid in t['resource_ids']}
assert len(rids)==180 and all(res[rid]['not_flagged'] and res[rid]['frame_min']<=15 for rid in rids)
assert len([r for r in res.values() if not r['not_flagged']])==12
assert {t['source_id'] for t in tasks if t['subtype']=='link'}=={'LINK_03','LINK_11','LINK_13','LINK_14'}
assert all(t['evidence']['path']['walk_min']<=15 for t in tasks if t['subtype']=='link')
for t in tasks:
 if t['subtype']=='bridge':
  p=original[t['hex_ids'][0]]['properties']; assert not p['in_framework'] and p['bridge']['valid']
assert len(cells)==925 and len(areas)==171 and len(routes)==26
for f in cells:
 src=original[f['properties']['hex_id']]
 assert f['geometry']==src['geometry']
 assert all(f['properties'][k]==v for k,v in src['properties'].items())
 assert set(f['properties']['development_task_ids'])=={t['id'] for t in tasks if f['properties']['hex_id'] in t['hex_ids']}
assert sum(bool(f['properties']['development_task_ids']) for f in cells)==368
assert len({h for t in tasks if t['category']=='connect' for h in t['hex_ids'] if not original[h]['properties']['in_framework']})==110
assert all(shape(f['geometry']).is_valid and not shape(f['geometry']).is_empty for f in areas+routes)
with (O/'Участки_и_конкретные_действия.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
assert len(rows)==171 and {r['ID'] for r in rows}==ids.keys()
assert all(r['Конкретные действия']=='\n'.join(f'{n+1}. {a}' for n,a in enumerate(ids[r['ID']]['actions'])) for r in rows)
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(S/'data.js')==summary['source_hash']=='95338e89dd278646834ef6a49bf0229976388f5586cf9bcd88e441149f4df428'
assert sha(S/'Карта_зон_Казани.html')==sha(O/'Исходная_карта_зон_без_изменений.html')
assert read(O/'Основа_карты.json')['boundary']==source['boundary']
html=(O/'Карта_задач_развития.html').read_text(encoding='utf-8')
assert all(tag not in html for tag in ['__PAYLOAD__','__LEAFLET_JS__','__LEAFLET_CSS__'])
assert not re.search(r'<script[^>]+src=',html,re.I)
doc=fitz.open(O/'Карта_задач_и_примеры.pdf'); assert len(doc)==4
for page in doc:
 assert page.get_text().strip() and '11.12.2026' in page.get_text()
 for b in page.get_text('blocks'):
  assert b[0]>=-1 and b[1]>=-1 and b[2]<=page.rect.width+1 and b[3]<=page.rect.height+1, b[:4]
doc.close()
audit=dict(status='passed',date='2026-12-11',task_records=171,task_cells=368,external_candidate_cells=110,resource_records=180,excluded_flagged_resources=12,source_properties_and_geometries_unchanged=True,source_boundary_unchanged=True,source_map_byte_identical=True,all_task_geometries_valid=True,csv_actions_match_json=True,pdf_pages=4,pdf_review='Все четыре страницы просмотрены после последней сборки; текст не выходит за страницу.',browser_checks=['Карточка C16: адресные действия и scrollTop=0','Поиск Гладилова: две записи и две ячейки','Карточка E19: пять действий, адреса и ограничения','Ранее проверены три группы, четыре соединения L, исходные признаки фоном и общий охват','В итоговой версии ошибок JavaScript в журнале нет'],browser_test_url='http://127.0.0.1:8766/',browser_limitation='Автоматическое открытие file: запрещено политикой браузера. Интерфейс проверен через локальный HTTP; библиотеки и данные встроены в HTML.')
(O/'Проверка_результата.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
readme='''КАРТА ЗАДАЧ РАЗВИТИЯ ТУРИСТСКОГО КАРКАСА КАЗАНИ
Дата карты: 11.12.2026. Срез исходной базы: 10.12.2026.

ОТКРЫТЬ
Откройте «Карта_задач_развития.html» в браузере. Данные и Leaflet встроены в файл; загрузка внешней подложки не требуется. Нажмите ячейку, маркер или запись каталога. В карточке — конкретные действия, проверка результата, ограничения и раскрываемые источники. Поиск работает по названиям и действиям; группы можно включать отдельно. Кнопка «Все задачи» показывает всю исследованную выборку.

ТРИ ГРУППЫ
Зелёный: 48 именованных мест — сохранить зафиксированное существующее использование при проверке нового предложения. 45 находятся внутри, два снаружи, одно пересекает границу. Это интерпретация имеющихся ответов и признаков базы: точные повседневные траектории не оцифрованы, полная анкета в комплекте отсутствует.
Красный: 20 мест — уточнить актуальность указанной помехи и устранить именно её механизм. Источник и пространственная точность даны в карточке. Свидетельство не доказывает конфликт каждого объекта в красной ячейке или его туристское происхождение.
Синий: 103 записи внешних задач — 77 ресурсных ячеек, 22 короткие связки и четыре соединения компонентов. Они затрагивают 110 уникальных внешних ячеек. Это кандидаты на обследование и обоснование подключения; граница каркаса не расширена. Из ресурсных предложений исключены 12 записей с признаками утраты, реконструкции, неопределённой локализации или без названия; в 77 ячейках осталось 180 записей. Отсутствие флага качества не заменяет проверку сохранности и реального посещения.

ЕДИНИЦЫ И ПЕРЕКРЫТИЯ
171 запись — не 171 независимый участок или проект. В карте используются именованные места S/C, ресурсные ячейки E и расчётные связи B/L. Задачи могут перекрываться. Всего задача есть в 368 из 925 исходных ячеек. При совпадении задач красный цвет имеет приоритет; нажмите ячейку, чтобы увидеть полный состав. Неокрашенный участок не означает отсутствие ценности или проблем.
Контекстные гексагоны 250 м не являются границами земельных участков, проектирования или точными местами опыта респондента. Круглый маркер — ориентир контекстного участка, а не подтверждённый вход. GeoJSON: WGS84, координаты longitude/latitude.

ПРОВЕРКА ПЕРЕД РЕШЕНИЕМ
Пороги 10–15 минут авторские. Граф — локальный срез OSM от 03.11.2026; скорость 75 м/мин, без дополнительных затрат на уклон, лестницы и ожидание. Время внешнего ресурса дано до ближайшей части каркаса; соединения компонентов рассчитаны между представительскими узлами. Для проектирования требуется пересчёт от реальных входов и полного маршрута с возвратом.
Сервис true означает найденный моделью сервис в охвате 10 минут, false — не найденный в учтённом реестре и сети, null — неизвестность. Это не гарантия фактической доступности, режима или пригодности. Сначала проверять существующие услуги; отсутствие в модели не является автоматическим заданием на строительство.
Источники помех относятся к 2022–2026 годам; перед вмешательством нужно обновить состояние. Особые режимы, публичный доступ, согласие владельцев и совместимость с повседневной жизнью проверяются отдельно.

ФАЙЛЫ
Карта_задач_развития.html — интерактивная карта со всеми действиями.
Карта_задач_и_примеры.pdf — обзор и три увеличенных фрагмента с примерами; полный перечень действий находится в HTML и CSV.
Участки_и_конкретные_действия.csv — все 171 записи с действиями и проверкой результата (UTF-8 BOM).
Участки_и_действия.json — полный каталог с доказательствами.
Участки_задач.geojson — контекстные полигоны задач.
Гексагоны_с_задачами.geojson — все 925 исходных ячеек: исходные поля и геометрия сохранены, добавлены только поля задач.
Расчётные_связи.geojson — 26 исходных расчётных линий.
Основа_карты.json — локальные дороги, вода и неизменённая граница.
Основание_сравнительный_анализ.pdf — ранее выполненный сравнительный анализ.
Исходная_карта_зон_без_изменений.html — побайтовая копия исходной карты.
Сохранность_исходников.json и Проверка_результата.json — контроль источников и результатов.
Воспроизведение — финальные скрипты и шаблон. Они привязаны к существующей структуре рабочей папки и исходным данным; для переноса нужно настроить пути и Python-зависимости. Готовая HTML-карта от них не зависит.

ИСХОДНИКИ СОХРАНЕНЫ
Классификация исходных зон, все исходные атрибуты ячеек, их геометрия и граница каркаса проверены сравнением с источником. SHA256 исходного data.js:
95338e89dd278646834ef6a49bf0229976388f5586cf9bcd88e441149f4df428
Состав и контрольные суммы комплекта перечислены в Контрольные_суммы.json.
'''
(O/'Как_читать_карту.txt').write_text(readme,encoding='utf-8-sig')
scripts=O/'Воспроизведение'; scripts.mkdir(exist_ok=True)
for fn in ['build.py','assemble.py','print_map.py','map.html','finalize.py']:
 shutil.copy2(R/'work/development_tasks'/fn,scripts/fn)
shutil.copy2(R/'work/development_tasks/checked-2.png',O/'Карта_задач_центр.png')
manifest={str(p.relative_to(O)):sha(p) for p in sorted(O.rglob('*')) if p.is_file() and p.name!='Контрольные_суммы.json'}
(O/'Контрольные_суммы.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
z=O.with_suffix('.zip')
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as f:
 for p in sorted(O.rglob('*')):
  if p.is_file(): f.write(p,str(p.relative_to(O.parent)))
print(json.dumps(dict(validation='passed',records=len(tasks),files=len(manifest)+1,zip_bytes=z.stat().st_size),ensure_ascii=False))
