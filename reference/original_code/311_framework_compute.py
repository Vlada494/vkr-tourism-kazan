from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json, math, shutil, sqlite3

from qgis.core import *
import build as common
from revised_compute import components, make_neighbors, spatial

ROOT=Path('outputs/NIR-3-Framework')
GIS=ROOT/'01_QGIS'
TABLES=ROOT/'02_Таблицы'
MAPS=ROOT/'03_Карты'
WORK=Path('work/framework')
INPUT=Path('outputs/NIR-3-T2')
SOURCE=INPUT/'01_QGIS/tourism_series.gpkg'
DATA=GIS/SOURCE.name
BASE=GIS/'osm_full_context.gpkg'
PROJECT=GIS/'Казань_НИР3_Т1–Т3.qgz'
OFF='официальное'
COM='коммерческое'
SITES=('irecommend','otzovik','tourister')
TYPES=('Недостаточно сведений','Только посещения','Только предложение','Посещения и предложение')
EXCLUDE=('неоднозначная идентификация','вне Казани')
CURRENT='актуальный снимок'
METRO_TUKAY={'tukay_square','metro_tukay','koltso','fountain_clock'}
RIVIERA={'rivera','water_riviera','hotel_riviera','wheel'}
KREMLIN={'kremlin','kremlin_gate','kreml_kazan','tainitskaya','spass_tower','islam_museum','hermitage_museum','natural','cannon','pres_palace','syuyumbike','annunciation','kulsharif','spirit_warrior'}
ALIASES={
 'KZN_OFF_44c8ba7f60c1':'tatderevnya', 'KZN_OFF_526b981c5748':'kamal_old',
 'KZN_OFF_39496d6418d0':'zoo_generic', 'illusion':'giant_house',
}
FAMILIES={'tukay':METRO_TUKAY,'rivera':RIVIERA,'kremlin':KREMLIN}
NAMES={'tukay':'Площадь Габдуллы Тукая и ТРК «Кольцо»','rivera':'Комплекс «Ривьера»',
       'bogorod':'Казанский Богородицкий монастырь','giant_house':'Аттракционы на Баумана, 17',
       'epiphany':'Богоявленский собор и колокольня'}
FAMILIES['epiphany']={'epiphany','bell_tower'}
LABELS={'kremlin':'Казанский Кремль','baumana':'Улица Баумана','kremlin_bank':'Кремлёвская набережная',
        'chasha':'Центр семьи «Казан»','allreligions':'Храм всех религий','kulsharif':'Мечеть Кул-Шариф',
        'metro_amet':'Метро «Аметьево»'}


def normalize(text):
    return common.norm(text)


def grouped(place_id,places):
    key=ALIASES.get(place_id,place_id)
    for family,members in FAMILIES.items():
        if key in members:
            return family
    for _ in range(7):
        parent=places.get(key,{}).get('parent_place_id')
        if not parent or parent in {'baumana','kremlin_bank','st_slaboda','kaban_bank','kaban'}:
            return key
        key=ALIASES.get(parent,parent)
        for family,members in FAMILIES.items():
            if key in members:
                return family
    raise ValueError(place_id)


def q(values,quantile):
    ordered=sorted(v for v in values if v>0)
    return ordered[math.ceil(quantile*len(ordered))-1]


def prepare():
    for path in (ROOT,GIS,TABLES,MAPS,WORK):
        path.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(SOURCE,DATA)
    shutil.copyfile(next((INPUT/'01_QGIS').glob('*.qgz')),PROJECT)
    if not (GIS/'osm_t1_context.gpkg').exists():
        shutil.copyfile(INPUT/'01_QGIS/osm_t1_context.gpkg',GIS/'osm_t1_context.gpkg')
    for dirname,target in [('04_База','04_База'),('02_Таблицы','05_Таблицы_Т2')]:
        shutil.copytree(INPUT/dirname,ROOT/target,dirs_exist_ok=True)


