"""Export the comparison, with separate object, witness and hexagon tables."""
from collections import Counter
import json

from openpyxl import load_workbook
from qgis.core import QgsFeature, QgsGeometry, QgsSpatialIndex, QgsWkbTypes
from qgis.PyQt.QtCore import QVariant

INDICATORS = ['T1O','T1C','T2','L1','AX','AY','BB','L4A','L4E','L4T','T4']
LABELS = ['Т1 · официальные маршруты','Т1 · коммерческие экскурсии','Т2 · уникальные отзывы',
          'Л1 · повседневное использование','Л2 · AX · первое знакомство','Л2 · AY · повторное знакомство',
          'Восприятие мест скопления туристов жителями', 'Л4 · прямое избегание',
          'Л4 · неудобство или отрицательная оценка','Л4 · прямая связь с туризмом','Т4 · проверенные отзывы о проблемах']
SPATIAL = {
    'heritage': ('kazan_heritage_250m.gpkg','heritage_hex_250',
                 'n_okn n_federal n_regional n_local n_forming n_culture n_museum n_theatre n_gallery n_arts historic_pct territories_pct zones_pct'),
    'walk': ('kazan_walk_250m.gpkg','walk_hex_250','has_anchor reach_5 reach_10 reach_15'),
    'transport': ('kazan_transport_250m.gpkg','transport_hex_250',
                  'walk_stop_min walk_metro_min stop_name metro_name routes_10_n net_anchor stop_state metro_state'),
    'service': ('kazan_service_250m.gpkg','service_hex_250',
                'n_food n_toilet n_wc_open n_wc_unknown n_wc_limited n_rest_pts rest_area_pct n_categories'),
    'barriers': ('kazan_barriers_250m.gpkg','barrier_hex_250',
                 'water_pct steps_m major_m rail_m fence_m waterway_m steps_n cross_n rail_cross_n gate_n bridge_n tunnel_n cross_line_n'),
}

def source_members(row, fields):
    return any(row['fields'][key] for key in fields)

def prepare_spatial(c, project, objects, mapped):
    grid = c.vec(c.L2,'hex_reference')
    by_fid = {f.id(): (f['hex_id'],f.geometry()) for f in grid.getFeatures()}
    index = QgsSpatialIndex(grid.getFeatures())
    values = {}
    spatial_keys = []
    source_hex_sets = {}
    for block,(suffix,table,columns) in SPATIAL.items():
        keys = columns.split()
        rows = c.read_sql(c.attachment(project,suffix),f'SELECT hex_id,{",".join(keys)} FROM {table}')
        values[block] = {r.pop('hex_id'):r for r in rows}
        spatial_keys.extend(keys)
        source_hex_sets[block] = set(values[block])
    grid_keys={v[0] for v in by_fid.values()}
    assert all(keys == grid_keys for keys in source_hex_sets.values())
    assert set(r['hex_id'] for r in c.read_sql(c.P,'SELECT hex_id FROM hex_reference')) == grid_keys
    for block,(suffix,table,_) in SPATIAL.items():
        reference=c.vec(c.attachment(project,suffix),table)
        reference_bounds={f['hex_id']:f.geometry().boundingBox() for f in reference.getFeatures()}
        assert all(reference_bounds[h]==g.boundingBox() for h,g in by_fid.values()),block

    origin_values = {}
    suffix='kazan_walk_250m.gpkg'
    for r in c.read_sql(c.attachment(project,suffix),'SELECT hex_id,origin_id,walk_min FROM walk_origin_hex'):
        origin_values.setdefault(r['hex_id'],{})[r['origin_id']]=r['walk_min']
    coverage = []
    cell_layers = {}
    origin_fields=['spass_tower','chasha','ekiyat','tukay_square']
    selected=[]
    for key, row in objects.items():
        if row.get('district') or not row['geom'] or not mapped[key] or not source_members(row, ['T1O','T1C','T2','T4']):
            continue
        g=row['geom']
        hits=[]
        for fid in index.intersects(g.boundingBox()):
            hex_id,cell=by_fid[fid]
            if g.type()==0 and g.intersects(cell):
                hits.append((hex_id,cell,None,'Точка в ячейке'))
            if g.type()!=0 and g.intersects(cell):
                hit=g.intersection(cell)
                measure=hit.length() if g.type()==1 else hit.area()
                if measure>0.01:
                    hits.append((hex_id,cell,round(measure,2),'м' if g.type()==1 else 'м²'))
        row['cell_count']=len(hits)
        if g.type()==0 and len(hits)!=1:
            row['limitations'].add('Точка на стыке или вне сетки. Значения ячейки не назначены')
            continue
        if not hits:
            row['limitations'].add('Объект не пересекает расчётную сетку')
            continue
        selected.append(row)
        for hex_id,cell,measure,unit in sorted(hits,key=lambda item:item[0]):
            indicators={col:val for group in values.values() for col,val in group[hex_id].items()}
            if indicators['has_anchor'] in (None,0):
                for k in ['reach_5','reach_10','reach_15']:
                    indicators[k]=None
            origin={f'walk_from_{k}_min':origin_values.get(hex_id,{}).get(k) for k in origin_fields}
            coverage.append({'ID объекта':key,'Объект':row['name'],'Геометрия':c.kind(g),'hex_id':hex_id,
                             'Пересечение':measure,'Единица / правило':unit,**indicators,**origin})
            if hex_id not in cell_layers:
                cell_layers[hex_id]={'geom':cell,'hex_id':hex_id,**indicators,**origin}
    for block,(suffix,table,_) in SPATIAL.items():
        for cell in cell_layers.values():
            cell[f'src_{block}']=f'{suffix} / {table} / {cell["hex_id"]}'
    cell_fields=[('hex_id',QVariant.String)]
    for col in spatial_keys+['walk_from_'+k+'_min' for k in origin_fields]:
        dt=QVariant.String if col.endswith(('_name','_state')) else QVariant.Double
        cell_fields.append((col,dt))
    cell_fields.extend((f'src_{b}',QVariant.String) for b in SPATIAL)
    c.write_layer('spatial_cells','MultiPolygon',cell_layers.values(),cell_fields,project)
    c.write_csv('Пространственные_характеристики_по_ячейкам',coverage)
    return selected,cell_layers

