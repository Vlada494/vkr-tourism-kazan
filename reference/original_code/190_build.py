"""Create the full-city K1 coverage and test connected zones from the verified releases."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile

from osgeo import gdal
from qgis.core import (
    NULL, QgsApplication, QgsFeature, QgsField, QgsGeometry, QgsProject,
    QgsVectorFileWriter, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant
from shapely import from_wkb
from shapely.ops import unary_union
from shapely.strtree import STRtree

ORIG, ARCHIVE, OUT, WORK = (Path(arg).resolve() for arg in sys.argv[1:5])
SRC = ORIG/'Казань_К1.gpkg'
DB = OUT/'Казань_К1_Территории.gpkg'
TABLES = OUT/'Таблицы'
TYPES = ('A','B','C','D')
STATUS = {
    'S1':'Тип A–D установлен по точечным свидетельствам',
    'S2':'Есть привязанные свидетельства, данных для типа недостаточно',
    'S3':'Локализованных туристских и локальных свидетельств в изученных источниках нет',
    'S4':'Известен именованный объект, положение свидетельств внутри него неопределённо',
}
METRICS = ('O','C','M','L1','AX','AY','BB','BP','L4A','L4E','L4I','L4P','L4T','T4S','T4P','T4N')
EDGE_TOLERANCE_M = 0.05
MIN_SHARED_M = 25
MIN_PATH_IN_CELL_M = 1
MAX_PATH_IN_WATER_M = 2
INT, STRING, FLOAT = QVariant.Int, QVariant.String, QVariant.Double


def csv_in(name):
    with (ORIG/'Таблицы'/f'{name}.csv').open(encoding='utf-8-sig',newline='') as file:
        return list(csv.DictReader(file,delimiter=';'))


def csv_out(name, rows):
    assert rows,name
    with (TABLES/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,list(rows[0]),delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def vector(path, table):
    layer=QgsVectorLayer(f'{path}|layername={table}',table,'ogr')
    assert layer.isValid(), (path,table)
    return layer


def save(layer, name):
    options=QgsVectorFileWriter.SaveVectorOptions()
    options.driverName='GPKG'
    options.layerName=name
    if DB.exists():
        options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    result=QgsVectorFileWriter.writeAsVectorFormatV3(layer,str(DB),QgsProject.instance().transformContext(),options)
    assert result[0]==QgsVectorFileWriter.NoError,result


def output_layer(name, geom_type, schema, features):
    layer=QgsVectorLayer(f'{geom_type}?crs=EPSG:32639',name,'memory')
    provider=layer.dataProvider()
    provider.addAttributes(schema)
    layer.updateFields()
    records=[]
    for attributes,geometry in features:
        f=QgsFeature(layer.fields())
        f.setAttributes(attributes)
        if geometry is not None:
            f.setGeometry(geometry)
        records.append(f)
    assert provider.addFeatures(records)[0],name
    save(layer,name)


def shape(feature):
    return from_wkb(bytes(feature.geometry().asWkb()))


def val(x):
    return None if x==NULL else x


def spatial_project():
    with ZipFile(ARCHIVE) as z:
        entry=next(n for n in z.namelist() if n.endswith('.qgz'))
        p=WORK/Path(entry).name
        p.write_bytes(z.read(entry))
    project=QgsProject.instance()
    assert project.read(str(p))
    attachments={}
    for kind in ('walk','barriers'):
        suffix=f'kazan_{kind}_250m.gpkg'
        attachments[kind]=next(Path(l.source().split('|')[0]) for l in project.mapLayers().values()
                               if l.source().split('|')[0].endswith(suffix))
    return project,attachments


def coverage(features, city):
    source_objects={r['id']:r for r in csv_in('Объекты')}
    relations=[]
    uncertain=defaultdict(set)
    main_areas=defaultdict(set)
    agreements=defaultdict(Counter)
    touches=defaultdict(set)
    areas={}
    geometries={}
    for h,f in features.items():
        geom=shape(f)
        assert geom.is_valid,h
        geometries[h]=geom
        areas[h]=city.intersection(geom).area if not city.covers(geom) else geom.area
        assert areas[h]>0,h

    for r in csv_in('Объекты_и_ячейки'):
        h=r['hex_id']
        obj=source_objects[r['id']]
        has_evidence=any(int(obj[k] or 0)>0 for k in METRICS)
        cell=features[h]
        if obj['scope']:
            continue
        point=obj['unit']=='Точка'
        if not point and has_evidence:
            uncertain[h].add(obj['id'])
        if not point and obj['unit']=='Территория' and float(r['measure']) >= areas[h]/2:
            main_areas[h].add(obj['id'])
        if obj['type'] not in TYPES:
            continue
        relation='совпадение типов' if cell['type']==obj['type'] else 'расхождение типов' if cell['type'] in TYPES else 'тип есть только у объекта'
        agreements[h][relation]+=1
        touches[h].add(obj['type'])
        relations.append({
            'hex_id':h,'id':obj['id'],'object':obj['name'],'object_geometry':obj['unit'],
            'object_type':obj['type'],'cell_type':cell['type'] if cell['type'] in TYPES else '',
            'relation':relation,'position':'точка в ячейке' if point else 'пересечение оси или контура',
            'intersect_measure':r['measure'],'measure_unit':r['unit'],
        })
    unmapped=[r for r in source_objects.values() if not r['hex_n'] and any(int(r[k] or 0)>0 for k in METRICS)]
    statuses={}
    for h,f in features.items():
        p1='есть записи ресурсов' if any(f[k]>0 for k in ('n_okn','n_forming','n_culture')) else '0 записей в доступной выгрузке'
        p2='есть опора на графе' if f['has_anchor'] else 'нет опоры; охват не рассчитан'
        p3='есть записи сервисов' if f['n_categories'] else '0 записей в доступном снимке'
        p4='есть известный правовой контур' if any(f[k]>0 for k in ('historic_pct','territories_pct','zones_pct')) else 'вне известных контуров; режим неизвестен'
        if f['type'] in TYPES:
            status='S1'
            basis='точечное правило К1, базовый сценарий'
        elif f['point_n']:
            status='S2'
            basis=val(f['basis'])
        elif uncertain[h]:
            status='S4'
            basis='пересечение именованного объекта; точный участок свидетельства неизвестен'
        else:
            status='S3'
            basis='точечных записей и привязываемого объектного контекста нет'
        statuses[h]={
            'status':status,'status_name':STATUS[status],'territorial_type':f['type'] if status=='S1' else None,
            'status_basis':basis,'area_m2':areas[h],
            'uncertain_n':len(uncertain[h]),'uncertain_ids':' '.join(sorted(uncertain[h])),
            'object_types':' '.join(sorted(touches[h])),'same_type_n':agreements[h]['совпадение типов'],
            'different_type_n':agreements[h]['расхождение типов'],'object_only_n':agreements[h]['тип есть только у объекта'],
            'dominant_area_ids':' '.join(sorted(main_areas[h])),
            'p1_status':p1,'p2_status':p2,'p3_status':p3,'p4_legal_status':p4,
            'tour_trace':'есть точечные записи' if any((val(f[k]) or 0)>0 for k in ('O','C','M','T4S','T4P','T4N')) else 'точечных записей нет',
            'local_trace':'есть точечные записи' if any((val(f[k]) or 0)>0 for k in ('L1','AX','AY','BB','BP','L4A','L4E','L4P')) else 'точечных записей нет',
        }
    return statuses,geometries,relations,unmapped


def line_parts(geom):
    if geom.geom_type=='LineString' and geom.length>0.001:
        yield geom
    elif geom.geom_type in ('MultiLineString','GeometryCollection'):
        for part in geom.geoms:
            yield from line_parts(part)


class Network:
    def __init__(self, attachments):
        walk_layer=vector(attachments['walk'],'walk_origin_lines')
        self.walk=[(shape(f),f.id(),f['origin_id']) for f in walk_layer.getFeatures() if f['budget_min']==15]
        self.walk_tree=STRtree([w[0] for w in self.walk])
        self.water=unary_union([shape(f) for f in vector(attachments['barriers'],'barrier_water').getFeatures()])
        self.barriers=[(shape(f),f['category'],f['osm_id']) for f in vector(SRC,'barrier_lines').getFeatures()
                       if f['category'] in ('rail','major','fence')]
        self.barrier_tree=STRtree([b[0] for b in self.barriers])

    def conflicts(self,path):
        conflicts=set()
        if path.intersection(self.water).length>MAX_PATH_IN_WATER_M:
            conflicts.add('водная поверхность')
        conflicts.update(f'{self.barriers[t][1]}:{self.barriers[t][2]}' for t in self.barrier_tree.query(path)
                         if path.crosses(self.barriers[t][0]))
        return conflicts

    def component_paths(self, zone, geoms, edges):
        # Retain existing graph junctions, using shared line endpoints rather than planar crossings.
        corridor=zone.buffer(EDGE_TOLERANCE_M)
        segments=[]
        at_node=defaultdict(set)
        for i in sorted(self.walk_tree.query(corridor)):
            geom,fid,origin=self.walk[i]
            for part in line_parts(geom.intersection(corridor)):
                if self.conflicts(part):
                    continue
                endpoints=tuple(tuple(round(v,4) for v in xy) for xy in (part.coords[0],part.coords[-1]))
                for node in endpoints:
                    at_node[node].add(len(segments))
                segments.append((part,fid,origin,endpoints))
        remaining=set(range(len(segments)))
        while remaining:
            component={min(remaining)}
            frontier=list(component)
            for i in frontier:
                for node in segments[i][3]:
                    for j in sorted(at_node[node]-component):
                        component.add(j)
                        frontier.append(j)
            remaining.difference_update(component)
            by_fid=defaultdict(list)
            for i in sorted(component):
                part,fid,origin,_=segments[i]
                by_fid[fid].append((part,origin))
            result=[]
            for e in edges:
                a,b=e['hex_left'],e['hex_right']
                for fid in (int(s) for s in e['p2_fids'].split()):
                    valid=next(((part,origin) for part,origin in by_fid[fid]
                                if min(geoms[a].intersection(part).length,geoms[b].intersection(part).length)>=MIN_PATH_IN_CELL_M),None)
                    if valid:
                        part,origin=valid
                        result.append((a,b,fid,origin,part.intersection(geoms[a].union(geoms[b]))))
                        break
            if len(result)==len(edges):
                return result
        return []


def adjacency(features, statuses, geoms, network):
    candidates=sorted(h for h,r in statuses.items() if r['status']=='S1')
    tree=STRtree([geoms[h] for h in candidates])
    result=[]
    connections=[]
    for h in candidates:
        a=geoms[h]
        for j in sorted(tree.query(a.buffer(EDGE_TOLERANCE_M))):
            k=candidates[j]
            if k<=h:
                continue
            b=geoms[k]
            side=a.boundary.intersection(b.boundary.buffer(EDGE_TOLERANCE_M))
            shared=min(side.length,b.boundary.intersection(a.boundary.buffer(EDGE_TOLERANCE_M)).length)
            if shared<MIN_SHARED_M:
                continue
            left,right=features[h],features[k]
            edge={'hex_left':h,'hex_right':k,'type_left':left['type'],'type_right':right['type'],
                  'stable_left':left['stable'],'stable_right':right['stable'],'shared_m':round(shared,2),
                  'area_left':statuses[h]['dominant_area_ids'],'area_right':statuses[k]['dominant_area_ids']}
            checked=[]
            accepted=[]
            conflicts=set()
            if left['type']!=right['type']:
                reason='разные типы'
            elif not left['stable'] or not right['stable']:
                reason='одна или обе ячейки меняют тип при проверке порогов'
            elif edge['area_left']!=edge['area_right']:
                reason='разный контекст доминирующего именованного контура'
            else:
                for i in sorted(network.walk_tree.query(side.buffer(EDGE_TOLERANCE_M))):
                    path,fid,origin=network.walk[i]
                    if min(a.intersection(path).length,b.intersection(path).length)<MIN_PATH_IN_CELL_M:
                        continue
                    checked.append((fid,origin))
                    local_path=path.intersection(a.union(b))
                    cross=network.conflicts(local_path)
                    if cross:
                        conflicts.update(cross)
                        continue
                    accepted.append((path,fid,origin))
                reason=('есть проверяемое ребро П2' if accepted else 'все найденные рёбра пересекают барьер П4'
                        if checked else 'нет общего ребра в доступной выборке П2')
            passed=bool(accepted)
            result.append({**edge,'pass':int(passed),'reason':reason,'p2_candidates':len(checked),
                           'p2_accepted':len(accepted),'p2_fids':' '.join(str(f) for f in sorted({x[1] for x in accepted})),
                           'p2_origins':' '.join(sorted({x[2] for x in accepted})),
                           'p4_conflicts':' | '.join(sorted(conflicts))})
            if passed:
                connections.append((h,k))
    return result,connections


def make_zones(features,statuses,geoms,connections,edges,network):
    graph=defaultdict(set)
    for a,b in connections:
        graph[a].add(b)
        graph[b].add(a)
    components=[]
    pending=set(graph)
    while pending:
        start=min(pending)
        visited={start}
        todo=[start]
        for h in todo:
            for k in sorted(graph[h]-visited):
                visited.add(k)
                todo.append(k)
        pending.difference_update(visited)
        components.append(sorted(visited))
    counter=Counter()
    rows=[]
    membership=[]
    zone_geoms=[]
    audit_geometry=[]
    rejected=[]
    for ids in sorted(components,key=lambda s:(features[s[0]]['type'],s[0])):
        k=features[ids[0]]['type']
        group=unary_union([geoms[h] for h in ids])
        assert group.is_valid
        zone_edges=[e for e in edges if e['pass'] and e['hex_left'] in ids and e['hex_right'] in ids]
        paths=network.component_paths(group,geoms,zone_edges)
        if not paths:
            rejected.append(ids)
            continue
        counter[k]+=1
        zid=f'{k}-{counter[k]:02}'
        assert len(ids)>=2 and all(features[h]['type']==k and features[h]['stable'] for h in ids)
        for h in ids:
            membership.append({'zone_id':zid,'hex_id':h,'type':k,'area_m2':round(statuses[h]['area_m2'],2)})
            statuses[h]['zone_id']=zid
        audit_geometry.extend(paths)
        area=sum(statuses[h]['area_m2'] for h in ids)
        labels=sorted({s for h in ids for s in (features[h]['object_ids'] or '').split()})
        rows.append({'zone_id':zid,'type':k,'cell_count':len(ids),'area_ha':round(area/10000,5),
                     'edges':len(zone_edges),'hex_ids':' '.join(ids),'point_object_ids':' '.join(labels),
                     'p2_origins':' '.join(sorted({s for e in zone_edges for s in e['p2_origins'].split()})),
                     'reach10_min':min(features[h]['reach_10'] for h in ids),'reach10_max':max(features[h]['reach_10'] for h in ids),
                     'stop_min':min(features[h]['walk_stop_min'] for h in ids),'stop_max':max(features[h]['walk_stop_min'] for h in ids),
                     'okn_cells':sum(features[h]['n_okn']>0 for h in ids),'service_cells':sum(features[h]['n_categories']>0 for h in ids),
                     'legal_cells':sum(any(features[h][f]>0 for f in ('historic_pct','territories_pct','zones_pct')) for h in ids)})
        zone_geoms.append(group)
    return rows,membership,zone_geoms,audit_geometry,rejected


def statistics(features,statuses,zones,city):
    rows=[]
    context=[]
    total=sum(r['area_m2'] for r in statuses.values())
    groups=[('Город',list(statuses))]
    groups.extend((code,[h for h,r in statuses.items() if r['status']==code]) for code in STATUS)
    groups.extend((k,[h for h,r in statuses.items() if r['territorial_type']==k]) for k in TYPES)
    for name,keys in groups:
        area=sum(statuses[h]['area_m2'] for h in keys)
        rows.append({'status':name,'cell_count':len(keys),'area_km2':round(area/1e6,8),'area_share_pct':round(100*area/city.area,8),
                     'in_zones':sum(bool(statuses[h].get('zone_id')) for h in keys),
                     'description':STATUS.get(name,'Граница города и исходная сетка' if name=='Город' else 'Подтип S1')})
        fs=[features[h] for h in keys]
        reach=[f['reach_10'] for f in fs if f['has_anchor']]
        stop=[f['walk_stop_min'] for f in fs if f['stop_state']=='Есть путь']
        metro=[f['walk_metro_min'] for f in fs if f['metro_state']=='Есть путь']
        context.append({'status':name,'cell_count':len(fs),
                        'okn_cells':sum(f['n_okn']>0 for f in fs),'forming_cells':sum(f['n_forming']>0 for f in fs),
                        'culture_cells':sum(f['n_culture']>0 for f in fs),
                        'walk_anchor_cells':len(reach),'reach10_median':median(reach) if reach else None,
                        'stop_path_cells':len(stop),'stop_minutes_median':round(median(stop),2) if stop else None,
                        'metro_path_cells':len(metro),'metro_minutes_median':round(median(metro),2) if metro else None,
                        'service_cells':sum(f['n_categories']>0 for f in fs),'food_cells':sum(f['n_food']>0 for f in fs),
                        'toilet_cells':sum(f['n_toilet']>0 for f in fs),'water_cells':sum(f['water_pct']>0 for f in fs),
                        'rail_cells':sum(f['rail_m']>0 for f in fs),
                        'legal_cells':sum(any(f[k]>0 for k in ('historic_pct','territories_pct','zones_pct')) for f in fs)})
    return rows,context,total


def persist(source_grid,features,statuses,zones,zone_geoms,audit_geometry):
    schema=list(source_grid.fields())
    for key,v in next(iter(statuses.values())).items():
        if key=='zone_id':
            continue
        tp=INT if isinstance(v,int) else FLOAT if isinstance(v,float) else STRING
        schema.append(QgsField(key,tp))
    extra=[f.name() for f in schema[len(source_grid.fields()):]]
    schema.append(QgsField('zone_id',STRING))
    output_layer('coverage_250m','MultiPolygon',schema,
                 [(f.attributes()+[statuses[h].get(k) for k in extra]+[statuses[h].get('zone_id')],f.geometry()) for h,f in features.items()])
    check={f['hex_id']:f for f in vector(DB,'coverage_250m').getFeatures()}
    assert check.keys()==features.keys()
    assert all(f.geometry().asWkb()==check[h].geometry().asWkb() for h,f in features.items())
    zone_schema=[QgsField(k,INT if isinstance(v,int) else FLOAT if isinstance(v,float) else STRING) for k,v in zones[0].items()]
    zone_records=[]
    for r,g in zip(zones,zone_geoms):
        geom=QgsGeometry()
        geom.fromWkb(g.wkb)
        geom.convertToMultiType()
        assert not geom.isEmpty()
        zone_records.append((list(r.values()),geom))
    output_layer('zones','MultiPolygon',zone_schema,zone_records)
    path_records=[]
    for a,b,fid,origin,path in audit_geometry:
        geom=QgsGeometry()
        geom.fromWkb(path.wkb)
        geom.convertToMultiType()
        path_records.append(([a,b,fid,origin,statuses[a]['zone_id']],geom))
    output_layer('validated_links','MultiLineString',[QgsField('hex_left',STRING),QgsField('hex_right',STRING),
                 QgsField('p2_fid',INT),QgsField('p2_origin',STRING),QgsField('zone_id',STRING)],path_records)
    for name in ('city','streets','railways','water','barrier_lines'):
        save(vector(SRC,name),name)
    for name in ('k1_point','k1_line','k1_area'):
        save(vector(SRC,name),name)


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    assert not DB.exists()
    TABLES.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    project,attachments=spatial_project()
    layer=vector(SRC,'k1_hex')
    features={f['hex_id']:f for f in layer.getFeatures()}
    city=unary_union([shape(f) for f in vector(SRC,'city').getFeatures()])
    assert len(features)==11572 and city.is_valid
    statuses,geometries,relations,unmapped=coverage(features,city)
    network=Network(attachments)
    edges,connections=adjacency(features,statuses,geometries,network)
    zones,membership,zone_shapes,paths,rejected=make_zones(features,statuses,geometries,connections,edges,network)
    summary,context,total=statistics(features,statuses,zones,city)
    assert sum(r['cell_count'] for r in summary[1:5])==11572
    assert len({r['hex_id'] for r in membership})==len(membership)
    union_area=unary_union(list(geometries.values())).intersection(city).area
    assert abs(total-union_area)<1,(total,union_area)
    persist(layer,features,statuses,zones,zone_shapes,paths)
    attr=[f.name() for f in layer.fields() if f.name()!='fid']
    grid_rows=[{**{k:val(features[h][k]) for k in attr},**statuses[h],'zone_id':statuses[h].get('zone_id')}
               for h in sorted(features)]
    named={r['id']:r['name'] for r in csv_in('Объекты')}
    for r in zones:
        r['point_objects']=' | '.join(named[i] for i in r['point_object_ids'].split())
    for name,rows in [('Покрытие_11572',grid_rows),('Статусы_и_площади',summary),
                      ('П1–П4_по_статусам',context),('Зоны',zones),('Зоны_и_ячейки',membership),
                      ('Смежность_и_барьеры',edges),('Согласование_с_объектами',relations),
                      ('Объекты_без_точной_привязки',unmapped)]:
        csv_out(name,rows)
    stable=[r for h,r in statuses.items() if r['status']=='S1' and features[h]['stable']]
    metadata={
        'city_km2':city.area/1e6,'grid_in_city_km2':total/1e6,'uncovered_city_m2':max(0,city.area-union_area),
        'stable_n':len(stable),'stable_area_ha':sum(r['area_m2'] for r in stable)/1e4,
        'zone_count':len(zones),'zone_cells':len(membership),'zone_area_ha':sum(r['area_m2'] for r in membership)/1e4,
        'adjacency_outcomes':dict(Counter(r['reason'] for r in edges)),
        'rejected_components':rejected,
        'unmapped_n':len(unmapped),'zone_types':dict(Counter(r['type'] for r in zones)),
        'agreement':dict(Counter(r['relation'] for r in relations)),
        'classified_with_mismatch':sum(r['different_type_n']>0 for r in statuses.values()),
        'p2_sha256':hashlib.sha256(attachments['walk'].read_bytes()).hexdigest(),
        'p4_sha256':hashlib.sha256(attachments['barriers'].read_bytes()).hexdigest(),
        'k1_gpkg_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),
    }
    (WORK/'territory.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(metadata,ensure_ascii=False,indent=2),flush=True)
    project.clear()


if __name__=='__main__':
    main()