def database():
    d=common.ro(SOURCE)
    pubs={r['publication_id']:dict(r) for r in d.execute('select * from t2_publications')}
    visits=[dict(r) for r in d.execute('select * from t2_confirmed_visits')]
    ev=[dict(r) for r in d.execute('select * from t2_evidence')]
    offers=[dict(r) for r in d.execute('select * from program_position where period=?',(CURRENT,))]
    by_place=defaultdict(dict)
    by_cell=defaultdict(dict)
    by_exact=defaultdict(set)
    broad=defaultdict(set)
    for r in visits:
        k,p=r['place_id'],r['publication_id']
        assert p not in by_place[k]
        by_place[k][p]=r
        if h:=r['hex_id']:
            by_exact[k].add(p)
            by_cell[h][p]=r['platform']
        else:
            broad[r['spatial_status']].add(p)
    assert len(pubs)==570
    csv_t2={(r['hex_id'],r['publication_id']) for r in d.execute('select * from t2_hex_members')}
    assert csv_t2=={(h,p) for h,records in by_cell.items() for p in records} and len(csv_t2)==251
    assert {h:len(records) for h,records in by_cell.items()}==dict(d.execute('select hex_id,reviews_n from t2_hex where reviews_n>0'))
    in_city={r['publication_id'] for r in visits if r['spatial_status'] not in EXCLUDE}
    exact=set().union(*(set(rs) for rs in by_cell.values()))
    audit=[]
    for key in ('kremlin','baumana','kulsharif','kremlin_bank','allreligions','farmers','chasha'):
        a=by_place[key]
        p=d.execute('select * from t2_places where place_id=?',(key,)).fetchone()
        h=p['hex_id']
        assert len(a)==p['reviews_n']
        audit.append(dict(place_id=key,name=p['name'],review_n=len(a),exact_for_place=len(by_exact[key]),
            reviews_with_any_exact=len(set(a)&exact),hex_id=h,r_hex=len(by_cell.get(h,{})),spatial_status=p['spatial_status'],
            precision=p['precision'],geometry_source=p['geometry_source']))
    assert [r['review_n'] for r in audit[:5]]==[156,124,52,32,23]
    assert [r['exact_for_place'] for r in audit[:5]]==[0,0,52,0,23]
    audit_sum=dict(corpus=len(pubs),city=len(in_city),exact=len(exact),wide=len(broad['территория без точного участка']),
                   ambiguous=sum(r['ambiguous_n']>0 for r in pubs.values()),without_geom=len(broad['без надёжной геометрии']),
                   no_city=len(pubs)-len(in_city),active_hex=len(by_cell),pairs=len(csv_t2),
                   no_place=sum(r['classification']=='посещение конкретного места не подтверждено' for r in pubs.values()),
                   exclusive=Counter(r['classification'] for r in pubs.values()))
    assert (audit_sum['city'],audit_sum['exact'],audit_sum['wide'],audit_sum['active_hex'])==(342,174,273,40)
    official=defaultdict(set)
    commercial=defaultdict(set)
    current={OFF:official,COM:commercial}
    for r in offers:
        if r['hex_id']:
            current[r['kind']][r['hex_id']].add(r['program_id'])
    for r in d.execute('select hex_id,official_n,commercial_n from hex_metrics'):
        h=r['hex_id']
        assert (len(official.get(h,())),len(commercial.get(h,())))==(r['official_n'],r['commercial_n']),h
    source_summary={k:{'cards':len({r['program_id'] for r in offers if r['kind']==k}),
        'with_hex':len({r['program_id'] for r in offers if r['kind']==k and r['hex_id']}),
        'hexes':len(data),'max':max(map(len,data.values()))} for k,data in current.items()}
    return d,pubs,visits,ev,offers,by_cell,official,commercial,audit,audit_sum,source_summary


def nearby(layer,box):
    return layer.getFeatures(QgsFeatureRequest().setFilterRect(box))


def valid(g):
    return g if g.isGeosValid() else g.makeValid()


