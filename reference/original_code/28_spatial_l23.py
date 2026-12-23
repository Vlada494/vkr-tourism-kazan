"""Геометрии, охват и таблицы для Л4 на основе Л2.2 и сверенных ответов."""
import csv
import json
from collections import Counter,defaultdict
from pathlib import Path

from qgis.PyQt.QtCore import QVariant
from qgis.core import (QgsCoordinateTransform,QgsFeature,QgsField,QgsGeometry,
                       QgsPointXY,QgsRectangle,QgsVectorLayer)
from spatial import CRS,DISTRICTS,OSM,SHAPES,feat,layer,multipart,save_layer,write_csv

PLOT='Нанесено'
AMBIG='Границы или адресат оценки не определены'
NO_GEOM='Нет проверенной геометрии'
DISTRICT='Район целиком · учтён в таблице'
OUTSIDE='Вне городского охвата'
CONTEXT='Контекст · без картографического показателя'
STREETS={
    'L1_f99df9184671':('Хлебозаводская улица',None),
    'L1_42d45e39245a':('улица Николая Столбова',None),
    'L1_eae2c3d40e60':('проспект Победы',None),
    'L1_2f690815aa21':('Мамадышский тракт',None),
    'L1_75a2e5ae9018':('улица Габдуллы Тукая',(379000,6178300,384000,6185400)),
}

def lookup_prior(gis):
    prior={}
    for tab in ('local_point','local_line','local_area'):
        for f in layer(gis/'local_l22.gpkg',tab).getFeatures():
            pid=f['place_id']
            item=dict(geometry=f.geometry(),geo_id=f['geo_id'],source=f['geo_source'],
                      precision=f['geo_note'],locator=f'{tab}:{f.id()}')
            if pid in prior:
                assert bytes(prior[pid]['geometry'].asWkb())==bytes(item['geometry'].asWkb()),pid
            prior[pid]=item
    return prior

def geometry_catalog(root,project,data,prior):
    gis=root/'01_QGIS'
    source=Path(data['source_gpkg'])
    result={pid:item for pid,item in prior.items() if pid in data['geo']}
    for pid,row in data['geo'].items():
        if pid in result or row[3]!='А':
            continue
        name,fid,id_s17=row[6:9]
        feature=feat(layer(source,name),fid)
        assert feature['place_id']==id_s17,pid
        result[pid]=dict(geometry=feature.geometry(),geo_id=row[5],source=row[11],precision=row[14],locator=f'S17:{name}:{fid}')
    streets=layer(gis/'context_l21.gpkg','streets')
    for pid,(name,bounds) in STREETS.items():
        if pid in result:
            continue
        assert streets.setSubsetString(f'"name" = \'{name}\'')
        limit=QgsRectangle(*bounds) if bounds else None
        found=[f for f in streets.getFeatures() if limit is None or limit.contains(f.geometry().boundingBox())]
        assert found,pid
        ids=sorted({f['osm_id'] for f in found})
        geom=multipart([f.geometry() for f in found],1)
        result[pid]=dict(geometry=geom,geo_id='OSM:'+','.join(ids),source=' | '.join(OSM+i for i in ids),
                         precision='Оси одноимённых участков из подложки проекта. Положение препятствий отдельно не локализовано.',
                         locator='context_l21.gpkg/streets')
    path=root/'04_Код/Источники/geometry_l23.geojson'
    snapshot=QgsVectorLayer(str(path),'Проверенные объекты','ogr')
    assert snapshot.isValid()
    transform=QgsCoordinateTransform(snapshot.crs(),CRS,project)
    for f in snapshot.getFeatures():
        geom=f.geometry()
        geom.transform(transform)
        pid=f['place_id']
        precision=('Опорная точка станции. Входы и отдельные переходы не локализованы.' if pid=='metro_prospect' else
                   'Именованный контур пляжа из OSM. Позиция сверена с туристическим порталом Татарстана.')
        result[pid]=dict(geometry=geom,geo_id=f'OSM:{f["osm"]}@{f["version"]}',
                         source=OSM+f['osm']+' | '+f['official'],precision=precision,locator='geometry_l23.geojson')
    for pid,g in result.items():
        assert not g['geometry'].isEmpty() and g['geometry'].isGeosValid(),pid
    return result

