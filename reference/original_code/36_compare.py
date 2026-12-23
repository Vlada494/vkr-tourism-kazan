"""Build the object comparison from the published Stage 1–4 sources (QGIS Python)."""
import csv
import json
import os
import re
import sqlite3
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from osgeo import gdal
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsGeometry,
    QgsProject, QgsSpatialIndex, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant

OUT = Path(sys.argv[1]).resolve()
ROOT = Path(sys.argv[2]).resolve()
WORK = Path(sys.argv[3]).resolve()
DATE = ROOT/'2026-11-11'
LOCAL = DATE/'files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3'
TOUR = DATE/'python-570-3-html-json-570/outputs/NIR-3-T1-T4'
SP = ROOT/'2026-11-12/3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
INTER = LOCAL.parent/'NIR3_LOCAL_STAGE2_4/Л2.4_Свод_и_пересечения.xlsx'
P = TOUR/'gis/tourism_series.gpkg'
M = TOUR/'gis/mentions_m.gpkg'
CORR = TOUR/'gis/t2_corrections.gpkg'
L2 = LOCAL/'01_QGIS/local_l22.gpkg'
L4 = LOCAL/'01_QGIS/local_l23.gpkg'
LC = LOCAL/'03_Таблицы'
CORR_CSV = TOUR/'tables/Т2_Свидетельства_поправок.csv'
T4_CSV = TOUR/'tables/Т4_Проверка_привязок_на_карте_проблем.csv'
T4G = TOUR/'gis/t4_theme_v2.gpkg'
GPKG = OUT/'Сопоставление.gpkg'
TERMINOLOGY = 'Восприятие мест скопления туристов жителями'
TABLES = OUT/'Таблицы'
CRS = QgsCoordinateReferenceSystem('EPSG:32639')
gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')

def read_csv(path, delimiter=';'):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))

def read_sql(path, query):
    with sqlite3.connect(path.as_uri()+'?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(query)]

def write_csv(name, rows):
    if not rows:
        raise ValueError(name)
    with (TABLES/(name+'.csv')).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0].keys(), delimiter=';')
        writer.writeheader()
        writer.writerows(rows)

def vec(path, table):
    layer = QgsVectorLayer(f'{path}|layername={table}', table, 'ogr')
    assert layer.isValid(), (path, table)
    return layer

def refs(*values):
    return ' | '.join(str(v) for v in values if v)

def clean(text):
    return re.sub(r'турист[ск]*\w*\s+многолюдн\w*', TERMINOLOGY, str(text or ''), flags=re.I)

def new_row(key, name):
    return dict(id=key, name=name, geom=None, geometry_source='', geo_quality='', fields=defaultdict(set),
                local_ids=set(), source_ids=defaultdict(set), limitations=set(), crosswalk=set())

def assign_geometry(row, geom, origin, quality, priority):
    if geom.isNull() or geom.isEmpty():
        return
    if row['geom'] is None or priority > row['priority']:
        row.update(geom=QgsGeometry(geom), geometry_source=origin, geo_quality=quality, priority=priority)

def kind(g):
    return {0:'Точка', 1:'Линия', 2:'Территория'}[int(g.type())] if g is not None else 'Без проверенной геометрии'

def relative_source(path, locator=''):
    return path.as_uri() + ('#'+str(locator) if locator else '')

def geometry_rows(path, layer_names):
    for layer_name in layer_names:
        layer = vec(path, layer_name)
        for f in layer.getFeatures():
            yield layer_name, f

def write_layer(name, geometry_type, rows, fields, project, geom_key='geom'):
    layer = QgsVectorLayer(geometry_type+'?crs=EPSG:32639', name, 'memory')
    provider = layer.dataProvider()
    provider.addAttributes([QgsField(n, dtype) for n, dtype in fields])
    layer.updateFields()
    features = []
    for row in rows:
        feature = QgsFeature(layer.fields())
        g = QgsGeometry(row[geom_key])
        g.convertToMultiType()
        feature.setGeometry(g)
        feature.setAttributes([row.get(n) for n, _ in fields])
        features.append(feature)
    assert provider.addFeatures(features)[0], name
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = 'GPKG'
    options.layerName = name
    if GPKG.exists():
        options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    outcome = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(GPKG), project.transformContext(), options)
    assert outcome[0] == QgsVectorFileWriter.NoError, outcome

def source_project():
    with zipfile.ZipFile(SP) as z:
        name = next(n for n in z.namelist() if n.endswith('.qgz'))
        z.extract(name, WORK)
    project = QgsProject.instance()
    assert project.read(str(WORK/name))
    broken = [l.name() for l in project.mapLayers().values() if not l.isValid()]
    assert not broken, broken
    return project

def attachment(project, suffix):
    return next(Path(l.source().split('|')[0]) for l in project.mapLayers().values()
                if l.source().split('|')[0].endswith(suffix))