def verified_edges(geoms,coords,vectors,keys):
    adj=make_neighbors(geoms,coords,vectors,keys)
    network=common.layer(BASE,'streets')
    water=common.layer(BASE,'water')
    closed=common.layer(BASE,'closed')
    gates=common.layer(BASE,'gates')
    graph=defaultdict(set)
    rows=[]
    for a,b in sorted({tuple(sorted((a,b))) for a,rs in adj.items() for b in rs}):
        left,right=geoms[a],geoms[b]
        side=QgsGeometry(left.constGet().boundary()).intersection(right.buffer(.008,2))
        rect=side.boundingBox()
        rect.grow(7)
        waters=[valid(f.geometry()) for f in nearby(water,rect)]
        restricted=[valid(f.geometry()) for f in nearby(closed,rect)]
        gates_near=[f.geometry() for f in nearby(gates,rect)]
        proofs=[]
        blocked_water=blocked_private=0
        for f in nearby(network,rect):
            foot,access=str(f['foot']),str(f['access'])
            explicit=foot in {'yes','designated','permissive'}
            if foot in {'no','private'} or access in {'private','no'} and not explicit:
                continue
            if f['kind']=='arterial' and not explicit:
                continue
            g=f.geometry()
            if not g.intersects(side) or g.intersection(left).length()<2 or g.intersection(right).length()<2:
                continue
            hit=g.intersection(side.buffer(.25,3))
            if hit.isEmpty():
                continue
            bridge=str(f['bridge']) not in ('NULL','None','','no')
            if not bridge and any(w.intersects(hit) for w in waters):
                blocked_water+=1
                continue
            if any(o.intersects(hit) for o in restricted) or any(o.distance(hit)<4 for o in gates_near):
                blocked_private+=1
                continue
            proofs.append(str(f['osm_id']))
        if proofs:
            graph[a].add(b)
            graph[b].add(a)
        rows.append(dict(hex_a=a,hex_b=b,shared_m=round(side.length(),2),walkable=int(bool(proofs)),
            osm_paths='|'.join(sorted(set(proofs))),water_intersects=int(any(w.intersects(side) for w in waters)),
            closed_intersects=int(any(o.intersects(side) for o in restricted)),paths_blocked_by_water=blocked_water,
            paths_blocked_by_access=blocked_private,rule='Общая сторона и пешеходно допустимая линия OSM через обе ячейки' if proofs else 'Переход по общей стороне не подтверждён сетью'))
    return graph,adj,rows


def measures(group,rs,off,com):
    return (len(set().union(*(set(rs.get(h,{})) for h in group))),len(group),
            len(set().union(*(off.get(h,set()) for h in group))),len(set().union(*(com.get(h,set()) for h in group))))


def groups_for(rs,off,com,graph,t,proposal='любое'):
    qualifies={
        'любое':lambda h:bool(off.get(h) or com.get(h)),
        'официальное':lambda h:bool(off.get(h)),
        'коммерческое':lambda h:bool(com.get(h)),
        'оба':lambda h:bool(off.get(h) and com.get(h)),
        'без фильтра':lambda h:True,
    }[proposal]
    ids={h for h,ps in rs.items() if len(ps)>=t and qualifies(h)}
    return sorted(components(ids,graph),key=lambda g:(len(g)<2, -measures(g,rs,off,com)[0],-len(g),g[0]))


