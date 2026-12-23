"""Bind archived source records to analytical objects, routes, and restriction sites."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import re

from shapely import from_wkt

from geo import family,fields,geo_reader,layer,normalize_geometry
from model import (K1,M_DB,OLD_DB,P1P4,QUAL,QUAL_DB,T1,TOUR,Unit,csv_rows,name_key,osm_ids,ref,sql)

CORRECTIONS=TOUR/'tables/Т2_Свидетельства_поправок.csv'
T1_POSITIONS=K1/'Т1_Позиции.csv'
MANUAL_ALIAS={
    'KZN_OFF_84830edc5134':'german_switzerland',
    'artcenter':'L1_ed09cffa59dd','kazanmall':'kazan_mall','kgasu':'L1_c28597c35994',
    'bigred':'red_street','marx':'osm_f57a9135b2628e','tukay_st':'osm_ccda94a36fc291',
    'tatarstan_st':'tatarskaya_street','gvardeisk':'osm_8f24dddc7a4e9b','gorkhigh':'osm_1dcfc24a918033',
    'mamadysh':'L1_2f690815aa21','vishnevsky':'osm_07a4b5f0d1becf',
    'irek':'mosque_irek','kreml_kazan':'jalil_monument','kazanmillennium':'park_millennium',
}
RECREATION={
    'german_switzerland':'К1: именованный контур природного урочища, сверенный с двумя программами Т1',
    'gorkomet':'К1: проверенный именованный контур городского лесопарка',
    'kaban_bank':'К1: именованная общественная набережная Нижнего Кабана',
    'kremlin_bank':'К1: именованная общественная Кремлёвская набережная',
}


def load_named():
    original={r['id']:r for r in csv_rows(K1/'Объекты.csv')}
    units={}
    aliases={}
    geom={}
    for k in ('point','line','area'):
        v=layer(OLD_DB,f'k1_{k}')
        read=geo_reader(v)
        geom.update({f['id']:normalize_geometry(read(f),k) for f in v.getFeatures()})
    for key,r in original.items():
        if key in MANUAL_ALIAS and MANUAL_ALIAS[key] in original:
            continue
        precision=r['geometry_detail'] or r['limitations'] or r['geo_status']
        units[key]=Unit(key,r['name'],'named_place',geom.get(key),r['geometry_source'],precision,r['scope'],r)
    for key,r in original.items():
        selected=MANUAL_ALIAS.get(key,key)
        aliases[key]=selected
        for part in r['source_ids'].split(' | '):
            for raw in part.partition(' ')[2].split(', '):
                if raw:
                    aliases.setdefault(raw,selected)
    aliases.update(MANUAL_ALIAS)
    for r in sql(T1,'SELECT * FROM t2_places'):
        key=aliases.get(r['place_id'],r['place_id'])
        if key not in units:
            units[key]=Unit(key,r['name'],'named_place',precision=r['precision'] or r['spatial_status'],
                            geometry_source=r['geometry_source'] or '')
        u=units[key]
        if u.geometry is not None or u.scope or not r['geometry_wkt']:
            continue
        if r['spatial_status'] not in ('одна ячейка','территория без точного участка','линия без точного участка'):
            continue
        g=from_wkt(r['geometry_wkt'])
        u.geometry=normalize_geometry(g,family(g))
        u.geometry_source=r['geometry_source'] or ref(T1,f"t2_places/{r['fid']}")
        u.precision=r['precision'] or r['spatial_status']
    # An interview/mental-map anchor may identify a compact object. Long sites
    # require an actual axis/contour, as indicated by the original map metadata.
    for table in ('local_interview_places','local_mental_map_places','local_interview_lines','local_mental_map_lines'):
        exists=sql(QUAL_DB,f'pragma table_info({table})')
        if not exists:
            continue
        v=layer(QUAL_DB,table)
        read=geo_reader(v)
        for f in v.getFeatures():
            r=fields(f)
            raw=r['place_key']
            key=aliases.get(raw,raw)
            g=read(f)
            if g is None or (family(g)=='point' and r['geo_method']=='named_lake_representative_anchor'):
                continue
            if family(g)=='point' and r['geo_status']!='mapped_anchor':
                continue
            if family(g)=='line' and r['geo_status']!='mapped_line':
                continue
            if key not in units:
                units[key]=Unit(key,r['place_name'],'named_place')
            u=units[key]
            if u.geometry is not None or u.scope:
                continue
            u.geometry=normalize_geometry(g,family(g))
            u.geometry_source=r['geo_source'] or ref(QUAL_DB,f'{table}/{f.id()}')
            u.precision=r['geo_note'] or r['geo_status']
    return units,aliases


def add_tourism(units,aliases):
    review_ids={r['id'] for r in csv_rows(TOUR/'source_M/Таблицы/Реестр_570.csv')}
    assert len(review_ids)==570
    mapping_audit=[]
    for raw,key in MANUAL_ALIAS.items():
        if key in units:
            mapping_audit.append(dict(raw_id=raw,object_id=key,match='содержательная сверка',
                 source=ref(K1/'Объекты.csv',f'{raw} | {key}'),
                 reason='Совпадение именованного объекта' if key!='german_switzerland' else
                 'Т1 называет то же именованное урочище, контур проверен в К1. Позиции пересчитаны по ID маршрута.'))
    def get(raw,name=''):
        key=aliases.get(raw,raw)
        if key and key not in units:
            units[key]=Unit(key,name or key,'named_place',precision='Нет проверенной пространственной привязки в К1 и Т2.')
        return units.get(key)
    for r in sql(T1,"SELECT * FROM program_position WHERE period='актуальный снимок'"):
        metric='O' if r['kind']=='официальное' else 'C'
        if r['status']=='вне территории':
            continue
        if r['status']=='неоднозначно' or r['role_in_program']=='состав не установлен':
            u=units.get(aliases.get(r['place_id'],r['place_id']))
            if u and not u.scope:
                u.uncertain[metric]='Программа называет объект неоднозначно или состав не раскрыт.'
            if r['original_name'] and 'Театр Камала' in r['original_name']:
                for candidate in ('kamal_old','kamal_new'):
                    if candidate in units:
                        units[candidate].uncertain['C']='C01: указан театр Камала без различения старого и нового зданий.'
            mapping_audit.append(dict(raw_id=r['stop_id'],object_id=u.object_id if u else '',match='неопределённая позиция',
                                      source=ref(T1,f"program_position/{r['fid']}"),reason=r['original_name']))
            continue
        u=get(r['place_id'],r['canonical_name'] or r['original_name'])
        if u:
            u.add(metric,r['program_id'],r['stop_id'],ref(T1,f"program_position/{r['fid']}"),
                  r['context'] or r['original_name'],r['role_in_program'],url=r['source_url'],period=r['period'])
    correction=json.loads((TOUR/'tables/Т2_Поправки.json').read_text(encoding='utf-8-sig'))
    outside={r['object_id'] for r in correction['excluded']}
    for r in sql(M_DB,'SELECT * FROM m_pair_index'):
        assert r['review_id'] in review_ids
        if r['object_id'] in outside:
            continue
        u=get(r['object_id'],r['object'])
        u.add('M',r['review_id'],str(r['fid']),ref(M_DB,f"m_pair_index/{r['fid']}"),
              r['quote'] or '',f"Проверенная пара отзыв–объект. Код {r['context']}.")
    for i,r in enumerate(csv_rows(CORRECTIONS),2):
        if r['action'].startswith('добавлена'):
            u=get(r['object_id'])
            assert r['review_id'] in review_ids
            u.add('M',r['review_id'],f'T2-QA-{i}',ref(CORRECTIONS,i),r['quote'],r['action'],url=r['url'])
    for r in sql(T1,'SELECT * FROM t2_confirmed_visits'):
        assert r['publication_id'] in review_ids
        if r['spatial_status']=='вне территории':
            continue
        u=get(r['place_id'],r['name'])
        if not u:
            continue
        u.add('V',r['publication_id'],r['evidence_id'],ref(T1,f"t2_confirmed_visits/{r['fid']}"),
              r['fragment'],r['rule'],url=r['source_url'],period=r['period'],
              exterior_only=r['exterior_only'])
        if r['publication_id'] not in u.ids('M'):
            u.add('M',r['publication_id'],r['evidence_id'],ref(T1,f"t2_confirmed_visits/{r['fid']}"),
                  r['fragment'],'В проверенном Т2 подтверждены посещение и адресат.',url=r['source_url'])
    for r in sql(T1,'SELECT * FROM qa_unresolved_evidence'):
        for raw in (r['normalized_place_id'],r['source_place_id']):
            u=units.get(aliases.get(raw,raw))
            if u and not u.scope and ('место не определено' in r['decision'] or 'адресат' in r['reason_category']):
                u.uncertain.setdefault('V','В Т2 есть возможный эпизод с неустановленным адресатом. Сохранены проверенные посещения.')
    for u in units.values():
        if not u.scope:
            continue
        for key in ('O','C','M','V'):
            u.uncertain.setdefault(key,'Указана широкая или неоднозначная область, объектный счёт не определён.')
    return mapping_audit


def add_resources(units,aliases,paths,audit,grid):
    # Compare named records by source ID, geometry and name. A place merely
    # containing a resource does not acquire that resource's field.
    names=defaultdict(set)
    osm=defaultdict(set)
    addresses=defaultdict(set)
    by_cell=defaultdict(set)
    for key,u in units.items():
        if u.scope or not u.geometry:
            continue
        names[name_key(u.name)].add(key)
        for oid in osm_ids(u.geometry_source):
            osm[oid].add(key)
        for h in grid.intersect(u.geometry):
            by_cell[h].add(key)

    explicit={
        'OKN-99':'lyadsky','node/6136469538':'smena','node/5545083523':'mishkin',
        'node/4511657890':'hermitage_museum','way/56255060':'gorky','relation/3873061':'park_millennium',
        'relation/14172354':'uritsky',
    }
    verified_arts={'node/11169395724','node/12059171728','way/61841974','way/70039081',
                   'way/97266117','way/100103432'}
    generic={'дом жилой','жилой дом','дом','здание','парк','сквер','сад','усадьба','памятник'}

    def matched(r,name,g,oid,location):
        raw_name=name_key(name)
        if oid in explicit and explicit[oid] in units:
            key=explicit[oid]
            anchor=units[key].geometry
            if anchor is not None and anchor.distance(g)<40:
                return key,'проверенная связь по конкретному реестровому ID'
        osm_keys=osm_ids(location)|({oid} if '/' in oid else set())
        id_hits=set().union(*(osm[k] for k in osm_keys))
        id_hits={key for key in id_hits if units[key].geometry.distance(g)<40}
        if len(id_hits)==1:
            return next(iter(id_hits)),'совпадение идентификатора исходной геометрии'
        same={key for key in names[raw_name] if units[key].geometry.distance(g)<65}
        if len(same)==1 and raw_name not in generic:
            return next(iter(same)),'совпадение именованного объекта и проверка положения'
        # Match a named building recorded both in the heritage register and in
        # the forming register when the normalized address is the same.
        addr=address_key(r.get('address'))
        addr_hits={key for key in addresses[addr] if units[key].geometry.distance(g)<18}
        if addr and len(addr_hits)==1 and not name_key(name).startswith(('могила','надгробие')):
            return next(iter(addr_hits)),'совпадение адреса и положения здания П1'
        return None,'самостоятельная реестровая единица'

    def address_key(address):
        txt=name_key(address)
        found=re.findall(r'([а-я]+(?:\s[а-я]+){0,2})\s+д?\s*(\d+[а-я]?)\b',txt)
        if not found:
            return ''
        street,num=found[-1]
        return re.sub(r'\b(?:ул|улица|казань|г|д)\b','',street).strip()+' '+num

    def park_name(name):
        return re.sub(r'^(?:лесопарк|парк|сад|сквер|цпкио)\s+(?:им\s+)?','',name_key(name))

    park_names=defaultdict(set)
    for key,u in units.items():
        if u.geometry is not None and not u.scope:
            park_names[park_name(u.name)].add(key)

    sources=[
        ('H',OLD_DB,'heritage_okn','record'),
        ('H',paths['heritage_forming_buildings'],'heritage_forming_buildings','record'),
        ('H',paths['heritage_forming'],'heritage_forming','record'),
        ('K',OLD_DB,'heritage_cultural_sites','osm_id'),
        ('G',paths['service_rest_areas'],'service_rest_areas','osm_id'),
    ]
    form_seen=set()
    for metric,db,table,id_col in sources:
        v=layer(db,table)
        read=geo_reader(v)
        for f in v.getFeatures():
            r=fields(f)
            oid=r[id_col]
            if oid in form_seen:
                continue
            if metric=='K' and r['kind'] not in ('museum','theatre','gallery') and oid not in verified_arts:
                continue
            name=r.get('name')
            g=read(f)
            if not name or g is None:
                continue
            g=normalize_geometry(g,family(g))
            if g is None:
                continue
            if metric=='H' and re.search(r'\b(?:утрачен[ао]?|снес[её]н[ао]?|разрушен[ао]?)\b',
                                         f"{name} {r.get('address','')}",re.I):
                audit.append(dict(raw_id=oid,object_id='',match='выведен из числа ресурсов',
                    source=ref(P1P4,f'{table}/{oid}'),reason='В записи П1 объект указан как утраченный или разрушенный.'))
                continue
            location=r.get('geometry_ref') or r.get('osm_url') or ''
            key,decision=matched(r,name,g,oid,location)
            if not key and metric=='G':
                candidates={k for k in park_names[park_name(name)] if units[k].geometry.distance(g)<15}
                if len(candidates)==1 and park_name(name) not in generic:
                    key=next(iter(candidates))
                    decision='совпадение названия рекреационного объекта и контура'
            src=ref(OLD_DB,f'{table}/{f.id()}') if db==OLD_DB else ref(P1P4,f'{table}/{oid}')
            if not key:
                key=f'{metric}:{oid}'
                label=f"{name} · {r['address']}" if r.get('address') else name
                u=units[key]=Unit(key,label,'named_place',g,location or src,
                    'контур реестрового объекта' if family(g)=='area' else 'реестровая точка объекта')
                # An unresolved near-name alias is flagged explicitly when it
                # could change a tourism count. Spatial proximity alone is ignored.
                for old_key in set().union(*(by_cell[h] for h in grid.intersect(g))):
                    old=units[old_key]
                    tokens=set(name_key(name).split())
                    other=set(name_key(old.name).split())
                    shared=(tokens&other)-{'дом','театр','музей','имени','им','г','ул','парк','старый','новый','казани','здание'}
                    # Compare strong name overlaps only when the observed object
                    # also lies at the same site.
                    compatible=(metric=='G' and family(old.geometry)=='area') or (metric in ('H','K') and family(old.geometry)!='line')
                    if compatible and len(shared)>=2 and len(shared)>=min(len(tokens),len(other))*.65 and old.geometry.distance(g)<35:
                        affected=[k for k in ('O','C','M','V') if old.ids(k)]
                        for k in affected:
                            u.uncertain[k]=f'Возможная, но не подтверждённая идентичность с {old.name} ({old_key}).'
                        if affected:
                            audit.append(dict(raw_id=oid,object_id=key,match='кандидат на сверку',
                                source=src,reason=f'{old_key}: {old.name}; {", ".join(affected)}'))
                for hit in grid.intersect(g):
                    by_cell[hit].add(key)
                for ident in osm_ids(location):
                    osm[ident].add(key)
                if name_key(name) not in generic:
                    names[name_key(name)].add(key)
            u=units[key]
            if oid.startswith('FORM-'):
                form_seen.add(oid)
            addr=address_key(r.get('address'))
            if addr and metric=='H':
                addresses[addr].add(key)
            u.add(metric,oid,oid,src,name,decision,url=r.get('source') or r.get('osm_url') or '',resource_geometry=location)
            audit.append(dict(raw_id=oid,object_id=key,match=decision,source=src,reason=u.name))
    mapped={r['raw_id'] for r in audit}
    for table in ('heritage_okn_register','heritage_forming_register'):
        for f in layer(paths[table],table).getFeatures():
            r=fields(f)
            oid=r['record']
            if oid in mapped or not r['name'] or re.search(r'\b(?:утрачен[ао]?|снес[её]н[ао]?|разрушен[ао]?)\b',
                                        f"{r['name']} {r.get('address','')}",re.I):
                continue
            key=f'H:{oid}'
            u=units[key]=Unit(key,r['name'],'named_place',precision='Объект есть в перечне П1. Проверенная геометрия в слое отсутствует.')
            src=ref(P1P4,f'{table}/{oid}')
            u.add('H',oid,oid,src,r['name'],'Реестровая запись без проверенной геометрии.',url=r.get('source'))
            for k in ('O','C','M','V'):
                u.uncertain[k]='Для сопоставления имен и адресов реестровой единицы недостаточно проверенных пространственных сведений.'
    for key,reason in RECREATION.items():
        if key in units and not units[key].evidence['G']:
            units[key].add('G',key,key,ref(K1/'Объекты.csv',key),units[key].name,reason)


def add_route_units(units):
    link_rows=sql(T1,'SELECT * FROM f3_links')
    sources=defaultdict(list)
    for r in sql(T1,'SELECT * FROM f3_link_sources'):
        sources[r['link_id']].append(r)
    geometries={}
    for tab in ('f3_routes','f3_archive_routes'):
        v=layer(T1,tab)
        read=geo_reader(v)
        for f in v.getFeatures():
            geometries[f['link_id']]=(normalize_geometry(read(f),'line'),tab,f.id())
    selected={r['node_id'] for r in sql(T1,'SELECT node_id FROM f3_node_audit WHERE selected=1')}
    # Node IDs require the endpoint to be the identified node, not a nearby
    # place or a different item (e.g. a square and a metro station).
    endpoints={'V01':('tukay_square','kremlin'),'V02':('kremlin','millennium_south_approach'),
               'V03':('kazanka_south_bank','kazanka_north_bank'),'V04':('tatderevnya','ekiyat'),
               'V05':('chasha','victorypark')}
    results=[]
    for r in link_rows:
        link=r['link_id']
        g,tab,fid=geometries.get(link,(None,'f3_links',r['fid']))
        ident=f'PATH:{link}'
        u=units[ident]=Unit(ident,r['name'],'route_section',g,ref(T1,f'{tab}/{fid}'),r['geometry_rule'])
        a,b=endpoints.get(link,('',''))
        has_a=int(a in selected) if a else None
        has_b=int(b in selected) if b else None
        two=int(a!=b) if a and b else None
        from model import and3
        checks=(has_a,has_b,two,1 if g is not None else 0,1 if sources[link] and g is not None else None)
        u.result['LINK']=and3(*checks)
        results.append(dict(object_id=ident,link_id=link,node_A=a,node_B=b,from_place=r['from_place'],to_place=r['to_place'],
                            identified_node_A=has_a,identified_node_B=has_b,distinct_nodes=two,spatially_defined_connection=checks[3],
                            connection_supported_by_existing_spatial_analysis=checks[4],LINK=u.result['LINK'],
                            source=u.geometry_source,precision=r['geometry_rule']))
        for metric in ('O','C','M','V'):
            u.uncertain[metric]='Полный сопоставимый адресный массив для этого участка отсутствует.'
        for s in sources[link]:
            source=ref(T1,f"f3_link_sources/{s['fid']}")
            if s['source_type']=='отзыв' and g is not None:
                for metric in ('M','V'):
                    u.add(metric,s['source_id'],s['record_id'],source,s['description'],r['geometry_rule'],url=s['source_url'])
                    u.uncertain.pop(metric,None)
            elif s['source_type'].startswith('официальная архивная') and g is not None:
                u.add('O',s['source_id'],s['record_id'],source,s['description'],r['geometry_rule'],url=s['source_url'],period='архив')
                u.uncertain.pop('O',None)
    return results


def restriction_actions(text):
    compact=re.sub(r'\s+',' ',text).strip()
    marker=re.search(r'запрещ(?:ается|аются)\s*:?\s*',compact,re.I)
    if marker:
        tail=compact[marker.end():]
    elif compact.startswith('6.1.'):
        tail=compact[4:].strip()
    else:
        return ''
    # Preserve the verbatim first action and its exception when it is in the
    # same clause. The entire restriction text remains attached to the record.
    tail=re.sub(r'^(?:[\d.]+\s+|[-–—•]\s*)+','',tail)
    clause=re.split(r';|\.\s+(?=\d|[А-Я])',tail,maxsplit=1)[0].strip()
    return clause if len(clause)>12 else ''


def add_restrictions(units):
    rows=[]
    def record(u,kind,source_id,action,profile,status,reason,source,excerpt='',**extra):
        u.result[kind]=status
        u.uncertain.setdefault(kind,reason)
        evidence=u.geometry_source if u.geometry is not None else ''
        rows.append(dict(restriction_type=kind,source_id=source_id,object_id=u.object_id,
            affected_object_or_connection=u.name,affected_action=action,user_profile=profile,
            affected_geometry=evidence,verification_status=status,reason=reason,source=source,excerpt=excerpt,**extra))
        if status==1:
            u.add(kind,source_id,source_id,source,excerpt,reason,action=action,profile=profile)

    for table in ('heritage_okn_territories','heritage_protection_zones'):
        v=layer(OLD_DB,table)
        read=geo_reader(v)
        for f in v.getFeatures():
            r=fields(f)
            key=r['border_ref']
            ident=f'REGIME:{key}'
            source=ref(OLD_DB,f'{table}/{f.id()}')
            g=normalize_geometry(read(f),'area')
            u=units[ident]=Unit(ident,r['name'],'restriction_site',g,source,'граница режима по реестровому контуру')
            excerpt=r['restrictions'] or ''
            action=restriction_actions(excerpt)
            status=1 if g is not None and r['legal_doc'] and action else None
            reason='В реестровой записи есть документ, граница и перечень ограничиваемых действий.' if status else (
                'Для этого контура не удалось установить конкретное действие или основание из текста режима.')
            record(u,'DOCUMENTED_REGIME',key,action,'инициатор указанного преобразования',status,reason,source,excerpt,
                   legal_doc=r['legal_doc'],legal_source=r['lookup'] or r['source'],resource_record_ids=r['record_links'],
                   has_document=int(bool(r['legal_doc'])),geometry_verified=int(g is not None),action_defined=int(bool(action)))

    for table in ('barrier_points','barrier_lines','barrier_water'):
        v=layer(OLD_DB,table)
        read=geo_reader(v)
        for f in v.getFeatures():
            r=fields(f)
            cat=r.get('category') if table!='barrier_water' else 'water'
            if table!='barrier_water' and cat not in ('gate','steps','rail','fence'):
                continue
            foot,access,wheel=r.get('foot'),r.get('access'),r.get('wheelchair')
            if cat=='gate' and foot not in ('no','private','permit','yes','designated','permissive') and access not in ('no','private','permit'):
                continue
            if cat=='fence' and foot not in ('no','private','permit') and access not in ('no','private','permit'):
                continue
            if cat=='rail' and (r['bridge'] not in (None,'no') or r['tunnel'] not in (None,'no') or r['layer_z'] not in (None,'','0')):
                continue
            oid=r.get('osm_id') or f'{table}:{f.id()}'
            ident=f'{cat.upper()}:{oid}'
            if ident in units:
                continue
            source=ref(OLD_DB,f'{table}/{f.id()}')
            g=read(f)
            g=normalize_geometry(g,family(g))
            if g is None:
                continue
            u=units[ident]=Unit(ident,r.get('name') or r.get('type_name') or 'Водная поверхность',
                                 'restriction_site',g,source,'точка конкретного прохода' if cat=='gate' else 'геометрия препятствия')
            extra=dict(osm_url=r.get('osm_url'),foot=foot,access=access,wheelchair=wheel,ramp=r.get('ramp'),
                       profile_checked=1,physical_obstacle=1,alternatives_checked=None,network_segment_checked=None,
                       necessary_connection=None,detour_minutes=None)
            if cat=='gate':
                explicit=foot in ('no','private','permit')
                pedestrian_open=foot in ('yes','designated','permissive')
                inconsistent=explicit and wheel in ('yes','designated')
                state=0 if pedestrian_open else 1 if explicit and not inconsistent else None
                actions={'no':'пеший проход через эти ворота','private':'пеший проход через эти ворота без разрешения владельца',
                         'permit':'пеший проход через эти ворота без пропуска'}
                reason=('П4 фиксирует явный режим foot для конкретного прохода.' if state==1 else
                        'Пешеходный доступ к этому проходу разрешён отдельным тегом foot.' if state==0 else
                        'Явный пешеходный режим отсутствует или противоречит wheelchair. Тег access требует уточнения по способу движения.')
                record(u,'ACCESS_RESTRICTION',oid,actions.get(foot,'пеший проход через эти ворота'),
                       'пешеход без специального разрешения',state,reason,source,**extra)
            elif cat=='steps':
                ramp=r.get('ramp')
                state=0 if wheel=='yes' and ramp in ('yes','separate') else None
                record(u,'ACCESSIBILITY_RESTRICTION',oid,'проезд на кресле-коляске на рассматриваемом подходе',
                       'пользователь кресла-коляски',state,
                       'Для самой линии отмечен пригодный пандус и wheelchair=yes.' if state==0 else
                       'Лестница зафиксирована. Нужный доступ, входы и доступные альтернативы по материалам П2–П4 не установлены.',
                       source,**extra)
                u.result['CONNECTION_BREAK']=0 if foot in ('yes','designated','permissive') else None
            elif cat=='fence':
                record(u,'ACCESS_RESTRICTION',oid,'пеший проход через ограждение','пешеход',None,
                       'Тег ограждения без проверки калитки, перехода или разрешённого подхода.',source,**extra)
            else:
                record(u,'CONNECTION_BREAK',oid,'пешеходная связь между конкретными точками','пешеход',None,
                       'Контур воды проверен. Берег и разрешённые переходы рассматриваются по конкретной связи.' if cat=='water' else
                       'Линия железной дороги известна. Не установлена необходимая связь и не проверены разрешённые переходы.',
                       source,**extra)
    for e in csv_rows(K1/'Свидетельства.csv'):
        actions={
            '33ab32260d23ed69':('подъём на смотровую площадку','Закрытие на ремонт в описанный период. Геометрия затронутого входа или площадки отсутствует.'),
            'c2a0d585a6121381':('подъём на смотровую площадку','Закрытие на реставрацию в описанный период. Геометрия площадки отсутствует.'),
            'fc3426812c09a5b6':('вход в ЗАГС без участия в церемонии','Отказ во входе в описанную субботу. Геометрия соответствующего входа и продолжительность режима не установлены.'),
            '29064078e93cb8d5':('вход внутрь дворца','Зафиксирован закрытый вход в эпизоде. Границы действующего режима и условия для других пользователей не установлены.'),
            'c021cd55eeba0cd3':('вход через упомянутые ворота Кремля','Закрытые ворота описаны, конкретный проход не опознан в пространственном слое.'),
            'c263d25768ed1e48':('посещение башни Сююмбике изнутри','Отзыв описывает осмотр только снаружи. Действующий режим входа независимо не подтверждён.'),
            'faef614cef068cb7':('посещение башни Сююмбике изнутри','Автор описывает закрытый вход. Постоянство и время действия режима по Т4 не установлены.'),
        }
        if e['metric']!='T4N' or e['status']!='проверено' or e['entity_id'] not in actions:
            continue
        action,reason=actions[e['entity_id']]
        original=units[e['id']]
        key=f"ACCESS:T4:{e['entity_id']}"
        u=units[key]=Unit(key,original.name,'restriction_site',precision=reason)
        record(u,'ACCESS_RESTRICTION',e['entity_id'],action,'посетитель',None,reason,e['source'],e['excerpt'],
               related_object_id=original.object_id,scope_time='эпизод из отзыва')
    bridge=units.get('PATH:V03')
    if bridge and bridge.geometry is not None and len(bridge.ids('V'))>=2:
        source=bridge.geometry_source
        reports=' | '.join(e['source'] for e in bridge.evidence['V'])
        carriageways=sql(OLD_DB,"SELECT osm_id,foot FROM barrier_lines WHERE name='мост Миллениум'")
        if carriageways and all(r['foot']=='no' for r in carriageways):
            u=units['CHECK:V03']=Unit('CHECK:V03','Пешая связь через мост «Миллениум»','restriction_site',
                bridge.geometry,source,'подтверждённая ось моста, сторона пешего прохода не уточнена')
            record(u,'CONNECTION_BREAK','V03','пеший переход между южным и северным берегами Казанки',
                'обычный пешеход',0,'Два источника Т3 подтверждают полный пеший переход. foot=no относится к двум автомобильным линиям П4.',
                source+' | '+reports,necessary_connection=1,network_segment_checked=1,
                bridge_roadway_ids=' '.join(r['osm_id'] for r in carriageways),
                scope_time='описанные прохождения; текущий режим не проверялся')
    return rows