def build():
    project = source_project()
    # Aliases reviewed against names and existing source geometries. IDs refer to the same named entity.
    aliases = {
        'L1_dd47752dfe56':'kaban_bank', 'L1_868484cf08b8':'ekiyat',
        'L1_d395caa4c9f7':'chakchak', 'L1_e8bf93171e55':'tatderevnya',
        'L1_8004899949a1':'zoo', 'L1_b7332cc7a450':'library',
        'L1_2a39c159a0a2':'metro_kozya', 'QA_79e5fc86d3e2':'itpark',
        'L1_7bf5069d6e6a':'chistopol', 'L1_7f478625abab':'salt',
        'L1_75a2e5ae9018':'osm_ccda94a36fc291',
        'KZN_OFF_641b987b9feb':'chakchak', 'KZN_OFF_44c8ba7f60c1':'tatderevnya',
        'KZN_OFF_ff1fbe1f8ee1':'itpark', 'metro_kreml':'station_metro_kreml',
        'KZN_OFF_246ed889b4cf':'tukay_museum',
        'KZN_OFF_626b0fe389a0':'mosque_zakaban',
        'KZN_COM_b1eb2b2bfdae':'kaban',
        'L1_355e11f41367':'azino', 'L1_518cafeb552f':'white_flowers',
        'L1_757ef9d320b6':'vakhitovsky', 'L1_27452b15c105':'gorki_area',
        'QA_30e08dc16834':'lenin_museum', 'L1_17e87ef3d4f4':'novosav',
        'L1_87029d1f177a':'lebyazhye', 'QA_1d947f8ae22b':'osm_a7b65e661967cc',
        'L1_eae2c3d40e60':'prospect_street','L1_aa29e8297330':'mega',
        'kazanmall':'kazan_mall','L1_948fee6e14fc':'osm_b7fc44f3284e4d',
        'L1_d1b2198d488c':'osm_f14f63935fc92f','L1_1ebd6fe08ee9':'osm_c5688f10ee0b4b',
        'L1_3d70b1ca0880':'osm_f57a9135b2628e','L1_b14d310e5671':'osm_717c4506566167',
        'QA_c05d3f9a5709':'osm_6134457a7accc5','QA_96e6a665e81d':'university_street',
        'KZN_OFF_b4c450f025cc':'lovers_arch', 'KZN_OFF_28e062c95caf':'basket',
        'KZN_OFF_6ee3e9c6e4bb':'burnaev','KZN_OFF_f994f65fa682':'galeev',
        'KZN_OFF_83f1ba67179e':'blue_mosque','KZN_OFF_94021c998e3f':'palace_water',
        'KZN_OFF_c098847b8302':'martial','KZN_OFF_0d7ca055fd9c':'elmai',
        'KZN_OFF_caa616caf72d':'ushkova','kazan_circus':'circus',
        'KZN_OFF_042c7ea847ed':'city_panorama','KZN_OFF_14805c4c3640':'museum_nasyri',
        'KZN_OFF_e83465e38cb2':'lobachevsky','KZN_OFF_db0a8bd10635':'nikolsky',
        'KZN_OFF_224d077d05b6':'mon_vakhitov','KZN_OFF_690c491ee515':'mon_lobachevsky',
        'kazanmillennium':'park_millennium','KZN_OFF_b858dc026135':'osm_75c95181462f5f',
        'akbars':'arena','KZN_OFF_5cae18fc87b7':'sultanov','KZN_COM_4923a4903e0c':'yunus_square',
    }
    objects = {}
    evidence = []
    geom_check = defaultdict(dict)
    def obj(source, raw, name):
        key = aliases.get(raw, raw)
        row = objects.setdefault(key, new_row(key, name))
        row['source_ids'][source].add(raw)
        if raw != key:
            row['crosswalk'].add(f'{source} {raw} → {key}')
        return row

    def event(row, indicator, witness, evidence_id, locator, status, note='', link='', excerpt=''):
        evidence.append({'ID объекта':row['id'] if row else '', 'Показатель':indicator,
                         'ID участника / отзыва / программы':witness, 'ID свидетельства':evidence_id,
                         'Статус':clean(status), 'Локатор':locator, 'Ссылка':link,
                         'Причина / решение':clean(note), 'Фрагмент':clean(excerpt)})

    corrections = json.loads((TOUR/'tables/Т2_Поправки.json').read_text(encoding='utf-8-sig'))
    corrected = {r['object_id']:r for r in corrections['objects']}
    excluded = {r['object_id'] for r in corrections['excluded']}
    catalog = {r['object_id']:r for r in read_sql(M,'SELECT * FROM m_catalog') if r['object_id'] not in excluded}
    for key, r in corrected.items():
        if key not in catalog:
            catalog[key] = {'object_id':key, 'object':r['name'], 'geo_type':'точка', 'precision':'уточнено'}
    m_pairs = defaultdict(set)
    for r in read_sql(M, 'SELECT fid, review_id, object_id FROM m_pair_index'):
        if r['object_id'] in catalog:
            m_pairs[r['object_id']].add(r['review_id'])
    for r in read_csv(CORR_CSV, ','):
        if r['action'].startswith('добавлена'):
            m_pairs[r['object_id']].add(r['review_id'])
    for key, r in catalog.items():
        expected = corrected[key]['M'] if key in corrected else r['M']
        assert len(m_pairs[key]) == expected, (key, expected, len(m_pairs[key]))
        if expected:
            row = obj('Т2', key, r['object'])
            row['fields']['T2'].update(m_pairs[key])
            if 'условная точка' in r['precision'] or key in {'st_slaboda', 'tukay_square', 'itpark'}:
                row['limitations'].add('Условная точка Т2. Для карты требуется независимая геометрия объекта')
    for table,f in geometry_rows(M,['m_places_points','m_places_lines','m_places_areas']):
        key=f['object_id']
        if key not in catalog or not m_pairs[key]:
            continue
        row = objects[aliases.get(key,key)]
        if f.geometry().type() == 0 and ('условная точка' in catalog[key]['precision'] or key in {'st_slaboda','tukay_square','itpark'}):
            continue
        assign_geometry(row,f.geometry(),relative_source(M,f'{table}/{f.id()}'),f['precision'],20)
        geom_check[row['id']]['Т2'] = f.geometry()
    for table, f in geometry_rows(CORR,['t2_corrected_objects']):
        key=f['object_id']
        assign_geometry(objects[key],f.geometry(),relative_source(CORR,f'{table}/{f.id()}'),'Т2 · проверенная поправка',25)

    t1 = read_sql(P, "SELECT * FROM program_position WHERE period='актуальный снимок'")
    accepted_t1 = set()
    for r in t1:
        raw = r['place_id']
        status = r['status']
        ind = 'T1O' if r['kind']=='официальное' else 'T1C'
        if not raw or status in {'неоднозначно','вне территории'} or r['role_in_program']=='состав не установлен':
            event(None,ind,r['program_id'],r['stop_id'],relative_source(P,f"program_position/{r['fid']}"),
                  status,r['role_in_program'],r['source_url'],r['original_name'])
            continue
        row = obj('Т1',raw,r['canonical_name'] or r['original_name'])
        accepted_t1.add(raw)
        row['fields'][ind].add(r['program_id'])
        event(row,ind,r['program_id'],r['stop_id'],relative_source(P,f"program_position/{r['fid']}"),
              status,r['role_in_program'],r['source_url'],r['original_name'])
    for table,f in geometry_rows(P,['places_points','places_lines','places_areas','qa_verified_points','qa_verified_areas']):
        raw = f['place_id']
        if raw in accepted_t1:
            row = objects[aliases.get(raw,raw)]
            if raw in {'st_slaboda','blue_lakes'} and f.geometry().type() == 0:
                continue
            assign_geometry(row,f.geometry(),relative_source(P,f'{table}/{f.id()}'),'Т1 · геометрия справочника',10)
            geom_check[row['id']]['Т1'] = f.geometry()

    valpath = LC/'01_Значения.csv'
    l4path = LC/'12_Л4_Свидетельства_AG_AW.csv'
    local_values = read_csv(valpath)
    l4_evidence = read_csv(l4path)
    mapped = defaultdict(set)
    for i,r in enumerate(local_values,2):
        raw = r['ID места']
        ind = r['Панель']
        row = obj('Л1–Л3',raw,r['Название']) if raw else None
        if row:
            row['name'] = r['Название']
            row['local_ids'].add(raw)
            ids = set(r['ID анкет'].split())
            assert len(ids) == int(r['Участники'])
            row['fields'][ind].update(ids)
            if r['Отображение Л2.2']=='Показано':
                mapped[row['id']].add(ind)
            else:
                row['limitations'].add(f"{ind} · {r['Отображение Л2.2']}")
        event(row,ind,r['ID анкет'],r['ID свидетельств'],relative_source(valpath,i),
              r['Отображение Л2.2'],r['Причина исключения'],r['Источники геометрии'],r['Название'])
    for table, f in geometry_rows(L2,['local_point','local_line','local_area']):
        raw = f['place_id']
        row = objects[aliases.get(raw,raw)]
        assign_geometry(row,f.geometry(),relative_source(L2,f'{table}/{f.id()}'),f['geo_note'],40)
        geom_check[row['id']]['Л1–Л3'] = f.geometry()

    for i,r in enumerate(l4_evidence,2):
        raw=r['ID места']
        reason=r['Смысл ответа']
        ind = {'Прямое избегание':'L4A','Отрицательная оценка или неудобство':'L4E'}.get(reason,'L4K')
        status=r['Привязка']
        row = obj('Л4',raw,r['Место']) if raw and ind!='L4K' else None
        if row:
            row['local_ids'].add(raw)
            if status in {'Нанесено','Нет проверенной геометрии','Район целиком · учтён в таблице'}:
                row['fields'][ind].add(r['ID анкеты'])
                if r['Причины']:
                    row['fields']['Причины'].add(f"{r['Ячейка']} · {r['Причины']}")
                if r['Связь с туризмом']:
                    row['fields']['L4T'].add(r['ID анкеты'])
                if status=='Нанесено':
                    mapped[row['id']].add(ind)
                    row['fields']['mapped_'+ind].add(r['ID анкеты'])
            else:
                row['limitations'].add(f'Л4 · {status}')
        event(row,ind,r['ID анкеты'],r['ID Л4'],relative_source(l4path,i),status,
              refs(reason,r['Причины'],r['Связь с туризмом']),r['Анкета S01'],r['Дословный фрагмент'])
    for table,f in geometry_rows(L4,['local_point','local_line','local_area']):
        raw = f['place_id']
        row = objects[aliases.get(raw,raw)]
        assign_geometry(row,f.geometry(),relative_source(L4,f'{table}/{f.id()}'),f['precision'],35)
        geom_check[row['id']]['Л4'] = f.geometry()
    contextpath=LC/'05_Контекст_без_ID_места.csv'
    for i,r in enumerate(read_csv(contextpath),2):
        event(None,r['Панель'],r['ID анкеты'],r['ID свидетельства'],relative_source(contextpath,i),
              'Нет ID места',r['Примечание'],r['Ячейка S01'],r['Исходный фрагмент'])

    for district in read_csv(LC/'19_Л1_Л2_Упоминания_районов.csv'):
        raw=district['ID места']
        row=objects[aliases.get(raw,raw)]
        row['district']=True
        row['limitations'].add('Административный район целиком. Показатели приведены в таблице')

    reviewed = []
    for i,r in enumerate(read_csv(T4_CSV,','),2):
        if r['status']=='reviewed':
            row = obj('Т4',r['object_id'],r['object'])
            row['fields']['T4'].add(r['review_id'])
            row['fields']['Темы Т4'].add(r['code'])
            reviewed.append(r)
        else:
            row = None
        event(row,'T4',r['review_id'],r['evidence_id'],relative_source(T4_CSV,i),r['status'],r['decision'],'',r['quote'])
    reviewed_ids={r['object_id'] for r in reviewed}
    for table,f in geometry_rows(T4G,['t4_points','t4_lines','t4_areas']):
        raw = f['object_id']
        if raw in reviewed_ids and f['group']=='problem':
            assign_geometry(objects[aliases.get(raw,raw)],f.geometry(),relative_source(T4G,f'{table}/{f.id()}'),
                            'Т4 · геометрия объектного свидетельства',15)

    for r in read_sql(M, 'SELECT fid,review_id,object_id,context FROM m_pair_index'):
        key = r['object_id']
        if key in catalog:
            event(objects[aliases.get(key,key)],'T2',r['review_id'],r['fid'],relative_source(M,f"m_pair_index/{r['fid']}"),'Учтено',r['context'])
    for i,r in enumerate(read_csv(CORR_CSV,','),2):
        row=objects.get(aliases.get(r['object_id'],r['object_id']))
        event(row,'T2',r['review_id'],f"поправка/{i}",relative_source(CORR_CSV,i),r['action'],'',r['url'],r['quote'])

    # The same name can have point and contour representations. Distance is a check, never a join key.
    for key, checked in geom_check.items():
        row = objects[key]
        if len(checked)>1:
            tests=[]
            for label,g in checked.items():
                distance=g.distance(row['geom'])
                tests.append(f'{label} {max(0,distance):.0f} м')
                if distance>250:
                    row['limitations'].add(f'{label} · геометрии разнесены на {distance:.0f} м')
            row['geometry_check']=refs(*tests)

    boundary=next(vec(L2,'kazan_boundary').getFeatures()).geometry()
    for row in objects.values():
        if row['geom'] is not None and not boundary.intersects(row['geom']):
            row['limitations'].add('Геометрия вне рабочего контура Казани')
            row['geom']=None
        if row['geom'] is not None and not row['geom'].isGeosValid():
            row['geom']=row['geom'].makeValid()

    objects={key:row for key,row in objects.items() if any(row['fields'].values())}
    return project, objects, evidence, mapped

if __name__=='__main__':
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    app=QgsApplication([],False)
    app.initQgis()
    TABLES.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    project,objects,evidence,mapped=build()
    from compare_outputs import deliver
    deliver(sys.modules[__name__],project,objects,evidence,mapped)