def concentrations(by_cell,off,com,adj,graph,evidence,exterior):
    threshold=q(map(len,by_cell.values()),.75)
    baseline=groups_for(by_cell,off,com,graph,threshold)
    print('threshold',threshold,'baseline',[(g,measures(g,by_cell,off,com)) for g in baseline],flush=True)
    assert baseline and len(baseline[0])>=2
    core=set(baseline[0])
    contemporary=defaultdict(dict)
    for r in evidence:
        if r['hex_id'] and r['visit_start'] and r['visit_end'] and '2024-01-01'<=r['visit_start']<=r['visit_end']<='2026-11-11':
            contemporary[r['hex_id']][r['publication_id']]=r['platform']
    specs=[]
    for t in (1,2,3,4,5,6,7,8,10,13):
        specs.append(('полный корпус',t,'любое',by_cell,graph))
    for kind in ('официальное','коммерческое','оба','без фильтра'):
        specs.append(('полный корпус',threshold,kind,by_cell,graph))
    specs.append(('смежность без проверки барьеров',threshold,'любое',by_cell,adj))
    for site in SITES:
        rs={h:{pid:s for pid,s in ps.items() if s!=site} for h,ps in by_cell.items()}
        for t in sorted({3,threshold,7,q(map(len,rs.values()),.75)}):
            specs.append(('без '+site,t,'любое',rs,graph))
    specs.extend([('без наружных подходов',threshold,'любое',exterior,graph),
                  ('только эпизоды 2024–2026',threshold,'любое',contemporary,graph),
                  ('только эпизоды 2024–2026',2,'любое',contemporary,graph)])
    sensitivity=[]
    scenario_cells=[]
    for index,(name,t,typ,rs,adjacency) in enumerate(specs,1):
        groups=groups_for(rs,off,com,adjacency,t,typ)
        cluster=[group for group in groups if len(group)>1]
        first=set(cluster[0]) if cluster else set()
        row=dict(test_id=f'S{index:02}',scenario=name,r_min=t,offer_filter=typ,
                 selected_hex=sum(map(len,groups)),clusters=len(cluster),singles=sum(len(g)==1 for g in groups),
                 cluster_sizes='|'.join(str(len(g)) for g in cluster),primary_hex=len(first),
                 primary_reviews=measures(first,rs,off,com)[0],intersection_with_core=len(first&core),
                 jaccard=round(len(first&core)/len(first|core),3),primary_ids='|'.join(sorted(first)),all_groups=common.j(groups))
        sensitivity.append(row)
        for rank,group in enumerate(groups,1):
            for h in group:
                scenario_cells.append(dict(test_id=row['test_id'],hex_id=h,rank=rank,group_size=len(group),reviews_n=len(rs[h])))
    print('Sensitivity',[(r['scenario'],r['r_min'],r['offer_filter'],r['cluster_sizes'],r['primary_reviews'],r['jaccard']) for r in sensitivity],flush=True)
    return threshold,baseline,sensitivity,scenario_cells,contemporary


def geometry_catalog(d):
    shapes={}
    for table in ('places_points','places_lines','places_areas','t2_points','t2_wide_lines','t2_wide_areas','t2_compact_areas'):
        for r in d.execute(f'select place_id,geom from {table}'):
            geom=common.qgeom(r['geom'])
            if not geom.isEmpty():
                shapes[r['place_id']]=geom
    return shapes


