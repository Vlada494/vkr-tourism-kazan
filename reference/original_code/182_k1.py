"""Combine the verified NIR-3 releases. Run with the QGIS Python environment."""
from collections import Counter, defaultdict
import csv
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import zipfile

from qgis.core import (
    NULL, QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
    QgsGeometry, QgsProject, QgsSpatialIndex, QgsVectorFileWriter, QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant

ROOT, OUT, TEMP = (Path(s).resolve() for s in sys.argv[1:4])
DATE = ROOT/'2026-11-11'
TOUR = DATE/'python-570-3-html-json-570/outputs/NIR-3-T1-T4'
LOCAL = DATE/'files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3'
LC = LOCAL/'03_Таблицы'
LATEST = ROOT/'2026-11-12'
COMP = LATEST/'new-chat/outputs/NIR3_STAGE5_COMPARISON'
SP = LATEST/'3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
INTER = LOCAL.parent/'NIR3_LOCAL_STAGE2_4/Л2.4_Свод_и_пересечения.xlsx'
PT = TOUR/'gis/tourism_series.gpkg'
PM = TOUR/'gis/mentions_m.gpkg'
PL = LOCAL/'01_QGIS/local_l22.gpkg'
DB = OUT/'Казань_К1.gpkg'
TABLE = OUT/'Таблицы'
CRS = QgsCoordinateReferenceSystem('EPSG:32639')
TOUR_FIELDS = ('O','C','M')
LOCAL_FIELDS = ('L1','AX','AY')
CONTEXT_FIELDS = ('BB','BP','L4A','L4E','L4N','L4I','L4P','L4T','T4S','T4P','T4N')
COUNTS = TOUR_FIELDS + LOCAL_FIELDS + CONTEXT_FIELDS
NAMES = {
    'A':'Пересечение туристской представленности и локальных практик',
    'B':'Локально значимые места со слабой туристской представленностью',
    'C':'Выраженная туристская представленность при ограниченных локальных свидетельствах',
    'D':'Локальное использование вне наблюдаемой туристской структуры',
    'E':'Недостаточно данных для отнесения к типу A–D',
}
SPATIAL = {
    'heritage': ('heritage_hex_250', 'n_okn n_federal n_regional n_local n_check n_forming n_culture n_museum n_theatre n_gallery n_arts historic_pct territories_pct zones_pct'),
    'walk': ('walk_hex_250','has_anchor reach_5 reach_10 reach_15'),
    'transport': ('transport_hex_250','walk_stop_min walk_metro_min stop_name metro_name routes_10_n net_anchor stop_state metro_state'),
    'service': ('service_hex_250','n_food n_toilet n_wc_open n_wc_unknown n_wc_limited n_rest_pts rest_area_pct n_categories'),
    'barriers': ('barrier_hex_250','water_pct steps_m major_m rail_m fence_m waterway_m steps_n cross_n rail_cross_n gate_n bridge_n tunnel_n cross_line_n'),
}
ORIGINS = ('spass_tower','chasha','ekiyat','tukay_square')
INT = QVariant.Int
STR = QVariant.String
DOUBLE = QVariant.Double


def read_csv(path, delimiter=';'):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def csv_out(name, rows, columns=None):
    if columns is None:
        columns = list(rows[0])
    with (TABLE/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f, columns, delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def sql(path, query):
    with sqlite3.connect(path.as_uri()+'?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(query)]


def vec(path, table):
    layer = QgsVectorLayer(f'{path}|layername={table}',table,'ogr')
    assert layer.isValid(), (path,table)
    return layer


def write(layer, name):
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = 'GPKG'
    options.layerName = name
    if DB.exists():
        options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer,str(DB),QgsProject.instance().transformContext(),options)
    assert result[0] == QgsVectorFileWriter.NoError, result


def write_records(name, geometry, records, schema):
    layer = QgsVectorLayer(geometry+'?crs=EPSG:32639',name,'memory')
    provider = layer.dataProvider()
    provider.addAttributes([QgsField(key, kind) for key,kind in schema])
    layer.updateFields()
    features = []
    for record, g in records:
        f = QgsFeature(layer.fields())
        if g is not None:
            g = QgsGeometry(g)
            if QgsWkbTypes.isMultiType(layer.wkbType()):
                g.convertToMultiType()
            f.setGeometry(g)
        f.setAttributes([record.get(key) for key,_ in schema])
        features.append(f)
    assert provider.addFeatures(features)[0], name
    write(layer,name)


def source(path, locator=''):
    return path.as_uri() + ('#'+str(locator) if locator != '' else '')


def geom_layer(path, table, key):
    return {f[key]: f.geometry() for f in vec(path,table).getFeatures()}


def setup_spatial():
    with zipfile.ZipFile(SP) as z:
        project_entry = next(n for n in z.namelist() if n.endswith('.qgz'))
        assert Path(project_entry).name == project_entry
        (TEMP/project_entry).write_bytes(z.read(project_entry))
    project = QgsProject.instance()
    assert project.read(str(TEMP/project_entry))
    assert all(layer.isValid() for layer in project.mapLayers().values())
    layers = list(project.mapLayers().values())
    files = {}
    for name in SPATIAL:
        suffix = f'kazan_{name}_250m.gpkg'
        files[name] = next(Path(l.source().split('|')[0]) for l in layers if l.source().split('|')[0].endswith(suffix))
    base = {
        'city': next(l for l in layers if l.source().endswith('|layername=kazan_boundary')),
        'streets': next(l for l in layers if l.name()=='Улицы подложки'),
        'water': next(l for l in layers if 'osm_city_context.gpkg|layername=water' in l.source() and l.source().endswith('|layername=water')),
        'railways': next(l for l in layers if l.name()=='Железные дороги подложки'),
    }
    for name, layer in base.items():
        write(layer,name)
    for name in ('barrier_lines','barrier_points'):
        write(vec(files['barriers'],name),name)
    grid = geom_layer(PL,'hex_reference','hex_id')
    assert len(grid)==11572
    assert grid.keys()==geom_layer(PT,'hex_reference','hex_id').keys()
    index = QgsSpatialIndex(vec(PL,'hex_reference').getFeatures())
    fids = {f.id(): f['hex_id'] for f in vec(PL,'hex_reference').getFeatures()}
    spatial = {h:{} for h in grid}
    for block,(table, columns) in SPATIAL.items():
        original = geom_layer(files[block],table,'hex_id')
        assert original.keys()==grid.keys()
        assert all(g.equals(original[h]) or g.isGeosEqual(original[h]) for h,g in grid.items()), block
        for r in sql(files[block],f"SELECT hex_id,{','.join(columns.split())} FROM {table}"):
            spatial[r.pop('hex_id')].update(r)
    origins = defaultdict(dict)
    for r in sql(files['walk'],'SELECT hex_id,origin_id,walk_min FROM walk_origin_hex'):
        origins[r['hex_id']][r['origin_id']] = r['walk_min']
    for h, row in spatial.items():
        if not row['has_anchor']:
            for k in ('reach_5','reach_10','reach_15'):
                row[k] = None
        row.update({f'from_{k}_min':origins[h].get(k) for k in ORIGINS})
        row['walk_state'] = 'рассчитано' if row['has_anchor'] else 'не рассчитано: нет опоры'
        row['legal_state'] = 'есть учтённое покрытие; режим по документу' if any(row[k] for k in ('historic_pct','territories_pct','zones_pct')) else 'контуров в выгрузке нет; режим неизвестен'
    return files,grid,index,fids,spatial


def identity(objects):
    aliases = {}
    for key,r in objects.items():
        aliases[key] = key
        for part in r['Исходные ID'].split(' | '):
            for raw in part.partition(' ')[2].split(', '):
                if raw:
                    assert aliases.get(raw,key)==key, (raw,key)
                    aliases[raw] = key
    return aliases


def collect(objects, aliases):
    old_trace = COMP/'Таблицы/Трассировка_свидетельств.csv'
    trace = read_csv(old_trace)
    sets = defaultdict(lambda: defaultdict(set))
    events = []
    seen = set()
    t4_codes = {}
    for r in read_csv(TOUR/'tables/Т4_Все_тематические_свидетельства.csv',','):
        t4_codes[r['code']] = r['group']

    def event(key, ind, who, eid, status, locator, note='', fragment='', precision='объект'):
        events.append(dict(id=key or None,metric=ind,entity_id=who,evidence_id=eid,
                           status=status,precision=precision,source=locator,detail=note,excerpt=fragment))

    stage5_sets = defaultdict(lambda: defaultdict(set))
    for r in trace:
        key, ind, who, eid, status, locator, _, note, fragment = r.values()
        if ind in ('T1O','T1C','T2','L1','AX','AY','BB'):
            dest = {'T1O':'O','T1C':'C','T2':'M'}.get(ind,ind)
            accepted = key and (
                ind in ('L1','AX','AY','BB')
                or ind in ('T1O','T1C') and status not in ('вне территории','неоднозначно')
                or ind=='T2' and (status=='Учтено' or status.startswith('добавлена'))
            )
            if accepted:
                stage5_sets[key][dest].update(who.split())
                sets[key][dest].update(who.split())
                if ind in ('L1','AX','AY','BB'):
                    continue  # Use the respondent-level trace from the local release below.
            event(key,dest,who,eid,'учтено' if accepted else 'контекст / исключено',locator,
                  ' | '.join(x for x in (status,note) if x),fragment,'объект' if key else 'не локализовано')
        if ind=='T4':
            if key and status=='reviewed':
                stage5_sets[key]['T4'].add(who)
                sets[key]['T4N'].add(who)
                seen.add((key,'T4N',who,fragment))
            event(key,'T4N',who,eid,'проверено' if key else 'исключено после проверки',locator,note,fragment,
                  'объект' if key else 'не локализовано')

    raw_trace = LC/'04_Трассировка_свидетельств.csv'
    for i,r in enumerate(read_csv(raw_trace),2):
        key = aliases.get(r['ID места'])
        event(key,r['Панель'],r['ID анкеты'],r['ID свидетельства'],
              'кодировано Л2.3',source(raw_trace,i),r['Ячейка S01']+' · '+r['Отображение'],r['Фрагмент названия'])
    context = LC/'05_Контекст_без_ID_места.csv'
    for i,r in enumerate(read_csv(context),2):
        event(None,r['Панель'],r['ID анкеты'],r['ID свидетельства'],'контекст без ID места',source(context,i),
              r['Ячейка S01']+' · '+r['Область'],r['Исходный фрагмент'],'не локализовано')

    # Concrete experience describes a named obstacle, burden or impeded action in the quote.
    # Both the source coding and this second reading are exposed per fragment.
    inconvenience = set('AG22-030 AW25-035 AG28-036 AG28-037 AG33-047 AW33-048 AW41-063 AG54-087 AG54-088 AG61-103 AG68-121 AG68-122 AG68-123'.split())
    l4file = LC/'12_Л4_Свидетельства_AG_AW.csv'
    for i,r in enumerate(read_csv(l4file),2):
        key = aliases.get(r['ID места'])
        accepted = key and r['Привязка'] in ('Нанесено','Нет проверенной геометрии','Район целиком · учтён в таблице')
        ind = {'Прямое избегание':'L4A','Отрицательная оценка или неудобство':'L4E'}.get(r['Смысл ответа'],'L4_context')
        metrics = [ind]
        if r['ID Л4'].removeprefix('L4-') in inconvenience:
            metrics.append('L4I')
        elif ind=='L4E':
            metrics.append('L4N')
        if r['Связь с туризмом']:
            metrics.append('L4T')
        for metric in metrics:
            if accepted and metric!='L4_context':
                sets[key][metric].add(r['ID анкеты'])
                if metric in ('L4A','L4E'):
                    stage5_sets[key][metric].add(r['ID анкеты'])
            event(key,metric,r['ID анкеты'],r['ID Л4'],'учтено' if accepted else 'контекст / вне объектного счёта',
                  source(l4file,i),' | '.join(x for x in (r['Ячейка'],r['Привязка'],r['Причины'],r['Связь с туризмом']) if x),
                  r['Дословный фрагмент'],'объект' if accepted else 'адресат не подтверждён')

    for fn, metric in [('07_Л3_Варианты_ответов.csv','BC'),('08_Л3_Пожелания_и_причины.csv','BP'),
                       ('15_Место_занятие_качество_неудобство.csv','L4P'),('18_Л4_Фрагменты_интервью.csv','Interview')]:
        path = LC/fn
        names = {r['Название'].casefold(): key for key,r in objects.items()}
        for i,r in enumerate(read_csv(path),2):
            if metric=='BC':
                event(None,r['Вопрос'],r['ID анкет'],r['Столбец S01 для выбора'],'общий вопрос опроса',source(path,i),
                      f"{r['Участников']} из {r['Ответили']} ответивших",r['Вариант'],'город / гипотетическая ситуация')
            elif metric=='BP':
                key = aliases.get(r['ID места'])
                if key and raw_place_is_specific(objects[key]['Название']):
                    sets[key][metric].add(r['ID анкеты'])
                event(key,metric,r['ID анкеты'],r['ID свидетельства'],'прямое пожелание',source(path,i),
                      r['Ячейка S01']+' · '+r['Пояснение'],r['Формулировка ответа'],'объект' if key else 'неопределённый объект')
            elif metric=='L4P':
                if r['Вид источника']=='Интервью':
                    continue
                key = names.get(r['Место'].casefold())
                if key and r['Ценимое качество']:
                    sets[key][metric].add(r['ID участника'])
                if r['Ценимое качество'] or r['Названное занятие']:
                    event(key,metric,r['ID участника'],r['ID свидетельства'],'кодировано Л2.3',source(path,i),
                          ' | '.join(x for x in (r['Локатор'],r['Названное занятие'],r['Ценимое качество']) if x),
                          r['Дословный фрагмент'])
            else:
                key = names.get(r['Место / контекст'].casefold())
                if r['Место / контекст']=='Чёрное озеро и подходы':
                    key = 'blacklake'
                event(key,metric,r['ID интервью'],r['ID свидетельства'],'качественное свидетельство',source(path,i),
                      ' · '.join(r[k] for k in ('Абзац','Время','Место / контекст')),r['Дословный фрагмент'],
                      'объект и контекст подхода' if key else 'описательный контекст')

    for fn in ('Т4_Проверенные_примеры.csv','Т4_Финальная_разметка_ассистента.csv','Т4_Сверка_береговых_привязок.csv'):
        path = TOUR/'tables'/fn
        for i,r in enumerate(read_csv(path,','),2):
            raw = r.get('observation_place_id',r.get('object_id'))
            key = aliases.get(raw)
            code = r.get('code','scenic')
            ind = {'scenario':'T4S','positive':'T4P','problem':'T4N'}.get(t4_codes[code])
            who,quote = r['review_id'],r['quote']
            accepted = key and ind and (r.get('status') in ('verified','mapped','no_geometry') or r.get('scope')=='local')
            if accepted and (key,ind,who,quote) not in seen:
                sets[key][ind].add(who)
                seen.add((key,ind,who,quote))
                event(key,ind,who,r.get('evidence_id') or str(r['start']),'проверено на фрагменте',source(path,i),
                      code+' · '+(r.get('decision') or r.get('explanation') or 'контрольная разметка Т4'),quote)

    cols = list(next(iter(objects.values())))
    for key,r in objects.items():
        for ind,col in zip(('O','C','M','L1','AX','AY','BB','L4A','L4E','T4'),cols[3:]):
            if ind in ('L4A','L4E','T4'):
                col = {'L4A':cols[10],'L4E':cols[11],'T4':cols[13]}[ind]
            assert len(stage5_sets[key][ind])==int(r[col] or 0), (key,ind,r[col])
    return sets,events


def quantile(values, q):
    ordered = sorted(v for v in values if v>0)
    return ordered[math.ceil(q*len(ordered))-1] if ordered else None


def raw_place_is_specific(label):
    return 'тип мест' not in label and 'или музейный центр' not in label


def thresholds(data, low, high):
    return {
        key:(quantile([r[key] or 0 for r in data],low),quantile([r[key] or 0 for r in data],high))
        for key in TOUR_FIELDS
    }


def classify(row, limits, eligible):
    positive = [key for key in TOUR_FIELDS if row[key]]
    weak = len(positive)==1 and row[positive[0]] <= limits[positive[0]][0]
    high = [key for key in positive if row[key] >= limits[key][1]]
    local = any(row[k] for k in LOCAL_FIELDS)
    level = 'не обнаружено' if not positive else 'слабая' if weak else 'выраженная' if high else 'наблюдаемая'
    if not eligible:
        return 'E',level,row.get('scope') or 'нет достаточной пространственной определённости'
    if local and positive:
        return ('B' if weak else 'A'),level,('Л1 / Л2 и один источник ниже или на нижнем пороге' if weak else 'Л1 / Л2 и туристские свидетельства выше правила B')
    if high and not local and not weak:
        return 'C',level,'верхний порог по '+', '.join(high)+'; Л1 / Л2 без свидетельств'
    if not positive and row['L1']:
        return 'D',level,'есть Л1; в O, C и M записей по ID не найдено'
    if local and not positive:
        return 'E',level,'есть рекомендации без Л1 и без туристских свидетельств'
    if positive:
        return 'E',level,'туристские свидетельства ниже правила C; Л1 / Л2 без свидетельств'
    return 'E',level,'для типа недостаточно привязанных свидетельств Т1–Т2 и Л1–Л2'


def load_objects():
    path = COMP/'Таблицы/Сопоставление_объектов.csv'
    raw = {r['ID объекта']:r for r in read_csv(path)}
    aliases = identity(raw)
    sets, events = collect(raw,aliases)
    geom = {}
    for suffix in ('point','line','area'):
        geom.update(geom_layer(COMP/'Сопоставление.gpkg','objects_'+suffix,'id'))
    # Prefer a verified original contour to an interior representative point of that same object.
    replacements = {}
    for table in ('m_places_areas','m_places_lines'):
        for f in vec(PM,table).getFeatures():
            key = aliases.get(f['object_id'])
            if key in geom and geom[key].type()==0:
                g = f.geometry()
                if not g.isEmpty() and g.isGeosValid() and g.intersects(geom[key]):
                    replacements[key] = (g,source(PM,f'{table}/{f.id()}'))
    for key,(g,_) in replacements.items():
        geom[key] = g
    return raw, aliases, sets, events, geom, replacements


def hits_for(g, grid, index, fids):
    hits = []
    for fid in index.intersects(g.boundingBox()):
        hex_id = fids[fid]
        cell = grid[hex_id]
        if not cell.intersects(g):
            continue
        if g.type()==0:
            hits.append((hex_id,None))
        else:
            intersection = g.intersection(cell)
            size = intersection.length() if g.type()==1 else intersection.area()
            if size>0.01:
                hits.append((hex_id,round(size,2)))
    return sorted(hits)


def make_matrix(raw, sets, geom, replacements, grid, index, fids, spatial, events):
    descriptions = defaultdict(set)
    for e in events:
        if e['id'] and e['metric']=='Interview':
            descriptions[e['id']].add(e['evidence_id'])
    rows = []
    links = []
    allocated = defaultdict(list)
    kind = ('Точка','Линия','Территория')
    for key, original in raw.items():
        g = geom.get(key)
        row = {'id':key,'name':original['Название'],'unit':kind[g.type()] if g else 'Без проверенной геометрии'}
        row['geometry_source'] = replacements[key][1] if key in replacements else original['Источник геометрии']
        row['geometry_detail'] = ('Контур Т2 пересекает опорную точку С1–С4' if key in replacements
                                  else original['Точность и смысл геометрии'])
        row['source_ids'] = original['Исходные ID']
        row['limitations'] = original['Ограничения']
        row['interview_ids'] = ' '.join(sorted(descriptions[key]))
        row['scope'] = ('административный район целиком; места практик внутри района не уточнены'
                        if 'Административный район целиком' in row['limitations'] else
                        'водоём целиком; берег и участок наблюдения выделяются отдельно'
                        if key in ('volga','kazanka','kaban') else '')
        hits = hits_for(g,grid,index,fids) if g else []
        point = g and g.type()==0
        if point and (len(hits)!=1 or re.search(r'разнесены на \d+ м',row['limitations'])):
            hits = []
            row['geo_status'] = 'нельзя однозначно назначить ячейку'
        else:
            row['geo_status'] = 'проверенная геометрия' if hits else 'пространственная привязка не установлена'
        row['hex_id'] = hits[0][0] if point and hits else None
        row['hex_n'] = len(hits) if hits else None
        for metric in COUNTS:
            n = len(sets[key][metric])
            if n:
                row[metric] = n
            elif metric in TOUR_FIELDS and any(sets[key][k] for k in TOUR_FIELDS):
                row[metric] = 0
            elif metric in LOCAL_FIELDS+('BB','L4A','L4E') and any(sets[key][k] for k in LOCAL_FIELDS+('BB','L4A','L4E')):
                row[metric] = 0
            else:
                row[metric] = None
        row['L1_BB'] = len(sets[key]['L1'] & sets[key]['BB']) if row['L1'] and row['BB'] else None
        row['L4A_BB'] = len(sets[key]['L4A'] & sets[key]['BB']) if row['L4A'] and row['BB'] else None
        row['AY_AX'] = len(sets[key]['AX'] & sets[key]['AY']) if row['AX'] and row['AY'] else None
        for h,size in hits:
            links.append({'id':key,'name':row['name'],'hex_id':h,
                          'relation':'точка в ячейке' if point else 'пространственный контекст',
                          'measure':size,'unit':None if point else ('м' if g.type()==1 else 'м²'),**spatial[h]})
        if row['hex_id']:
            allocated[row['hex_id']].append(key)
        rows.append(row)
    return rows, links, allocated


def classify_series(rows, eligible):
    calibration = [r for r in rows if eligible(r)]
    scenarios = ((0.5,0.75),(0.4,0.67),(0.6,0.85))
    limits = [thresholds(calibration,*s) for s in scenarios]
    for row in rows:
        result = [classify(row,cutoffs,eligible(row)) for cutoffs in limits]
        row['type'],row['tour_level'],row['basis'] = result[0]
        row['type_low'], row['type_high'] = result[1][0], result[2][0]
        row['stable'] = int(len({r[0] for r in result})==1)
    return limits


def cell_matrix(grid, spatial, allocated, objects, sets, t3):
    rows = []
    member_rows = []
    for h in sorted(grid):
        ids = sorted(allocated.get(h,()))
        r = {'hex_id':h,'point_n':len(ids),'object_ids':' '.join(ids)}
        tour_ids, local_ids = set(),set()
        for metric in COUNTS:
            member_ids = {member for key in ids for member in sets[key][metric]}
            # In a cell a zero is defined only within point evidence assigned to the grid.
            r[metric] = len(member_ids)
            if metric in TOUR_FIELDS:
                tour_ids.update(key for key in ids if sets[key][metric])
            if metric in LOCAL_FIELDS:
                local_ids.update(key for key in ids if sets[key][metric])
            for member in sorted(member_ids):
                member_rows.append({'hex_id':h,'metric':metric,'entity_id':member,
                                    'objects':' '.join(key for key in ids if member in sets[key][metric])})
        r['coincidence'] = ('один или несколько общих объектов' if tour_ids&local_ids else
                            'разные объекты в одной ячейке' if tour_ids and local_ids else '')
        if not ids:
            for key in CONTEXT_FIELDS:
                r[key] = None
        r['point_state'] = 'есть привязанные точки' if ids else 'свидетельств на точечном уровне нет'
        r['t3_snapshot'] = t3.get(h)
        rows.append({**r,**spatial[h]})
    return rows, member_rows


def resources(files, rows, geom, links):
    result = []
    by_hex = defaultdict(set)
    for link in links:
        by_hex[link['hex_id']].add(link['id'])
    for table,key,name,category in [
        ('heritage_okn','record','name','category'),('heritage_forming','record','name',None),
        ('heritage_cultural_sites','osm_id','name','kind_name'),
        ('heritage_okn_territories','border_ref','name','border_type'),
        ('heritage_protection_zones','border_ref','name','border_type'),
        ('heritage_historic_settlement',None,None,None),
    ]:
        layer = vec(files['heritage'],table)
        items = {f.id():f for f in layer.getFeatures()}
        index = QgsSpatialIndex(layer.getFeatures())
        point_context = defaultdict(set)
        if layer.fields().indexFromName('hex_id')!=-1:
            for fid,f in items.items():
                for uid in by_hex[f['hex_id']]:
                    if geom[uid].type()==0:
                        point_context[uid].add(fid)
        for r in rows:
            uid = r['id']
            if not r['hex_n']:
                continue
            g = geom[uid]
            for fid in sorted(set(index.intersects(g.boundingBox())) | point_context[uid]):
                f = items[fid]
                overlap = g.intersects(f.geometry())
                if not overlap and fid not in point_context[uid]:
                    continue
                relation = 'в ячейке точки (контекст)'
                if overlap:
                    relation = ('пересечение геометрий' if g.type()==1 or f.geometry().type()!=0
                                else 'точка ресурса в контуре' if g.type()==2 else 'совпадение точек')
                doc = next((f[k] for k in ('legal_doc','document') if k in f.fields().names() and f[k]!=NULL),'')
                result.append({'id':uid,'name':r['name'],'layer':table,'resource_id':f[key] if key else fid,
                               'resource':str(f[name]) if name and f[name]!=NULL else 'Историческое поселение' if not name else '(без названия)',
                               'category':str(f[category]) if category else table,
                               'relation':relation,'document':str(doc),'source':source(SP,f'{table}/{fid}')})
        write(layer,table)
    return result


def t3_layers():
    t3 = {}
    for f in vec(PM,'m_clusters').getFeatures():
        for h in f['hex_ids'].replace('|',' ').replace(',',' ').split():
            t3[h] = str(f['group'])
    assert len(t3)==19, t3
    for tab in ('m_clusters','m_nodes','m_routes'):
        write(vec(PM,tab),'t3_'+tab.removeprefix('m_'))
    nodes_path = TOUR/'Паспорт_Т3/Расчётные_таблицы/Узлы_Т3.csv'
    return t3, {r['object_id']:r for r in read_csv(nodes_path,',') if r['selected']=='1'}


def summaries(objects, cells, links):
    results = []
    for title,data in [('Объекты',objects),('Ячейки с точками', [r for r in cells if r['point_n']])]:
        for key,label in NAMES.items():
            members = [r for r in data if r['type']==key]
            results.append({'level':title,'type':key,'description':label,'total':len(members),
                            'mapped':sum(bool(r.get('hex_n',r.get('point_n'))) for r in members),
                            'stable':sum(r['stable'] for r in members)})
    return results


def save_geometry(objects, geom, cells, grid, links, resources_rows):
    object_schema = [(k,INT if k in COUNTS+('hex_n','stable','L1_BB','L4A_BB','AY_AX') else STR) for k in objects[0]]
    for suffix,typ,index in [('point','MultiPoint',0),('line','MultiLineString',1),('area','MultiPolygon',2)]:
        write_records('k1_'+suffix,typ,[(r,geom[r['id']]) for r in objects if r['id'] in geom and geom[r['id']].type()==index],object_schema)
    spatial_types = {'walk_state':STR,'legal_state':STR,'stop_state':STR,'metro_state':STR,'stop_name':STR,'metro_name':STR}
    keys = {k for _,cols in SPATIAL.values() for k in cols.split()}
    cells_schema = [(k,INT if k in COUNTS+('point_n','stable') else spatial_types.get(k,DOUBLE) if k in keys or k.startswith('from_') else STR)
                    for k in cells[0]]
    write_records('k1_hex','MultiPolygon',[(r,grid[r['hex_id']]) for r in cells],cells_schema)
    verification = geom_layer(DB,'k1_hex','hex_id')
    assert verification.keys()==grid.keys()
    assert all(g.asWkb()==verification[h].asWkb() for h,g in grid.items())
    for name,data,cols in [('k1_registry',objects,object_schema),('k1_object_hex',links,[(k,DOUBLE if k=='measure' else dict(cells_schema).get(k,STR)) for k in links[0]]),
                           ('k1_resources',resources_rows,[(k,STR) for k in resources_rows[0]])]:
        write_records(name,'None',[(r,None) for r in data],cols)


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    app=QgsApplication([],False)
    app.initQgis()
    assert not DB.exists(), 'Use a clean result directory.'
    TEMP.mkdir(parents=True,exist_ok=True)
    TABLE.mkdir(parents=True,exist_ok=True)
    files, grid, index, fids, spatial = setup_spatial()
    raw,aliases,sets,events,geom,replacements = load_objects()
    objects,links,allocated = make_matrix(raw,sets,geom,replacements,grid,index,fids,spatial,events)
    t3, nodes = t3_layers()
    for r in objects:
        node = nodes.get(r['id'])
        r['t3_snapshot'] = ('Опорный узел Т3, исходная версия' if node else None)
    cells, members = cell_matrix(grid,spatial,allocated,objects,sets,t3)
    object_limits = classify_series(objects,lambda r:bool(r['hex_n']) and not r['scope'])
    cell_limits = classify_series(cells,lambda r:bool(r['point_n']))
    res = resources(files,objects,geom,links)
    save_geometry(objects,geom,cells,grid,links,res)
    intersections = read_csv(COMP/'Таблицы/Пересечения_анкет.csv')
    assert not any(r['Сверка'] and r['Сверка']!='Сходится' for r in intersections)
    t1order = sql(PT,'SELECT * FROM f3_offer_order')
    t1 = sql(PT,"SELECT * FROM program_position WHERE period='актуальный снимок'")
    versions = {r['version_id'] for r in t1}
    t1order = [r for r in t1order if r['version_id'] in versions]
    assert len({r['program_id'] for r in t1 if r['kind']=='официальное'})==33
    assert len({r['program_id'] for r in t1 if r['kind']=='коммерческое'})==11
    for name,data in [('Объекты',objects),('Гексагоны',cells),('Объекты_и_ячейки',links),
                      ('Ресурсы_и_охранные_контуры',res),('Свидетельства',events),('ID_по_ячейкам',members),
                      ('Сверка_Л2.4',intersections),('Т1_Позиции',t1),('Т1_Порядок_позиций',t1order),
                      ('Т3_Узлы_справочно',list(nodes.values())),('Типы',summaries(objects,cells,links))]:
        csv_out(name,data)
    meta = {
        'limits':{'objects':object_limits,'cells':cell_limits},
        'geometry_replacements':list(replacements),
        't1_order':len(t1order),'events':len(events),
        'intersections_checked':sum(r['Сверка']=='Сходится' for r in intersections),
        'source_comp':str(COMP),'source_tour':str(TOUR),'source_local':str(LOCAL),'source_spatial':str(SP),
        'source_intersections':str(INTER),
    }
    (TEMP/'k1_meta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(meta,ensure_ascii=False))
    QgsProject.instance().clear()


if __name__=='__main__':
    main()