def status(row,geometry,geo):
    if row['role']=='C':
        return CONTEXT
    pid=row['pid']
    flags=set(row['flags'])
    if 'outside' in flags:
        return OUTSIDE
    if not pid or flags&{'scope','shared'}:
        return AMBIG
    if pid in DISTRICTS:
        return DISTRICT
    if pid in geometry:
        return PLOT
    if geo[pid][3]=='В':
        return AMBIG
    return NO_GEOM

def compile_l4(root,data,project,prior):
    geometry=geometry_catalog(root,project,data,prior)
    reviews=data['reviews']
    assert len({r['key'] for r in reviews})==len(reviews)
    for row in reviews:
        row['status']=status(row,geometry,data['geo'])
        row['map_role']=''
    plotted=[r for r in reviews if r['status']==PLOT]
    explicit={(r['id'],r['pid']) for r in plotted if r['role']=='A'}
    merged=defaultdict(list)
    for row in plotted:
        row['map_role']='A' if (row['id'],row['pid']) in explicit else 'E'
        merged[row['map_role'],row['pid']].append(row)
    groups=[]
    for (role,pid),items in sorted(merged.items()):
        ids=sorted({r['id'] for r in items})
        groups.append(dict(pid=pid,role=role,n=len(ids),name=items[0]['name'],ids=ids,
            cases=sorted({r['key'] for r in items}),qa_ids=sorted({i for r in items for i in r['qa_ids']}),
            cells=sorted({r['cell'] for r in items}),**geometry[pid]))
    both={(g['pid'],rid) for g in groups if g['role']=='A' for rid in g['ids']} & {
           (g['pid'],rid) for g in groups if g['role']=='E' for rid in g['ids']}
    assert not both and sum(len(g['cases']) for g in groups)==len(plotted)
    for geom in geometry.values():
        assert geom['geometry'].type() in SHAPES
    evidence_counts=Counter(r['status'] for r in reviews)
    roles={r:sorted({x['id'] for x in reviews if x['role']==r}) for r in ('A','E','C')}
    coverage=dict(by_status=dict(evidence_counts),roles=roles,places=len({g['pid'] for g in groups}),
        participants=len({p for g in groups for p in g['ids']}),mapped_rows=len(plotted),
        unlocated=evidence_counts[AMBIG]+evidence_counts[NO_GEOM],
        unlocated_cells=len({r['cell'] for r in reviews if r['status'] in {AMBIG,NO_GEOM}}),
        reviewed_cells=len({r['cell'] for r in reviews}),
        mapped_cells=len({r['cell'] for r in plotted}),
        mapped_qa_ids=len({e for r in plotted for e in r['qa_ids']}))
    return groups,coverage

def save_layers(root,project,groups):
    target=root/'01_QGIS/local_l23.gpkg'
    for kind,(suffix,wkb,_) in SHAPES.items():
        memory=QgsVectorLayer(f'{wkb}?crs=EPSG:32639',suffix,'memory')
        provider=memory.dataProvider()
        names=('place_id','name','role','n','participants','review_ids','qa_ids','cells','geo_id','source','precision')
        assert provider.addAttributes([QgsField(k,QVariant.Int if k=='n' else QVariant.String) for k in names])
        memory.updateFields()
        features=[]
        for g in groups:
            if g['geometry'].type()!=kind:
                continue
            f=QgsFeature(memory.fields())
            f.setGeometry(multipart([g['geometry']],kind))
            f.setAttributes([g['pid'],g['name'],g['role'],g['n'],' '.join(g['ids']),' '.join(g['cases']),
                             ' '.join(g['qa_ids']),' '.join(g['cells']),g['geo_id'],g['source'],g['precision']])
            features.append(f)
        assert provider.addFeatures(features)[0]
        memory.updateExtents()
        save_layer(memory,target,'local_'+suffix,project.transformContext(),new_file=kind==0)