def node_tables(d,visits,offers,shapes):
    places={r['place_id']:dict(r) for r in d.execute('select * from gazetteer')}
    for r in d.execute('select * from t2_places'):
        if r['place_id'] not in places:
            places[r['place_id']]=dict(r,canonical_name=r['name'])
    visit_groups=defaultdict(list)
    offer_groups=defaultdict(list)
    for r in visits:
        if r['spatial_status'] not in EXCLUDE:
            visit_groups[grouped(r['place_id'],places)].append(r)
    for r in offers:
        if r['place_id'] and r['status'] not in ('вне территории','неоднозначно'):
            offer_groups[grouped(r['place_id'],places)].append(r)
    minimum=max(5,q((len({r['publication_id'] for r in rows}) for rows in visit_groups.values()),.85))
    rows=[]
    grounds=[]
    spatial=[]
    node_sensitivity=[]
    for key,vs in visit_groups.items():
        ps={r['publication_id']:r['platform'] for r in vs}
        n=len(ps)
        pcount=Counter(ps.values())
        prog={typ:{r['program_id'] for r in offer_groups[key] if r['kind']==typ} for typ in (OFF,COM)}
        label=NAMES.get(key,LABELS.get(key,places.get(key,{}).get('canonical_name',key)))
        anchor={'rivera':'water_riviera','tukay':'metro_tukay'}.get(key,key)
        g=shapes.get(anchor)
        compact=bool(g and (g.type()==Qgis.GeometryType.Point or g.type()==Qgis.GeometryType.Polygon and
                           math.hypot(g.boundingBox().width(),g.boundingBox().height())<=900))
        robust=n-max(pcount.values())
        include=(n>=minimum and robust>=2 and any(prog.values()) and compact)
        reasons=[]
        if n<minimum: reasons.append(f'менее {minimum} отзывов')
        if robust<2: reasons.append('менее 2 отзывов после исключения крупнейшей платформы')
        if not any(prog.values()): reasons.append('нет в актуальном предложении')
        if not compact: reasons.append('нет компактной подтверждённой геометрии')
        if key in ('baumana','kremlin_bank'):
            reasons=['Протяжённое место; в каркасе показан подтверждённый участок оси']
        if include:
            reasons=['Повторяемость на нескольких платформах, актуальное предложение и компактная геометрия']
        rec=dict(node_id=key,name=label,selected=int(include),reviews_n=n,exact_reviews_n=len({r['publication_id'] for r in vs if r['hex_id']}),
            only_broad_reviews_n=len(set(ps)-{r['publication_id'] for r in vs if r['hex_id']}),platforms_n=len(pcount),minimum_without_platform=robust,
            official_n=len(prog[OFF]),commercial_n=len(prog[COM]),irecommend=pcount['irecommend'],otzovik=pcount['otzovik'],tourister=pcount['tourister'],
            anchor_place=anchor,anchor_type='внутренняя точка контура' if compact and g.type()==Qgis.GeometryType.Polygon else 'опорная точка' if compact else 'нет',
            member_place_ids='|'.join(sorted({r['place_id'] for r in vs}|{r['place_id'] for r in offer_groups[key]})),
            reason=', '.join(reasons))
        rows.append(rec)
        for scenario,v,t in [('полная объектная база',vs,minimum),('только точные ячейки',[r for r in vs if r['hex_id']],minimum),
            *[(f'без {site}',[r for r in vs if r['platform']!=site],minimum) for site in SITES],
            *[('проверка порога',vs,t) for t in (4,6,7)]]:
            ss={r['publication_id']:r['platform'] for r in v}
            ns=len(ss)
            balance=ns-max(Counter(ss.values()).values(),default=0)
            retained=int(ns>=t and (len(set(ss.values()))>=1 if scenario.startswith('без ') else balance>=2) and bool(any(prog.values())) and compact)
            node_sensitivity.append(dict(node_id=key,scenario=scenario,r_min=t,review_n=ns,min_after_platform=balance,selected=retained))
        if include:
            p=g.pointOnSurface() if g.type()==Qgis.GeometryType.Polygon else g
            spatial.append((p,rec))
        for r in vs:
            grounds.append(dict(node_id=key,source_type='отзыв',place_id=r['place_id'],source_id=r['publication_id'],
                evidence_id=r['evidence_id'],source_url=r['source_url'],text=r['fragment'],hex_id=r['hex_id'],source_period=r['period']))
        for r in offer_groups[key]:
            grounds.append(dict(node_id=key,source_type=r['kind'],place_id=r['place_id'],source_id=r['program_id'],
                evidence_id=r['stop_id'],source_url=r['source_url'],text=r['program_title'],hex_id=r['hex_id'],source_period=r['snapshot_date']))
    rows.sort(key=lambda r:(-r['selected'],-r['reviews_n'],r['node_id']))
    print('Nodes min',minimum,'candidates',[(r['node_id'],r['reviews_n'],r['minimum_without_platform'],r['official_n'],r['commercial_n'],r['selected']) for r in rows[:32]],flush=True)
    return minimum,rows,grounds,spatial,places,node_sensitivity


ROUTE_REFS={
    'V01':['ad3e98d75eb33945:M0003'],
    'V02':['c7af430c1a3d22cf:M0012'],
    'V03':['885f43a7c03d4e33:M0012','82ac0a63a9cc5deb:M0026'],
    'V04':['82ac0a63a9cc5deb:M0021'],
    'V05':['4ae2ecd6c1610eec:M0102','4f02efa78d5f568c:M0038'],
}
SHORE_WAYS=('way/294457663','way/345344521')
SHORE_SOURCE='https://go.kzn.ru/places/kremlevskaia-nabereznaia'


def multipart(lines):
    output=QgsGeometry.fromMultiPolylineXY([line.asPolyline() for line in lines])
    assert not output.isEmpty()
    return output