def local_intersections(c,objects):
    book=load_workbook(c.INTER,read_only=True,data_only=True)
    indices={r['name'].casefold():r['id'] for r in objects.values() if r['local_ids']}
    place_sheet=list(book['Места'].values)
    for v in place_sheet[4:]:
        if len(v)<10 or not v[9]:
            continue
        for r in objects.values():
            if v[9] in r['local_ids']:
                indices[v[0].casefold()]=r['id']
    results=[]
    tests=[]
    translations={'Л1':'L1','Л2 · AX':'AX','Л2 · AY':'AY','Л3 · BB':'BB',
                  'Л4 · избегание':'L4A','Л4 · отрицательная оценка':'L4E'}
    for i,v in enumerate(list(book['Пересечения'].values)[4:],5):
        if not v[0] or not isinstance(v[2],int):
            continue
        key=indices.get(v[0].casefold())
        reason=None
        pair=[translations.get(s) for s in v[1].split(' + ')]
        if key and len(pair)==2 and all(pair):
            calc=len(objects[key]['fields'][pair[0]] & objects[key]['fields'][pair[1]])
            reason='Сходится' if calc==v[2] else f'В своде С1–С4 {calc}. Различается охват кодированных ответов'
            tests.append(reason)
        results.append({'ID объекта':key,'Место':v[0],'Сочетание':v[1],'Участников в пересечении':v[2],
                        'ID анкет':v[3],'Ячейки S01':v[5],
                        'Источник':c.relative_source(c.INTER,f'Пересечения!A{i}'),'Сверка':reason})
    book.close()
    c.write_csv('Пересечения_анкет',results)
    return results,Counter(tests)