def kabans(prior,root):
    lake=prior['kaban']
    promenade=prior['L1_dd47752dfe56']
    g=lake['geometry']; line=promenade['geometry']
    osm=json.loads((root/'04_Код/Источники/kaban_osm_ways.json').read_text('utf-8'))
    parts=line.asGeometryCollection()
    assert g.type()==2 and line.type()==1 and len(parts)==len(osm['ways'])==22
    assert all(p.distance(g)<35 for p in parts)
    return [
        dict(place='Озеро Нижний Кабан',kind='Полигон водной поверхности',id=lake['geo_id'],source=lake['source'],
             precision='Контур водоёма по снимку OpenStreetMap. Положение береговой линии соответствует снимку. Геодезическая точность не оценивалась.',
             measure=f'{g.area()/10000:.1f} га'),
        dict(place='Набережная Кабана',kind='Составная линия пешеходных участков',id=promenade['geo_id'],source=promenade['source'],
             precision='22 сверенных пешеходных участка у Нижнего Кабана. Линия показывает дорожки и настилы. Конкретный участок из ответа и геодезическая точность неизвестны.',
             measure=f'{line.length()/1000:.2f} км суммарной длины'),
    ]

def save_tables(root,data,groups,coverage,kaban,bb):
    target=root/'03_Таблицы'
    role_name={'A':'Прямое избегание','E':'Отрицательная оценка или неудобство без подтверждённого избегания'}
    write_csv(target/'11_Л4_Значения_и_геометрии.csv',
        ['ID места','Место','Роль на карте','Участников','ID анкет','ID фрагментов Л4','ID свидетельств QA','Ячейки S01',
         'Геометрия','ID геометрии','Точность и смысл геометрии','Локатор','Источники геометрии'],
        ([g['pid'],g['name'],role_name[g['role']],g['n'],' '.join(g['ids']),' '.join(g['cases']),' '.join(g['qa_ids']),
          ' '.join(g['cells']),SHAPES[g['geometry'].type()][2],g['geo_id'],g['precision'],g['locator'],g['source']] for g in groups))
    write_csv(target/'12_Л4_Свидетельства_AG_AW.csv',
        ['ID Л4','ID анкеты','Вопрос','Ячейка','ID места','Место','Смысл ответа','Причины','Дословный фрагмент',
         'Связь с туризмом','Привязка','Роль на карте','ID свидетельств места QA','Все ID исходного ответа QA','Анкета S01'],
        ([r['key'],r['id'],r['q'],r['cell'],r['pid'],r['name'],r['role_name'],' | '.join(r['causes']),r['quote'],
          'Названы навязчивые экскурсии' if 'tour' in r['flags'] else '',r['status'],role_name.get(r['map_role'],''),
          ' '.join(r['qa_ids']),' '.join(r['qa_context']),r['source']] for r in data['reviews']))
    write_csv(target/'13_Л4_Ответы_AG_AW.csv',
        ['ID анкеты','Вопрос','Ячейка','Статус QA','Ответ из QA с изъятием личных данных','ID свидетельств QA','Анкета S01'],
        ([r['id'],r['question'],r['cell'],r['status'],r['text'],' '.join(r['evidence']),r['source']] for r in data['raw_answers']))
    write_csv(target/'14_Л4_Ценимые_качества.csv',
        ['Столбец S01','Вариант ответа','Участников','Ответили','Доля ответивших, %','ID анкет','Ячейки S01'],
        ([r['code'],r['name'],r['n'],63,round(100*r['n']/63,2),' '.join(r['ids']),' '.join(r['cells'])]
         for r in sorted(data['quality'],key=lambda x:(-x['n'],x['code']))))
    practice=[['Анкета',r['place'],r['action'],r['quality'],r['impact'],r['quote'],r['id'],r['cell'],
               ' '.join(r['evidence']),r['source']] for r in data['practice']]
    practice.extend(['Анкета',r['name'],'','',' | '.join(r['causes']),r['quote'],r['id'],r['cell'],
                     ' '.join(r['qa_ids'] or r['qa_context']),r['source']] for r in data['reviews']
                    if r['role'] in ('A','E') and r['pid'] and r['causes'] and 'scope' not in r['flags'])
    practice.extend(['Интервью',r['place'],r['action'],r['quality'],r['impact'],r['quote'],r['participant'],
                     r['source_id']+' '+r['para']+' '+r['time'],r['id'],r['source']] for r in data['interviews'])
    write_csv(target/'15_Место_занятие_качество_неудобство.csv',
        ['Вид источника','Место','Названное занятие','Ценимое качество','Неудобство / причина','Дословный фрагмент',
         'ID участника','Локатор','ID свидетельства','Источник'],practice)
    write_csv(target/'16_Л3_Проверки.csv',
        ['Проверка','Объект или ID анкеты','Геометрия / отметки','ID геометрии или ячейки','Точность / решение','Контрольная мера','Источник'],
        ([['Геометрия',r['place'],r['kind'],r['id'],r['precision'],r['measure'],r['source']] for r in kaban]+
         [['Совмещённый выбор',r['id'],' | '.join(r['variants']),' '.join(r['cells']),
           'Все отметки подтверждены в S01 и сохранены в диаграмме.',len(r['cells']),r['source']] for r in data['overlaps']]+
         [['Охват BB','Уточняющий вопрос','Ответили', 'BB','Уникальные анкеты',bb['answered'],'03_Таблицы/01_Значения.csv'],
          ['Охват BB','Отображение','Нанесено мест / вне карты','BB','Места и формулировки',f'{bb["shown_places"]} / {bb["unshown_places"]}','03_Таблицы/01_Значения.csv'],
          ['Охват BB','Отображение','Участников с местом на карте','BB','Уникальные анкеты',bb['shown_people'],'03_Таблицы/09_Охват_по_анкетам.csv']]))
    counts=defaultdict(set)
    for r in data['reviews']:
        if r['role']!='C':
            for reason in r['causes']:
                counts[r['role'],reason].add(r['id'])
    categories=[dict(role=k[0],reason=k[1],n=len(ids),ids=sorted(ids)) for k,ids in counts.items()]
    categories.sort(key=lambda r:(r['role'],-r['n'],r['reason']))
    write_csv(target/'17_Л4_Частоты_причин.csv',
        ['Смысл ответа','Причина','Уникальных участников','ID анкет'],
        ([('Прямое избегание' if r['role']=='A' else 'Отрицательная оценка или неудобство'),r['reason'],r['n'],' '.join(r['ids'])]
         for r in categories))
    write_csv(target/'18_Л4_Фрагменты_интервью.csv',
        ['ID свидетельства','ID интервью','ID источника','Абзац','Время','Роль','Место / контекст','Дословный фрагмент','Источник'],
        ([r['id'],r['participant'],r['source_id'],r['para'],r['time'],r['role'],r['place'],r['quote'],r['source']] for r in data['interviews']))
    return categories

def previous_bb(root,stats):
    path=root/'03_Таблицы/01_Значения.csv'
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=[r for r in csv.DictReader(f,delimiter=';') if r['Панель']=='BB']
    shown=[r for r in rows if r['Отображение Л2.2']=='Показано']
    ids={p for r in shown for p in r['ID анкет'].split()}
    answered={int(r['Ответили']) for r in rows}
    assert len(answered)==1
    s={**stats['BB'],'answered':answered.pop(),'values':sorted({int(r['Участники']) for r in shown})}
    assert (s['shown_places'],s['unshown_places'],s['shown_people'])==(len(shown),len(rows)-len(shown),len(ids))
    return s