def routes(d,offers,places):
    old={r['segment_id']:dict(r) for r in d.execute('select * from documented_segments')}
    records={r['evidence_id']:dict(r) for r in d.execute('select * from mention_register')}
    newer={r['evidence_id']:dict(r) for r in d.execute('select * from t2_evidence')}
    road=common.ro(BASE)
    ways={r['osm_id']:common.qgeom(r['geom']) for r in road.execute('select * from streets where osm_id in (?,?)',SHORE_WAYS)}
    assert set(ways)==set(SHORE_WAYS)
    lines=[ways[k] for k in SHORE_WAYS]
    assert lines[0].distance(lines[1])<1,lines[0].distance(lines[1])
    shore=multipart(lines)
    figure=[]
    link_rows=[]
    proofs=[]
    spec=[('V01','Улица Баумана','Площадь Габдуллы Тукая','Казанский Кремль',common.qgeom(old['R:'+ROUTE_REFS['V01'][0]]['geom']),
           'Оси улицы в сохранённом слое НИР-3. Граница от метро «Площадь Тукая» до подхода к Кремлю ориентировочная. Разрывы исходных линий сохранены.'),
          ('V02','Кремлёвская набережная','Кремль, выход к набережной','Южный подход к мосту Миллениум',shore,
           'Смежные береговые дорожки OSM way/294457663 и way/345344521. Оси отображают описанный коридор прогулки. Конкретная дорожка, начало и конец шага неизвестны.'),
          ('V03','Мост Миллениум','Южный берег Казанки','Северный берег Казанки',common.qgeom(old['R:'+ROUTE_REFS['V03'][0]]['geom']),
           'Оси существующего моста из слоя НИР-3. Сторона прохода и траектории за пределами моста неизвестны.'),
          ('V04','Туган Авылым → театр кукол «Экият»','Туган Авылым','Театр кукол «Экият»',None,'Прямое свидетельство о переходе. Улицы и траектория не названы.'),
          ('V05','Центр семьи «Казан» → Парк Победы','Центр семьи «Казан»','Парк Победы',None,'Прямые свидетельства о переходе. В одном отзыве оценено расстояние, трасса не названа.')]
    for k,label,a,b,g,why in spec:
        refs=ROUTE_REFS[k]
        rows=[newer.get(ref) or records[ref] for ref in refs]
        mode='описанное перемещение · ось' if g is not None else 'описанное перемещение · концы'
        row=dict(link_id=k,name=label,from_place=a,to_place=b,category=mode,on_main=int(g is not None),sources_n=len({r['publication_id'] for r in rows}),
                 geometry_rule=why,periods='|'.join(sorted({r.get('period') or r.get('time_slice') or 'недатированный' for r in rows})))
        link_rows.append(row)
        if g is not None:
            figure.append((g,row))
        for eid,r in zip(refs,rows):
            proofs.append(dict(link_id=k,source_type='отзыв',record_id=eid,source_id=r['publication_id'],source_url=r['source_url'],
                description=r.get('fragment') or r.get('quote'),date_from=r.get('visit_start') or r.get('date_start'),date_to=r.get('visit_end') or r.get('date_end')))
    archived=[]
    for r in d.execute('select * from route_evidence'):
        code=r['segment_id']
        if not code.startswith(('O','C')):
            continue
        cat='официальная архивная опубликованная линия' if code in old else 'коммерческое описание без трассы' if code.startswith('C') else 'официальное описание без трассы'
        row=dict(link_id=code,name=r['label'],from_place=None,to_place=None,category=cat,on_main=0,sources_n=1,
                 geometry_rule=r['geometry_rule'],periods='архив' if '@archive' in code else CURRENT)
        link_rows.append(row)
        if code in old:
            archived.append((common.qgeom(old[code]['geom']),row))
        proofs.append(dict(link_id=code,source_type=cat,record_id=code,source_id=code.split('@')[0],source_url=r['source_url'],
                           description=r['quote'] or r['label'],date_from=None,date_to=None))
    sequences=[]
    by_version=defaultdict(list)
    for r in offers:
        if r['program_order'] is not None:
            by_version[r['version_id']].append(r)
    for version,rs in sorted(by_version.items()):
        rs.sort(key=lambda r:r['program_order'])
        for a,b in zip(rs,rs[1:]):
            if b['program_order']!=a['program_order']+1:
                continue
            sequences.append(dict(version_id=version,program_id=a['program_id'],kind=a['kind'],from_stop=a['stop_id'],to_stop=b['stop_id'],
                from_name=a['canonical_name'] or a['original_name'],to_name=b['canonical_name'] or b['original_name'],
                from_node=grouped(a['place_id'],places) if a['place_id'] else None,to_node=grouped(b['place_id'],places) if b['place_id'] else None,
                source_url=a['source_url'],geometry='порядок остановок, трасса отсутствует'))
    return figure,archived,link_rows,proofs,sequences,shore