def deliver(c, project, objects, evidence, mapped):
    selected, cells = prepare_spatial(c,project,objects,mapped)
    spatial_ids={r['id'] for r in selected}
    rows=[]
    map_rows=[]
    for key, row in objects.items():
        g=row['geom']
        f=row['fields']
        geo=g is not None and not g.isNull() and not g.isEmpty()
        tour=source_members(row,['T1O','T1C','T2'])
        local=source_members(row,['L1','AX','AY','BB','L4A','L4E'])
        offer = ('Оба' if f['T1O'] and f['T1C'] else 'Официальные' if f['T1O']
                 else 'Коммерческие' if f['T1C'] else 'Только отзывы' if f['T2'] else 'Без записи Т1/Т2')
        s1_class = ('Оба блока' if tour and f['L1'] else 'Туристский' if tour else 'Локальный')
        s3_class = ('Есть Т1/Т2' if tour else 'Без записи Т1/Т2')
        local_flags={ind: int(ind in mapped[key] and geo and not row.get('district')) for ind in ['L1','AX','AY','BB','L4A','L4E']}
        # Coverage for the relevant source, not a statement about visits or behavior in the city.
        counts = {}
        for ind in INDICATORS:
            counts[ind]=len(f[ind])
            if (ind in {'T1O','T1C','T2','T4'} and not tour and not f[ind]) or (ind not in {'T1O','T1C','T2','T4'} and not local and not f[ind]):
                counts[ind]=None
        layers={**row,**{k.lower():len(f['mapped_'+k] if k in {'L4A','L4E'} else f[k]) for k in INDICATORS},
                **{'m_'+k.lower():v for k,v in local_flags.items()},
                'tour':int(tour and geo and not row.get('district')), 's4':int(key in spatial_ids), 's1_class':s1_class,
                'offer':offer,'s3_class':s3_class,'kind':c.kind(g),'geo_q':c.clean(row['geo_quality']),
                'geo_ref':row['geometry_source']}
        if geo:
            map_rows.append(layers)
        result={'ID объекта':key,'Название':row['name'],'Тип геометрии':c.kind(g)}
        result.update({label:counts[ind] for ind,label in zip(INDICATORS,LABELS)})
        result.update({
            'Явные причины Л4':c.refs(*sorted(f['Причины'])),
            'Коды проверенных свидетельств Т4':c.refs(*sorted(f['Темы Т4'])),
            'С1 · Т1/Т2':layers['tour'], 'С1 · Л1':local_flags['L1'],
            'С2 · AX':local_flags['AX'],'С2 · AY':local_flags['AY'],
            'С3 · Л3':local_flags['BB'],'С3 · Л4 избегание':local_flags['L4A'],
            'С3 · Л4 неудобства':local_flags['L4E'],'С3 · Т4':int(geo and bool(f['T4'])),
            'С4 · отобран':int(key in spatial_ids),'Ячеек С4':row.get('cell_count'),
            'Точность и смысл геометрии':c.clean(row['geo_quality']),
            'Сверка геометрий с выбранной':row.get('geometry_check',''),
            'Ограничения':c.clean(c.refs(*sorted(row['limitations']))),
            'Переход между ID':c.refs(*sorted(row['crosswalk'])),
            'Исходные ID':c.refs(*(f'{src} {", ".join(sorted(ids))}' for src,ids in sorted(row['source_ids'].items()))),
            'Источник геометрии':row['geometry_source'],
        })
        rows.append(result)
    rows.sort(key=lambda r:(-r['С4 · отобран'],r['Название'].casefold()))
    c.write_csv('Сопоставление_объектов',rows)
    c.write_csv('Трассировка_свидетельств',evidence)

    ints=[k.lower() for k in INDICATORS]+['m_l1','m_ax','m_ay','m_bb','m_l4a','m_l4e','tour','s4']
    strings=['id','name','kind','offer','s1_class','s3_class','geo_q','geo_ref']
    fields=[(k,QVariant.Int) for k in ints]+[(k,QVariant.String) for k in strings]
    for idx,geom_type,layer in [(0,'MultiPoint','objects_point'),(1,'MultiLineString','objects_line'),(2,'MultiPolygon','objects_area')]:
        c.write_layer(layer,geom_type,[r for r in map_rows if r['geom'].type()==idx],fields,project)

    intersections,intersection_checks=local_intersections(c,objects)
    charts = [
        ('С1','T1O T1C T2 L1','T1O T1C T2','L1',['С1 · Т1/Т2','С1 · Л1']),
        ('С2','T1O T1C T2 AX AY','T1O T1C T2','AX AY',['С2 · AX','С2 · AY']),
        ('С3','T1O T1C T2 BB L4A L4E T4','T1O T1C T2 T4','BB L4A L4E',['С3 · Л3','С3 · Л4 избегание','С3 · Л4 неудобства','С3 · Т4']),
        ('С4','T1O T1C T2 T4 L1 AX AY BB L4A L4E','T1O T1C T2 T4','L1 AX AY BB L4A L4E',['С4 · отобран']),
    ]
    excluded=[]
    checks=[]
    excluded_counts=[]
    for chart,inds,tour_inds,local_inds,map_fields in charts:
        ti,li=tour_inds.split(),local_inds.split()
        tour_ids={k for k,r in objects.items() if source_members(r,ti)}
        local_ids={k for k,r in objects.items() if source_members(r,li)}
        interest=set(tour_ids) if chart=='С1' else set()
        if chart=='С4':
            interest=tour_ids & local_ids
        else:
            interest|=local_ids
            if chart=='С3':
                interest|={k for k,r in objects.items() if r['fields']['T4']}
        displayed={r['ID объекта'] for r in rows if any(r[k] for k in map_fields)}
        index={r['ID объекта']:r for r in rows}
        outside=0
        counts=Counter()
        for e in evidence:
            if e['Показатель'] not in inds.split():
                continue
            key=e['ID объекта']
            ind=e['Показатель']
            if chart=='С4':
                accepted=key in spatial_ids and (ind in ti or (ind in mapped[key] and e['Статус'] in {'Нанесено','Показано'}))
            elif ind in {'T1O','T1C','T2'}:
                accepted=key in displayed and not (chart=='С1' and not index[key]['С1 · Т1/Т2'])
            elif ind=='T4':
                accepted=key in displayed and e['Статус']=='reviewed'
            elif ind in {'L4A','L4E'}:
                accepted=key in displayed and e['Статус']=='Нанесено'
            else:
                accepted=key in displayed and e['Статус']=='Показано'
            if not accepted:
                outside+=1
                counts[ind]+=max(1,len(str(e['ID свидетельства']).split()))
                excluded.append({'Карта':chart,**{k:e[k] for k in list(e)[:7]}})
        for ind,n in sorted(counts.items()):
            excluded_counts.append({'Карта':chart,'Показатель':ind,'Свидетельств вне карты':n,
                                    'Единица':'Позиция программы' if ind.startswith('T1') else
                                    'Пара отзыв–объект / запись поправки' if ind=='T2' else 'ID кодированного свидетельства'})
        checks.append({'Карта':chart,'Показатели':inds,'Объектов в отборе':len(interest),
                       'Совпадение туристского и локального блоков по ID':len(tour_ids & local_ids),
                       'Локальных объектов без соответствия туристскому блоку':len(local_ids-tour_ids),
                       'Туристских объектов без соответствия локальному блоку':len(tour_ids-local_ids),
                       'Нанесено объектов':len(displayed),'Из отбора вне карты':len(interest-displayed),
                       'Совпадений двух блоков среди нанесённых':len(displayed & tour_ids & local_ids),
                       'Записей трассировки вне карты':outside,
                       'Правило':{'С1':'Все нанесённые места Т1/Т2 и Л1. Сопоставление по идентичности объекта.',
                                  'С2':'Места AX и AY. Показано присутствие в актуальных программах и упоминаниях.',
                                  'С3':'Л3, Л4 и проверенные фрагменты Т4. Т1/Т2 только для этих мест.',
                                  'С4':'Подтверждённые данные двух блоков и проверенная локальная геометрия. П1–П4 по ячейкам.'}[chart]})
    c.write_csv('Проверка_карт',checks)
    c.write_csv('Свидетельства_вне_карт',excluded)
    c.write_csv('Охват_свидетельств_по_источникам',excluded_counts)

    sources=[
        {'Блок':'Т1','Источник':c.relative_source(c.P,'program_position'),'Охват':'33 официальных маршрута и 11 коммерческих программ актуального снимка'},
        {'Блок':'Т2','Источник':c.relative_source(c.M,'m_pair_index'),'Охват':'Уникальные пары отзыв–объект по 570 публикациям, с поправками'},
        {'Блок':'Т2','Источник':c.relative_source(c.CORR_CSV),'Охват':'Поправки к реестру Т2'},
        {'Блок':'Т4','Источник':c.relative_source(c.T4_CSV),'Охват':'Только статус reviewed'},
        {'Блок':'Л1–Л3','Источник':c.relative_source(c.LC/'01_Значения.csv'),'Охват':'Проверенные агрегаты и ID анкет'},
        {'Блок':'Л4','Источник':c.relative_source(c.LC/'12_Л4_Свидетельства_AG_AW.csv'),'Охват':'Кодированные фрагменты AG и AW'},
        {'Блок':'Л1–Л4','Источник':c.relative_source(c.INTER),'Охват':'Проверка пересечений по ID анкет'},
        {'Блок':'П1–П4','Источник':c.relative_source(c.SP),'Охват':'Сохранённый проект с вложенными расчётными слоями'},
    ]
    c.write_csv('Источники',sources)
    short={r['ID объекта']:r for r in rows}
    spot=[short[k] for k in ['baumana','kremlin','kaban','kaban_bank','st_slaboda','chasha','blacklake','kremlin_bank','kamal_old','kamal_new']]
    c.write_csv('Проверка_ключевых_мест',spot)
    data={'checks':checks,'sources':sources,'spot':spot,'total':len(rows),'cells':len(cells),
          'intersection_checks':dict(intersection_checks),
          'intersections':len(intersections),'local_tour':sum(source_members(r,['T1O','T1C','T2','T4']) and source_members(r,['L1','AX','AY','BB','L4A','L4E']) for r in objects.values())}
    (c.WORK/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
