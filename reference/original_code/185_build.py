"""Assign the five independent indicators in point 6 of the approved algorithm."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from osgeo import gdal
from qgis.core import (
    NULL, QgsApplication, QgsFeature, QgsField, QgsProject, QgsVectorFileWriter, QgsWkbTypes,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant
from shapely import make_valid
from shapely.geometry import box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from sources import export_csv, geom, layer, loc, records, sql, t3_snapshot, to_qgis

ROOT, ORIGINAL, TERRITORIAL, OUT, WORK=(Path(s).resolve() for s in sys.argv[1:6])
K1=ORIGINAL/'Казань_К1.gpkg'
FULL=TERRITORIAL/'Казань_К1_Территории.gpkg'
TOUR=ROOT/'2026-11-11/python-570-3-html-json-570/outputs/NIR-3-T1-T4'
T1=TOUR/'gis/tourism_series.gpkg'
QUAL=ROOT/'2026-10-01/1-2-gis-qgis-kml-geojson/work/local_field_20261027/deliverables'
QUAL_GPKG=QUAL/'Локальное_поле_Казань.gpkg'
SP=ROOT/'2026-11-12/3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
DB=OUT/'Казань_К1_Пункт6.gpkg'
TABLES=OUT/'Таблицы'
NAMES={
    '6.1':'Зоны туристского влияния','6.2':'Зоны потенциала','6.3':'Зоны локальной ценности',
    '6.4':'Зоны конфликтов','6.5':'Зоны ограничений',
}
LOCAL_POS=('L1','AX','AY','L4P')
LOCAL_OTHER=('BB','L4A','L4E','L4N','L4I','BP','L4T')
QUAL_POS={'everyday','leisure','comfort','own','guest_primary','guest_repeat'}
INT, FLOAT, STR=QVariant.Int,QVariant.Double,QVariant.String
EPS=.01


def value(x):
    return None if x==NULL else x


def save(layer_,name,selection=False):
    options=QgsVectorFileWriter.SaveVectorOptions()
    options.driverName='GPKG'
    options.layerName=name
    if DB.exists():
        options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    options.onlySelectedFeatures=selection
    result=QgsVectorFileWriter.writeAsVectorFormatV3(layer_,str(DB),QgsProject.instance().transformContext(),options)
    assert result[0]==QgsVectorFileWriter.NoError,result


def write_layer(name, geom_type, schema, rows):
    mem=QgsVectorLayer(geom_type+'?crs=EPSG:32639',name,'memory')
    provider=mem.dataProvider()
    provider.addAttributes(schema)
    mem.updateFields()
    items=[]
    for attrs,g in rows:
        f=QgsFeature(mem.fields())
        f.setAttributes(attrs)
        if g is not None:
            f.setGeometry(g)
        items.append(f)
    assert provider.addFeatures(items)[0],name
    save(mem,name)


def write_table(name, rows, types=None):
    keys=list(rows[0])
    types=types or {}
    write_layer(name,'None',[QgsField(k,types.get(k,STR)) for k in keys],
                [(list(r.values()),None) for r in rows])


def open_sources():
    project=QgsProject.instance()
    assert project.read(str(TERRITORIAL/'Казань_НИР-3_К1_Территории.qgz'))
    assert all(v.isValid() for v in project.mapLayers().values())
    project.clear()
    with ZipFile(SP) as z:
        qgz=next(n for n in z.namelist() if n.endswith('.qgz'))
        p=WORK/Path(qgz).name
        p.write_bytes(z.read(qgz))
    assert project.read(str(p)) and all(v.isValid() for v in project.mapLayers().values())
    p4=next(Path(v.source().split('|')[0]) for v in project.mapLayers().values()
            if v.source().split('|')[0].endswith('kazan_barriers_250m.gpkg'))
    return project,p4


class Spatial:
    def __init__(self, data):
        self.data=data
        self.keys=list(data)
        self.geoms=list(data.values())
        self.index=STRtree(self.geoms)

    def query(self,g):
        return [self.keys[int(i)] for i in self.index.query(g)]

    def intersect(self,g,dimension):
        for h in self.query(g):
            cell=self.data[h]
            if not g.intersects(cell):
                continue
            section=g.intersection(cell)
            measure=section.area if dimension==2 else section.length if dimension==1 else 1
            if measure>EPS:
                yield h,measure,section

    def exact(self,g):
        if g is None or g.is_empty:
            return None
        candidates=[h for h in self.query(g) if self.data[h].covers(g)]
        return candidates[0] if len(candidates)==1 else None


def object_data(spatial):
    objects={r['id']:r for r in records(ORIGINAL/'Таблицы/Объекты.csv')}
    overlaps=defaultdict(set)
    for r in records(ORIGINAL/'Таблицы/Объекты_и_ячейки.csv'):
        overlaps[r['id']].add(r['hex_id'])
    geoms={}
    for tab in ('k1_point','k1_line','k1_area'):
        geoms.update({f['id']:geom(f) for f in layer(K1,tab).getFeatures()})
    single={}
    for key,r in objects.items():
        g=geoms.get(key)
        if g is not None and not r['scope'] and r['unit']!='Линия' and len(overlaps[key])==1:
            h=spatial.exact(g)
            if h:
                single[key]=h
    aliases={}
    for k,r in objects.items():
        aliases[k]=k
        for part in r['source_ids'].split(' | '):
            for raw in part.partition(' ')[2].split(', '):
                if raw:
                    aliases[raw]=k
    aliases.update({'artcenter':'L1_ed09cffa59dd','kazanmall':'kazan_mall','kgasu':'L1_c28597c35994'})
    return objects,geoms,overlaps,single,aliases


def proof(h, typ, kind, ref, source, description, measure=None, units=None, entity=None):
    return {'hex_id':h,'type':typ,'kind':kind,'ref':ref,'entity_id':entity,
            'source':source,'detail':description,'measure':measure,'units':units}


def locality(spatial, objects, geoms, overlaps, single, aliases, events, evidence):
    local=defaultdict(lambda:defaultdict(set))
    context=defaultdict(set)
    # The K1 trace already preserves respondent IDs and all previously reviewed decisions.
    admitted={'кодировано Л2.3','учтено'}
    qualities=ROOT/'2026-11-11/files-pasted-by-the-user-3/outputs/NIR3_LOCAL_STAGE2_3/03_Таблицы/15_Место_занятие_качество_неудобство.csv'
    quality_locators={loc(qualities,i) for i,r in enumerate(records(qualities),2)
                      if r['Вид источника']=='Анкета' and r['Ценимое качество']}
    for r in events:
        k=r['id']; m=r['metric']
        if not k or k not in objects or m not in LOCAL_POS+LOCAL_OTHER:
            continue
        if m=='L4P' and r['source'] not in quality_locators:
            continue
        if m=='BP':
            continue
        if r['status'] not in admitted or int(objects[k][m] or 0)<1:
            continue
        h=single.get(k)
        if not h:
            if not objects[k]['scope'] and m in LOCAL_POS:
                for h2 in overlaps[k]:
                    context[h2].add(k)
            continue
        local[h][m].add(r['entity_id'])
        if m in LOCAL_POS:
            evidence[h].append(proof(h,'6.3',m,r['evidence_id'],r['source'],
                                     f"{objects[k]['name']} · {r['detail']}",entity=r['entity_id']))
    # Only the coded interviews and mental maps are reused from the older local-field edition.
    # Its 500 m cell IDs and survey aggregation are deliberately excluded.
    qual_records=records(QUAL/'Реестр_кодированных_упоминаний.csv')
    qualitative=[]
    for kind in ('interview','mental_map'):
        table=f'local_{kind}_places'
        points={f['place_key']:(geom(f),f.id(),f['geo_source'],f['geo_method']) for f in layer(QUAL_GPKG,table).getFeatures()}
        for i,r in enumerate(qual_records,2):
            if r['source_type']!=kind:
                continue
            k=r['place_key']; mapped=aliases.get(k)
            themes=set(r['themes'].split('|'))
            if not themes&QUAL_POS and not themes&{'tourism_conflict','discomfort','avoid'}:
                continue
            h=single.get(mapped)
            geo=points.get(k)
            if not h and not (mapped and mapped in geoms) and geo and r['geo_status']=='mapped_anchor':
                g,_,url,method=geo
                if method=='reviewed_osm_named_public_object' and '/node/' in url:
                    h=spatial.exact(g)
            if h and r['geo_status']!='mapped_anchor':
                h=None
            if h and geo and not spatial.data[h].covers(geo[0]):
                h=None
            accepted=bool(h and themes&QUAL_POS)
            if accepted:
                local[h][kind].add(r['case_id'])
                evidence[h].append(proof(h,'6.3',kind,r['evidence_id'],loc(QUAL/'Реестр_кодированных_упоминаний.csv',i),
                                         f"{r['place_name']} · {r['themes']} · {r['locator']}",entity=r['case_id']))
            if not h and mapped and not objects[mapped]['scope'] and themes&QUAL_POS:
                for cell in overlaps[mapped]:
                    context[cell].add(mapped)
            qualitative.append({'hex_id':h,'source_type':kind,'place_key':k,'place_name':r['place_name'],
                                'themes':r['themes'],'evidence_id':r['evidence_id'],'record_id':r['case_id'],
                                'locator':r['locator'],'geom_locator':loc(QUAL_GPKG,f'{table}/{geo[1]}') if geo else '',
                                'source':loc(QUAL/'Реестр_кодированных_упоминаний.csv',i),
                                'result':'учтено 6.3' if accepted else 'качественный контекст',
                                'fragment':r['quote']})
    return local,context,qualitative


def restrictions(spatial,p4,evidence):
    stats=defaultdict(lambda:{'legal_parts':[],'water_parts':[],'rail_m6':0.0,'access_m6':0.0,'stairs_m6':0.0,'access_points6':0})
    control=[]
    for tab in ('heritage_okn_territories','heritage_protection_zones'):
        for f in layer(K1,tab).getFeatures():
            text=(value(f['restrictions']) or '').strip()
            document=(value(f['legal_doc']) or '').strip()
            if not text or not document:
                continue
            key=str(f['border_ref'])
            control.append({'key':key,'kind':tab,'name':f['name'],'doc':document,'restriction':text,
                            'source':loc(K1,f'{tab}/{f.id()}')})
            g=geom(f)
            for h,amount,section in spatial.intersect(make_valid(g) if not g.is_valid else g,2):
                stats[h]['legal_parts'].append(section)
                evidence[h].append(proof(h,'6.5','охранный режим',key,loc(K1,f'{tab}/{f.id()}'),
                    f"{f['name']} · {document}. Полный текст в реестре режимов.",round(amount,3),'м²'))
    for f in layer(p4,'barrier_water').getFeatures():
        key=next((str(f[k]) for k in ('osm_id','id') if k in f.fields().names()),str(f.id()))
        g=geom(f)
        for h,amount,section in spatial.intersect(make_valid(g) if not g.is_valid else g,2):
            stats[h]['water_parts'].append(section)
            evidence[h].append(proof(h,'6.5','акватория',key,loc(SP,f'barrier_water/{f.id()}'),
                                     'Водная поверхность ограничивает прямое пешее движение вне сооружений.',round(amount,3),'м²'))
    for f in layer(K1,'barrier_lines').getFeatures():
        kind=f['category'];access=value(f['access']); foot=value(f['foot'])
        effective=foot or access
        if kind=='rail':
            # A grade-separated rail line alone does not document a surface barrier.
            if (value(f['bridge']) or 'no')!='no' or (value(f['tunnel']) or 'no')!='no' or value(f['layer_z']) not in (None,'','0'):
                continue
            field='rail_m6'
            description='Железнодорожный коридор: пересечение пешком зависит от оборудованных переходов и уровня.'
        elif kind=='fence' and effective in ('no','private'):
            field='access_m6'
            description=f'Ограждение с тегом доступа OSM, access={access or "—"}, foot={foot or "—"}.'
        elif kind=='steps':
            if value(f['ramp']) in ('yes','separate') or value(f['wheelchair'])=='yes':
                continue
            field='stairs_m6'
            description='Участок лестницы ограничивает безбарьерный проход по этой линии. Пандус или обход могут существовать отдельно.'
        else:
            continue
        for h,amount,_ in spatial.intersect(geom(f),1):
            stats[h][field]+=amount
            evidence[h].append(proof(h,'6.5',kind,f['osm_id'],loc(K1,f'barrier_lines/{f.id()}'),description,round(amount,3),'м'))
    for f in layer(K1,'barrier_points').getFeatures():
        access=value(f['access']);foot=value(f['foot'])
        if f['category']!='gate' or (foot or access) not in ('no','private'):
            continue
        h=spatial.exact(geom(f))
        if h:
            stats[h]['access_points6']+=1
            evidence[h].append(proof(h,'6.5','режим точки',f['osm_id'],loc(K1,f'barrier_points/{f.id()}'),
                                     f'Ворота или ограничитель, access={access or "—"}, foot={foot or "—"}.' ))
    result={}
    for h,r in stats.items():
        legal=unary_union(r.pop('legal_parts'))
        water=unary_union(r.pop('water_parts'))
        result[h]={**{k:round(v,3) for k,v in r.items()},'legal_m2_6':round(legal.area,3),
                   'water_m2_6':round(water.area,3),'polygon_limit_m2':round(legal.union(water).area,3)}
    return result,control


def potential(features, spatial, objects, geoms, single, events, evidence):
    culture={f['osm_id']:f for f in layer(K1,'heritage_cultural_sites').getFeatures()}
    heritage={f['record']:f for f in layer(K1,'heritage_okn').getFeatures()}
    rows=[]
    result={}
    # These are documented opportunities reviewed individually, not a generic resource-density filter.
    for k, resource, name, scenario, condition in [
        ('smena','node/6136469538','Центр современной культуры «Смена»',
         'Дополнить самостоятельное знакомство с городом выставочной остановкой у транспортно доступной культурной площадки. В актуальном Т1 по ID объекта нет позиций.',
         'Сверить календарь выставок, часы и вход. Оценить совместимость с существующими практиками посещения.'),
        ('lyadsky','OKN-99','Лядской сад',
         'Развить интерпретацию исторического сада в пешем сценарии от площади Тукая. Ячейка содержит привязанную реестровую точку сада, сам сад уже входит в официальные маршруты.',
         'Сверить подход и содержание маршрутов, режим охраны и допустимость навигации. Учесть повседневное использование и ответ BP с пожеланием ограничить популяризацию.'),
        ('alafuzov',None,'Фабрика Алафузова',
         'Кандидат на отдельную проверку культурной остановки в бывшем промышленном комплексе.',
         'Уточнить действующую функцию, вход и режим площадки. П1 не подтверждает именованное культурное учреждение в этой ячейке.'),
    ]:
        obj=objects[k]
        fid=None
        resource_layer=None
        if resource in culture:
            fid=culture[resource];resource_layer='heritage_cultural_sites'
        if resource in heritage:
            fid=heritage[resource];resource_layer='heritage_okn'
        h=spatial.exact(geom(fid)) if fid else single.get(k)
        f=features[h]
        ay=[r for r in events if r['id']==k and r['metric']=='AY']
        anchor_ok=bool(fid and h and (h==single.get(k) or (k=='lyadsky' and geoms[k].covers(geom(fid)))))
        path_ok=bool(f['has_anchor'] and f['stop_state']=='Есть путь')
        if k=='lyadsky':
            path_ok=path_ok and value(f['from_tukay_square_min']) is not None
        offer_ok=k!='smena' or int(obj['O'] or 0)==int(obj['C'] or 0)==0
        qualifies=bool(anchor_ok and ay and path_ok and f['n_categories']>0 and offer_ok)
        basis=(f"{name} · {scenario}" if qualifies else f"{name} · проверяемая опора для сценария неполна")
        r={'hex_id':h,'id':k,'name':name,'flag':1 if qualifies else None,
           'resource_id':resource,'resource_source':loc(K1,f'{resource_layer}/{fid.id()}') if fid else '',
           'AY_object':int(obj['AY'] or 0),'AY_ids':' '.join(sorted({a['entity_id'] for a in ay})),
           'stop_min':value(f['walk_stop_min']),'reach10':value(f['reach_10']),
           'walk_from_tukay_min':value(f['from_tukay_square_min']),'service_categories':f['n_categories'],
           'historic_pct':f['historic_pct'],'zones_pct':f['zones_pct'],'O_object':obj['O'],'C_object':obj['C'],
           'scenario':scenario,'conditions':condition,'basis':basis}
        rows.append(r)
        result[h]=r
        if qualifies:
            evidence[h].append(proof(h,'6.2','ресурс + Л2 + П2 + П3',k,r['resource_source'],basis+' '+condition))
            for a in ay:
                evidence[h].append(proof(h,'6.2','контекст объекта Л2, повторный визит',a['evidence_id'],a['source'],
                                         'Рекомендация относится к именованному месту.',entity=a['entity_id']))
    return result,rows


def conflict(single, overlaps, events, evidence):
    h=single['chasha']
    assert h=='KZN250_C1761_R24748'
    confirmed={}
    rows=[]
    # Review IDs are paired with the reviewed source decisions; each episode describes a thwarted action.
    audited={
        '33ab32260d23ed69':'Турист намеревался подняться на смотровую площадку. Доступу помешало закрытие на ремонт.',
        'fc3426812c09a5b6':'Посетитель хотел зайти в ЗАГС. В конкретную субботу вход предоставлялся участникам церемоний, в доступе отказали.',
    }
    for e in events:
        if e['id']=='chasha' and e['metric']=='T4N' and e['status']=='проверено' and e['entity_id'] in audited:
            description=audited[e['entity_id']]
            confirmed[h]='Посещение Чаши в описанных эпизодах вступило в противоречие с режимом доступа.'
            rows.append({'hex_id':h,'object':'Центр семьи «Казан»','status':'подтверждённый эпизод',
                         'source':e['source'],'evidence_id':e['evidence_id'],'detail':description})
            evidence[h].append(proof(h,'6.4','установленный эпизод Т4',e['evidence_id'],e['source'],description,entity=e['entity_id']))
    assert len(rows)==2
    risks=defaultdict(set)
    for key,object_,source_key,desc in [
        ('baumana','Улица Баумана','Л2.3 BB/AG61 + Т4 + DOC05:P4:T90',
         'Многолюдность, затруднение прохода и избегание описаны на уровне улицы. Место эпизода по конкретной ячейке не установлено.'),
        ('water_riviera','Аквапарк «Ривьера»','DOC01:P29',
         'Респондент избегает аквапарка в туристический сезон из-за наплыва. В какой части комплекса возникает несовместимость практик, не указано.'),
        ('koltso','ТРК «Кольцо» и окрестности','Л2.3 L4-AG67-118',
         'Названы шум и навязчивые экскурсии. В ответе одновременно указаны район Кольца и Баумана.'),
        ('L1_f99df9184671','Улица Хлебозаводская','Л2.3 AG33 + AW33',
         'Есть конкретное противоречие между пешим подходом и перекрытым проходом к парку, но место препятствия по анкете не установлено.'),
    ]:
        rows.append({'hex_id':'','object':object_,'status':'место эпизода по ячейке не определено',
                     'source':loc(QUAL/'Реестр_кодированных_упоминаний.csv',source_key) if source_key.startswith('DOC') else loc(ORIGINAL/'Таблицы/Свидетельства.csv',source_key),
                     'evidence_id':source_key,'detail':desc})
        for x in overlaps[key]:
            risks[x].add(key)
    return confirmed,risks,rows


def graphic_parts(g,n):
    if n==1:
        return [g]
    x0,y0,x1,y1=g.bounds
    edges=[x0-1]
    for j in range(1,n):
        lo,hi=x0,x1
        target=g.area*j/n
        for _ in range(32):
            mid=(lo+hi)/2
            if g.intersection(box(x0-1,y0-1,mid,y1+1)).area<target:
                lo=mid
            else:
                hi=mid
        edges.append((lo+hi)/2)
    edges.append(x1+1)
    return [g.intersection(box(a,y0-1,b,y1+1)) for a,b in zip(edges,edges[1:])]


def summarize(data):
    city=sum(r['area_m2'] for r in data.values())
    result=[]
    for k,label in [*NAMES.items(),('union','Хотя бы один подтверждённый тип'),('none','Подтверждённого типа нет'),('all','Вся сетка')]:
        key='z'+k[-1]
        rows=[r for r in data.values() if (r[key]==1 if k in NAMES else
              bool(r['combination']) if k=='union' else not r['combination'] if k=='none' else True)]
        area=sum(r['area_m2'] for r in rows)
        result.append({'code':k,'name':label,'count':len(rows),'area_km2':round(area/1e6,8),'percent':round(area/city*100,8),
                       'checked_zero':sum(r[key]==0 for r in data.values()) if k in NAMES else None,
                       'undefined':sum(r[key] is None for r in data.values()) if k in NAMES else None})
    sets=defaultdict(list)
    for r in data.values():
        sets[r['combination'] or 'без типа'].append(r['area_m2'])
    combinations=[{'combination':k,'count':len(v),'area_km2':round(sum(v)/1e6,8),'percent':round(sum(v)/city*100,8)}
                  for k,v in sorted(sets.items())]
    overlap=[]
    for i,k in enumerate(NAMES):
        for j,t in enumerate(NAMES):
            if i>=j:
                continue
            areas=[r['area_m2'] for r in data.values() if r['z'+k[-1]]==r['z'+t[-1]]==1]
            overlap.append({'type1':k,'type2':t,'count':len(areas),'area_km2':round(sum(areas)/1e6,8)})
    return result,combinations,overlap


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    TABLES.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    assert not DB.exists()
    project,p4=open_sources()
    base=layer(FULL,'coverage_250m')
    features={f['hex_id']:f for f in base.getFeatures()}
    assert len(features)==11572 and base.crs().authid()=='EPSG:32639'
    spatial=Spatial({h:geom(f) for h,f in features.items()})
    objects,geoms,overlaps,single,aliases=object_data(spatial)
    events=records(ORIGINAL/'Таблицы/Свидетельства.csv')
    evidence=defaultdict(list)
    water=Spatial({f.id():geom(f) for f in layer(T1,'barrier_water').getFeatures()})
    t3,mentions,offers,position_rows,m_proof,patched_proof,updates,new_edges,trials,groups,nodes,t3meta=t3_snapshot(
        TOUR,spatial.data,objects,lambda g:[water.data[k] for k in water.query(g)],spatial.query)
    routes=defaultdict(set)
    route_sources=defaultdict(list)
    for r in sql(T1,'SELECT * FROM f3_link_sources'):
        route_sources[r['link_id']].append(r)
    for f in layer(K1,'t3_routes').getFeatures():
        k=f['link_id']
        for h,amount,_ in spatial.intersect(geom(f),1):
            routes[h].add(k)
            for r in route_sources[k]:
                evidence[h].append(proof(h,'6.1','коридор описанного перемещения',r['record_id'],
                                         loc(T1,f"f3_link_sources/{r['fid']}"),r['description']+' '+str(f['geometry_rule']),
                                         round(amount,3),'м',r['source_id']))
    tour_context=defaultdict(set)
    for k,r in objects.items():
        if k not in single and not r['scope'] and any(int(r[f] or 0)>0 for f in ('O','C','M')):
            for h in overlaps[k]:
                tour_context[h].add(k)
    local,local_context,qual=locality(spatial,objects,geoms,overlaps,single,aliases,events,evidence)
    limits,legal=restrictions(spatial,p4,evidence)
    potentials,pot_rows=potential(features,spatial,objects,geoms,single,events,evidence)
    conflicts,risks,conf_rows=conflict(single,overlaps,events,evidence)
    t4_context=[]
    t4_ids=defaultdict(lambda:defaultdict(set))
    for e in events:
        h=single.get(e['id'])
        if h and e['metric'] in ('T4S','T4P','T4N') and e['status'].startswith('проверено'):
            t4_ids[h][e['metric']].add(e['entity_id'])
            t4_context.append({'hex_id':h,'id':e['id'],'group':e['metric'],'review_id':e['entity_id'],
                               'evidence_id':e['evidence_id'],'source':e['source'],'detail':e['detail'],'fragment':e['excerpt']})
    node_objects={r['object_id']:r for r in nodes if r['selected']}
    node_cells=defaultdict(set)
    for k in node_objects:
        h=single.get(aliases.get(k,k))
        if h:
            node_cells[h].add(k)
    output={}
    metrics=('legal_m2_6','water_m2_6','polygon_limit_m2','rail_m6','access_m6','stairs_m6','access_points6')
    for h,f in features.items():
        o,c,m=len(offers['O'][h]),len(offers['C'][h]),len(mentions[h])
        for r in position_rows[h]:
            typ='официальный маршрут' if r['kind']=='официальное' else 'коммерческая экскурсия'
            evidence[h].append(proof(h,'6.1',typ,r['stop_id'],loc(T1,f"program_position/{r['fid']}"),
                                     (r['canonical_name'] or r['place_id'])+' · '+r['role_in_program'],
                                     entity=r['program_id']))
        for rev in sorted(mentions[h]):
            pointer=' | '.join(patched_proof[h,rev]) if (h,rev) in patched_proof else loc(TOUR/'gis/mentions_m.gpkg',f'm_hex_reviews/{h}/{rev}')
            evidence[h].append(proof(h,'6.1','отзыв с упоминанием',rev,pointer,
                                     ' '.join(sorted(m_proof[h,rev])),entity=rev))
        l=local[h]
        pot=potentials.get(h)
        bound=limits.get(h,{k:0 for k in metrics})
        z1=1 if o or c or m or routes[h] else None if tour_context[h] else 0
        z2=pot['flag'] if pot else None
        z3=1 if any(l[k] for k in LOCAL_POS+('interview','mental_map')) else None if local_context[h] else 0 if any(l[k] for k in LOCAL_OTHER) else None
        z4=1 if h in conflicts else None
        z5=1 if any(bound.values()) else None if f['historic_pct']>0 else 0
        zones=(z1,z2,z3,z4,z5)
        combo=' + '.join(k for k,z in zip(NAMES,zones) if z==1)
        extra={**{f'z{i}':z for i,z in enumerate(zones,1)},'combination':combo,
            'd61':'есть привязанные туристские основания' if z1==1 else 'известен объект, участок не уточнён' if z1 is None else 'в привязанном туристском массиве критерий не выполнен',
            'd62':'обоснована конкретная возможность; условия подлежат проверке' if z2==1 else 'кандидат с недостающими подтверждениями' if pot else 'конкретный сценарий для этой ячейки не установлен',
            'd63':'есть привязанная практика, рекомендация или ценимое качество' if z3==1 else 'есть локальные записи другого содержания' if z3==0 else 'точное положительное локальное свидетельство не установлено',
            'd64':'два подтверждённых эпизода в одном объекте' if z4 else 'место описанного противоречия не уточнено' if risks[h] else 'недостаточно адресных сведений о противоречии',
            'd65':'установлено ограничение в части ячейки' if z5==1 else 'есть граница исторического поселения, конкретный режим не представлен' if z5 is None else 'по проверенным слоям выбранный признак не найден',
            'basis61':f'O={o}, C={c}, M={m}; коридоры: '+', '.join(sorted(routes[h])) if z1==1 else ', '.join(sorted(tour_context[h])),
            'basis62':pot['basis'] if pot else None,
            'basis63':', '.join(f'{k}={len(l[k])}' for k in LOCAL_POS+('interview','mental_map') if l[k]) if z3==1 else ', '.join(sorted(local_context[h])),
            'basis64':conflicts.get(h) or ', '.join(sorted(risks[h])),
            'basis65':', '.join(k for k in metrics if k!='polygon_limit_m2' and bound[k]) if z5==1 else None,
            'O6':o,'C6':c,'M6':m,'route_count6':len(routes[h]),'route_ids6':' '.join(sorted(routes[h])),
            'tour_context_ids':' '.join(sorted(tour_context[h])),'local_context_ids':' '.join(sorted(local_context[h])),
            'conflict_context_ids':' '.join(sorted(risks[h])),
            **{k+'_6':len(l[k]) for k in LOCAL_POS+LOCAL_OTHER+('interview','mental_map')},
            **{k+'_verified_6':len(t4_ids[h][k]) for k in ('T4S','T4P','T4N')},
            't3_nodes_precise':' '.join(sorted(node_cells[h])),**t3[h],**bound,
        }
        assert all(any(e['type']==k for e in evidence[h]) for k,z in zip(NAMES,zones) if z==1),h
        output[h]=extra

    schema=list(base.fields())
    first=next(iter(output.values()))
    number_cols={'z1','z2','z3','z4','z5','O6','C6','M6','route_count6','T3_M','T3_M_before','T3_stability','T3_eligible'}
    number_cols.update(k for k in first if k.endswith('_6') and k not in ('legal_m2_6','water_m2_6'))
    floats=set(metrics)-{'access_points6'}
    add_fields=[QgsField(k,FLOAT if k in floats else INT if k in number_cols or k=='access_points6' else STR) for k in first]
    write_layer('hex_250_types','MultiPolygon',schema+add_fields,
                [(f.attributes()+list(output[h].values()),f.geometry()) for h,f in features.items()])
    saved={f['hex_id']:f.geometry().asWkb() for f in layer(DB,'hex_250_types').getFeatures()}
    assert saved.keys()==features.keys()
    assert all(f.geometry().asWkb()==saved[h] for h,f in features.items())
    gfx=[]
    for h,r in output.items():
        codes=r['combination'].split(' + ') if r['combination'] else []
        if not codes:
            continue
        g=spatial.data[h]
        parts=graphic_parts(g,len(codes))
        assert abs(sum(p.area for p in parts)-g.area)<0.001
        assert all(p.area>0 and p.is_valid for p in parts)
        for i,(code,p) in enumerate(zip(codes,parts),1):
            gfx.append(([h,code,NAMES[code],i,r['combination']],to_qgis(p)))
    write_layer('type_graphics','MultiPolygon',[QgsField(k,INT if k=='part' else STR) for k in
                ('hex_id','code','type_name','part','combination')],gfx)
    write_layer('t3_current_groups','MultiPolygon',[QgsField(k,INT if isinstance(v,int) else STR) for k,v in groups[0].items()],
                [(list(r.values()),to_qgis(unary_union([spatial.data[h] for h in r['hex_ids'].split()]))) for r in groups])
    previous_symbols={f['object_id']:f.geometry() for f in layer(TOUR/'gis/mentions_m.gpkg','m_nodes').getFeatures()}
    base_symbols={}
    for table in ('m_places_points','m_places_areas'):
        for f in layer(TOUR/'gis/mentions_m.gpkg',table).getFeatures():
            g=f.geometry()
            base_symbols[f['object_id']]=g if g.type()==QgsWkbTypes.PointGeometry else g.pointOnSurface()
    node_schema=[QgsField(k,INT if k in ('M','O','C','M_before') else STR) for k in ('object_id','name','M','O','C','M_before','anchor')]
    node_records=[]
    for k,r in node_objects.items():
        g=previous_symbols.get(k) or base_symbols[k]
        g.convertToMultiType()
        node_records.append(([int(r[n.name()]) if n.type()==INT else r[n.name()] for n in node_schema],g))
    write_layer('t3_current_nodes','MultiPoint',node_schema,node_records)
    for name in ('city','streets','railways','water','k1_point','k1_line','k1_area','heritage_okn',
                 'heritage_cultural_sites','heritage_okn_territories','heritage_protection_zones',
                 'heritage_historic_settlement','barrier_lines','barrier_points','t3_routes'):
        save(layer(K1,name),name)
    save(layer(p4,'barrier_water'),'barrier_water')
    save(layer(TOUR/'gis/osm_full_context.gpkg','buildings'),'buildings')
    main_rows=[{**{k:value(f[k]) for k in base.fields().names() if k!='fid'},**output[h]} for h,f in sorted(features.items())]
    counts,combos,pairs=summarize({r['hex_id']:r for r in main_rows})
    trace=[r for h in sorted(evidence) for r in evidence[h]]
    for n,r in [
        ('Все_11572_ячейки',main_rows),('Сводка_типов',counts),('Сочетания',combos),('Попарные_пересечения',pairs),
        ('Основания_присвоений',trace),('Потенциал_проверка_случаев',pot_rows),('Конфликты_и_контекст',conf_rows),
        ('Локальные_качественные_свидетельства',qual),('Документированные_режимы',legal),
        ('Т4_Локализованные_фрагменты',t4_context),
        ('Т3_Исправленные_частоты',updates),('Т3_Пороги_и_сценарии',trials),
        ('Т3_Концентрации',groups),('Т3_Узлы',nodes),
    ]:
        export_csv(TABLES/f'{n}.csv',r)
    export_csv(TABLES/'Т3_Новые_рёбра.csv',new_edges,['hex1','hex2','shared_edge_m','water_m','used'])
    write_table('classification_evidence',trace,{'measure':FLOAT})
    write_table('legal_regimes',legal)
    write_table('potential_cases',pot_rows,{'flag':INT})
    write_table('conflict_cases',conf_rows)
    meta={'grid':len(output),'graphics':len(gfx),'counts':counts,'combos':combos,'t3':t3meta,
          't3_eligible':next(r['eligible'] for r in trials if r['version']=='исправленный' and r['test']=='base'),
          'interview_supported':sum(r['interview_6']>0 for r in output.values()),
          'mental_supported':sum(r['mental_map_6']>0 for r in output.values()),
          'routes':{code:sum(code in r for r in routes.values()) for code in route_sources if any(code in x for x in routes.values())},
          'legal_regimes':len(legal),'base_source':str(FULL),'spatial_archive':str(SP)}
    (WORK/'analysis.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(meta,ensure_ascii=False),flush=True)
    project.clear()


if __name__=='__main__':
    main()