def cell_data(geoms,rs,off,com,modern,graph,parts):
    strong=set(parts[0])
    secondary_threshold=q(map(len,rs.values()),.50)
    secondary=[p for p in groups_for(rs,off,com,graph,secondary_threshold) if len(p)>1 and not (strong&set(p))]
    cluster_rows=[]
    distribution=[]
    status_by_hex={}
    for i,g in enumerate([parts[0]]+secondary,1):
        key='ядро' if i==1 else 'дополнительная концентрация'
        totals=measures(g,rs,off,com)
        cluster_rows.append((QgsGeometry.unaryUnion([geoms[h] for h in g]),dict(cluster_id=i,status=key,
            name='Казанский Кремль и Национальный музей' if i==1 else 'Южная часть улицы Баумана',hex_n=len(g),reviews_n=totals[0],
            official_n=totals[2],commercial_n=totals[3],hex_ids='|'.join(g),min_r=min(len(rs[h]) for h in g))))
        status_by_hex.update({h:key for h in g})
    for h,g in geoms.items():
        rp=rs.get(h,{})
        r,o,c=len(rp),len(off.get(h,())),len(com.get(h,()))
        status=TYPES[int(r>0)+2*int(bool(o or c))]
        distribution.append((g,dict(hex_id=h,R=r,O=o,C=c,R_2024_2026=len(modern.get(h,{})),
            R_without_largest_platform=r-max(Counter(rp.values()).values(),default=0),data_class=status,
            concentration=status_by_hex.get(h,'вне выделенных территориальных концентраций'),
            official_ids='|'.join(sorted(off.get(h,()))),commercial_ids='|'.join(sorted(com.get(h,()))),
            review_ids='|'.join(sorted(rp)))))
    return distribution,cluster_rows,secondary_threshold


def examples(d,metrics):
    lookup={r['hex_id']:r for g,r in metrics}
    examples=[
     ('C1760_R24741','Кул-Шариф и музеи Кремля','Пик R, есть оба вида предложения.'),
     ('C1760_R24742','Благовещенский собор и Сююмбике','Смежна с пиком, есть оба вида предложения.'),
     ('C1760_R24740','Спасская башня и вход в Кремль','Входит в связную группу по проверенному переходу.'),
     ('C1761_R24740','Национальный музей Республики Татарстан','Связь с ядром по сети, актуально официальное предложение.'),
     ('C1763_R24737','Богоявленская колокольня','Высокое R. Южная группа отделена от ядра.'),
     ('C1763_R24738','Кафе «Дом чая» и Дом татарской кулинарии','Достигает медианного порога R, смежна с колокольней.'),
     ('C1762_R24738','Дом великана, Музей иллюзий','Есть R, в ячейке нет актуальных программ из Т1.'),
     ('C1722_R24743','Храм всех религий','R, O и C высокие. Самостоятельный узел в Старом Аракчине.'),
     ('C1761_R24748','Центр семьи «Казан»','Узел северного берега, ячейка пространственно отделена.'),
     ('C1769_R24733','Театр кукол «Экият»','Согласие R, O и C. До «Туган Авылым» известны концы перехода.'),
     ('C1777_R24726','Метро «Аметьево»','Два точно привязанных отзыва. Ни одного предложения в выборке.'),
     ('C1765_R24743','Национальная библиотека Татарстана','Шесть официальных программ. R ниже порогов концентраций.'),
    ]
    h=d.execute('select hex_id from hex_metrics where official_n=0 and commercial_n>0 order by commercial_n desc,hex_id limit 1').fetchone()
    if h and lookup[h[0]]['R']==0:
        examples.append((h[0][7:],'Ячейка с коммерческим предложением','Предложение найдено, точных свидетельств посещения нет.'))
    else:
        h=next(r for g,r in metrics if r['O'] and not r['R'] and 'C176' in r['hex_id'])
        examples.append((h['hex_id'][7:],'Ячейка с предложением','Предложение найдено, точных свидетельств посещения нет.'))
    rows=[]
    for suffix,name,why in examples:
        item=lookup['KZN250_'+suffix]
        rows.append(dict(name=name,**{k:item[k] for k in ('hex_id','R','O','C','R_2024_2026','data_class','concentration')},reason=why))
    return rows


def run():
    d,pubs,visits,ev,offers,rs,off,com,audit,audit_sum,source_summary=database()
    geoms,coords,vectors=spatial(SOURCE)
    graph,adj,edges=verified_edges(geoms,coords,vectors,set(rs))
    print('T2',audit_sum,'T1',source_summary,'edges',len(edges),sum(r['walkable'] for r in edges),flush=True)
    exterior=defaultdict(dict)
    for r in d.execute('select * from t2_hex_members where exterior_only=0'):
        exterior[r['hex_id']][r['publication_id']]=r['platform']
    t,parts,sensitivity,scenario_cells,modern=concentrations(rs,off,com,adj,graph,ev,exterior)
    shapes=geometry_catalog(d)
    minimum,nodes,grounds,points,places,node_sens=node_tables(d,visits,offers,shapes)
    route_spatial,archive,route_rows,route_proofs,sequences,shore=routes(d,offers,places)
    metrics,clusters,secondary_threshold=cell_data(geoms,rs,off,com,modern,graph,parts)
    print('Clusters',[(x['status'],x['hex_n'],x['reviews_n'],x['official_n'],x['commercial_n']) for g,x in clusters],flush=True)
    cases=examples(d,metrics)
    prepare()
    common.GPKG=DATA
    p=QgsProject.instance()
    for name,kind,rows in [('f3_hex','MultiPolygon',metrics),('f3_clusters','MultiPolygon',clusters),
        ('f3_nodes','MultiPoint',points),('f3_routes','MultiLineString',route_spatial),('f3_archive_routes','MultiLineString',archive),
        ('f3_t2_shore','MultiLineString',[(shore,dict(place_id='kremlin_bank',name='Кремлёвская набережная',reviews_n=32,
                  status='охват места, точный участок посещения неизвестен',osm_ids='|'.join(SHORE_WAYS),source_url=SHORE_SOURCE))])]:
        common.save_layer(name,kind,rows,p)
    studies=[('f3_metrics','01_R_O_C_на_сетке',[r for g,r in metrics]),('f3_cluster_index','02_Территории',[r for g,r in clusters]),
        ('f3_node_audit','03_Узлы_и_кандидаты',nodes),('f3_node_sources','04_Основания_узлов',grounds),('f3_walk_edges','05_Смежность_и_барьеры',edges),
        ('f3_tests','06_Устойчивость_концентраций',sensitivity),('f3_test_cells','07_Состав_концентраций_по_сценариям',scenario_cells),
        ('f3_node_tests','08_Устойчивость_узлов',node_sens),('f3_links','09_Реестр_связей',route_rows),('f3_link_sources','10_Основания_связей',route_proofs),
        ('f3_offer_order','11_Последовательности_без_трасс',sequences),('f3_examples','12_Примеры_классификации',cases),('f3_t2_audit','13_Сверка_Т2',audit)]
    with sqlite3.connect(DATA) as target:
        for name,filename,rows in studies:
            common.table(target,name,rows)
            common.write_csv(TABLES/(filename+'.csv'),rows)
    stats=dict(audit=audit_sum,places=audit,proposal=source_summary,threshold=t,secondary_threshold=secondary_threshold,node_min=minimum,
               nodes=[r for r in nodes if r['selected']],cluster=[r for g,r in clusters],sens=sensitivity,
               cell_classes=Counter(r['data_class'] for g,r in metrics),hist_R=Counter(len(v) for v in rs.values()),
               hist_O=Counter(len(v) for v in off.values()),hist_C=Counter(len(v) for v in com.values()),
               graph_edges=len(edges),walkable_edges=sum(r['walkable'] for r in edges),
               modern_exact=len({pid for items in modern.values() for pid in items}),modern_hex=len(modern),
               examples=cases,route_rows=route_rows,route_proofs=route_proofs,sequences_n=len(sequences))
    (WORK/'summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved',len(metrics),len(stats['nodes']),len(route_spatial),flush=True)


if __name__=='__main__':
    app=QgsApplication([],False)
    app.initQgis()
    run()
