from t2_analysis import *
import csv,shutil
import build
from qgis.core import *

GIS=ROOT/'01_QGIS'
TABLES=ROOT/'02_Таблицы'
MAPS=ROOT/'03_Карта'
SOURCE=ROOT/'04_База'
PROJECT=GIS/'Казань_НИР3_Т2_Отзывы.qgz'
PACKAGE=GIS/'tourism_series.gpkg'

FRESH_AREAS={'gorky':'way/56255060','koltso':'way/259799289','hotel_novinka':'way/71169492',
    'irek':'way/845720689','basket':'way/504510364','mega_mall':'way/58967919','farmers':'way/90251771',
    'chasha':'way/222787130','allreligions':'way/69921955','akbars':'relation/3840572','kazan_mall':'way/675361612'}
CANONICAL={'mall_koltso':'koltso','+mall_koltso':'koltso','+metro_sukon':'metro_sukon'}
POLYGON_COMPACT=set(FRESH_AREAS)-{'gorky'}


def save_table(target,name,records):
    if records:
        build.table(target,name,records)


def geom_catalog(project, data, places):
    geoms={}
    for name in ('places_points','places_areas','places_lines'):
        for r in data.execute(f'select place_id,geom from {name}'):
            g=build.qgeom(r['geom'])
            if not g.isEmpty():
                geoms[r['place_id']]=g
    inventory={p['osm']:p for p in json.loads(Path('work/osm_areas.json').read_text(encoding='utf-8'))}
    transform=QgsCoordinateTransform(build.WGS,build.CRS,project.transformContext())
    for k,osm in FRESH_AREAS.items():
        geom=build.from_json(inventory[osm]['geometry'],transform)
        assert geom.isGeosValid(),(k,osm)
        geoms[k]=geom
        places[k].update(geometry_source=f'https://www.openstreetmap.org/{osm} (локальный снимок OSM)',
            geometry_ref=osm,geometry_type='территория',precision='контур именованного объекта')
    places['gorky']['history_source']='https://www.visit-tatarstan.com/places/sightseeings/park_gorkogo/'
    places['st_slaboda']['history_source']='https://go.kzn.ru/places/staro-tatarskaia-sloboda'
    return geoms


def publication_table(pubs,fragments,visits, ambiguous, raw_audit):
    by_pub=defaultdict(list)
    for r in visits+ambiguous:
        by_pub[r['publication_id']].append(r)
    candidates=defaultdict(list)
    for r in raw_audit:
        if r['selected']==1 or r['decision']!='альтернативный фрагмент той же пары':
            candidates[r['publication_id']].append(r)
    rows=[]
    for pid,pub in pubs.items():
        rs=by_pub[pid]
        b=Counter(r['spatial_status'] for r in rs)
        inside=sum(n for k,n in b.items() if k not in (OUT,UNCERTAIN))
        pending=sum(r['decision']=='на проверку' for r in candidates[pid])
        dominant=Counter(r['reason_category'] for r in candidates[pid] if r['decision']!='принято').most_common(1)
        final=(EXACT if b[EXACT] else WIDE if b[WIDE] else UNPLACED if b[UNPLACED] else UNCERTAIN if b[UNCERTAIN] else OUT if b[OUT]
               else 'посещение конкретного места не подтверждено')
        rows.append(dict(publication_id=pid,platform=pub['site'],publication_date=pub['publication_date'],title=pub['title'],
            source_url=pub['url'],text_chars=len(pub['text']),fragment_n=len(fragments[pid]),text_sha256=pub['sha256'],
            city_confirmed=int(bool(inside)),city_places_n=inside,exact_places_n=b[EXACT],wide_places_n=b[WIDE],
            unplaced_places_n=b[UNPLACED],ambiguous_n=b[UNCERTAIN],outside_places_n=b[OUT],
            hexes_n=len({r['hex_id'] for r in rs if r['hex_id']}),remaining_cases=pending,classification=final,
            reason_if_no_city=None if inside else ('Личное пребывание подтверждено только вне границы Казани' if final==OUT else
                'Личное действие есть, место не различено в контексте' if final==UNCERTAIN else
                'Кандидаты требуют дополнительной контекстной сверки' if pending else
                (dominant[0][0] if dominant else 'В полном тексте правила поиска не нашли конкретного места с личным действием'))))
    return rows


def audit_row(r,audit,pub):
    e=audit.get(r['evidence_id'])
    return dict(evidence_id=r['evidence_id'],publication_id=r['publication_id'],fragment_id=r['fragment_id'],
        group_id=e['group_id'] if e else None,priority=e['priority'] if e else None,
        platform=pub['site'],source_url=pub['url'],source_place_id=r['place_id'],normalized_place_id=e['review_place_id'] if e else r['place_id'],
        original_name=r['original'],start_cp=r['start_cp'],end_cp=r['end_cp'],decision=e['status'] if e else r['decision'],
        selected=e['selected'] if e else int(r['decision']=='принято'),method=e['method'] if e else r['mode'],
        reason=e['reason'] if e else r['reason'],reason_category=excluded_reason(r),previous=r['previous'],
        fragment=r['fragment'],following=r['next'],**date_view(r,pub))


def visits_rows(accepted,pubs,places,geoms,hexes,idx,boundary):
    by_pair=defaultdict(list)
    evidence=[]
    ambiguous={}
    for r,key,method,why,gid in accepted:
        pub=pubs[r['publication_id']]
        base=dict(publication_id=r['publication_id'],platform=pub['site'],source_url=pub['url'],evidence_id=r['evidence_id'],
            fragment_id=r['fragment_id'],group_id=gid,offset_start=r['start_cp'],offset_end=r['end_cp'],original_name=r['original'],
            method=method,rule=why,previous=r['previous'],fragment=r['fragment'],following=r['next'],**date_view(r,pub))
        assert pub['text'][r['start_cp']:r['end_cp']].strip(),r['evidence_id']
        if key is None:
            base.update(place_id=None,name=None,category=None,spatial_status=UNCERTAIN,hex_id=None,
                spatial_reason='В тексте несколько возможных мест или нет их различающего признака',exterior_context=0)
            ambiguous[r['evidence_id']]=base
            continue
        key=CANONICAL.get(key,key.lstrip('+'))
        p=places[key]
        g=geoms.get(key)
        if p['status']=='вне территории' or key=='chelny_ext' or g is not None and not boundary.intersects(g):
            spatial=OUT
            reason='Место за пределами городской границы исследования'
            hex_id=None
        elif p['status']=='неоднозначно' and g is None:
            spatial=UNCERTAIN
            reason='Указан бренд, исторический объект или неполное название без признака конкретной площадки'
            hex_id=None
        elif g is None:
            spatial=WIDE if p['status']=='широкая география' else UNPLACED
            reason='Контур участка не установлен' if spatial==WIDE else 'Уникальная геометрия для этого места не подтверждена'
            hex_id=None
        else:
            point=g.type()==Qgis.GeometryType.Point and p['status']=='привязано'
            compact=(point or key in POLYGON_COMPACT)
            hits=[hexes[h][0]['hex_id'] for h in idx.intersects(g.boundingBox()) if hexes[h][1].contains(g)] if compact else []
            hex_id=hits[0] if len(hits)==1 else None
            spatial=EXACT if hex_id else WIDE
            reason=('Проверенная опорная точка малого объекта внутри ячейки' if point else 'Весь контур малого объекта внутри ячейки') if hex_id else (
                'Ось или контур объекта без установленного участка пребывания' if not compact else 'Место не умещается однозначно в одну ячейку')
        local=norm(r['fragment'])
        exterior=int(bool(re.search(r'\b(?:около|подошл\w*|подошел|дошл\w*|дошел|доехал\w*|возле|фасад\w*|снаружи|подножи\w*|ворот\w*)\b',local)) and
            not re.search(r'\b(?:внутри|заш[её]л|зашл[аи]|заходил[аи]?|вош[её]л|вошл[аи]|поднял[аи]?сь)\b',local))
        base.update(place_id=key,name=p['canonical_name'],category=p['type'],spatial_status=spatial,hex_id=hex_id,
            spatial_reason=reason,exterior_context=exterior)
        evidence.append(base)
        by_pair[r['publication_id'],key].append(base)
    rank={'ручная проверка':0,'контрольная ручная сверка':0,'прошлая проверка':1,'строгое правило':2}
    dedup=[]
    for k,rs in sorted(by_pair.items()):
        lead=min(rs,key=lambda x:(rank.get(x['method'],3),x['visit_start'] is None,len(x['fragment'])))
        dedup.append(dict(lead,evidence_n=len(rs),evidence_ids=json.dumps([x['evidence_id'] for x in rs],ensure_ascii=False),
            exterior_only=min(x['exterior_context'] for x in rs)))
    assert len(dedup)==len({(r['publication_id'],r['place_id']) for r in dedup})
    return dedup,evidence,list(ambiguous.values())


def results(pubs, places, geoms, hexes, visits, audits):
    by_hex=defaultdict(lambda:defaultdict(list))
    by_place=defaultdict(list)
    for r in visits:
        by_place[r['place_id']].append(r)
        if r['hex_id']:
            by_hex[r['hex_id']][r['publication_id']].append(r)
    ranks=[]
    wide_polys=[]
    wide_lines=[]
    point_places=[]
    compact_polys=[]
    for k,p in places.items():
        if k not in by_place:
            continue
        rs=by_place[k]
        geo=geoms.get(k)
        variants=set(r['original_name'] for r in rs)
        try:
            variants.update(json.loads(p.get('original_aliases') or '[]'))
        except (ValueError,TypeError):
            variants.add(p.get('original_aliases') or '')
        status=rs[0]['spatial_status']
        row=dict(place_id=k,name=p['canonical_name'],variants=json.dumps(sorted(variants),ensure_ascii=False),category=p['type'],
            parent_place_id=p['parent_place_id'],geometry_type=p['geometry_type'],geometry_source=p['geometry_source'],precision=p['precision'],
            spatial_status=status,hex_id=rs[0]['hex_id'],reviews_n=len(rs),geometry_wkt=geo.asWkt(3) if geo else None,
            valid_from=p['valid_from'],valid_to=p['valid_to'],verification=p['verification'],history_source=p['history_source'])
        ranks.append(row)
        if geo and status in (EXACT,WIDE):
            map_row={k:v for k,v in row.items() if k!='geometry_wkt'}
            if geo.type()==Qgis.GeometryType.Polygon:
                dest=wide_polys if status==WIDE else compact_polys
            else:
                dest=wide_lines if geo.type()==Qgis.GeometryType.Line else point_places
            dest.append((geo,map_row))
    ranks.sort(key=lambda r:(-r['reviews_n'],r['name']))
    sites=sorted({p['site'] for p in pubs.values()})
    cells=[]
    memberships=[]
    for ref,geom in hexes.values():
        h=ref['hex_id']
        occurrences=by_hex.get(h,{})
        n=len(occurrences)
        by_site=Counter(pubs[p]['site'] for p in occurrences)
        interior=sum(not all(r['exterior_only'] for r in vs) for vs in occurrences.values())
        cells.append((geom,dict(hex_id=h,reviews_n=n,n_irecommend=by_site['irecommend'],n_otzovik=by_site['otzovik'],
            n_tourister=by_site['tourister'],without_exterior=interior,platforms_n=len(by_site),
            min_after_drop=n-max(by_site.values(),default=0),center_e=round(ref['center_e']),center_n=round(ref['center_n']))))
        for pid,vs in sorted(occurrences.items()):
            memberships.append(dict(hex_id=h,publication_id=pid,platform=pubs[pid]['site'],place_ids='|'.join(sorted(r['place_id'] for r in vs)),
                evidence_ids='|'.join(r['evidence_id'] for r in vs),exterior_only=int(all(r['exterior_only'] for r in vs))))
    assert len({(r['hex_id'],r['publication_id']) for r in memberships})==len(memberships)==sum(r['reviews_n'] for g,r in cells)
    return ranks,cells,memberships,wide_polys,wide_lines,point_places,compact_polys,sites


def main():
    app=QgsApplication([],False)
    app.initQgis()
    p=QgsProject.instance()
    for path in (GIS,TABLES,MAPS,SOURCE):
        path.mkdir(parents=True,exist_ok=True)
    source_project=next((SERIES/'01_QGIS').glob('*.qgz'))
    for original,target in [(source_project,PROJECT),(GEODATA,PACKAGE),(SERIES/'01_QGIS/osm_t1_context.gpkg',GIS/'osm_t1_context.gpkg'),
        (CORPUS,SOURCE/CORPUS.name)]:
        if not target.exists() or target==PACKAGE:
            shutil.copyfile(original,target)
    build.GPKG=PACKAGE
    d,pubs,fragments=inputs()
    raw=json.loads((WORK/'candidates.json').read_text(encoding='utf-8'))
    data=db(GEODATA)
    places={r['place_id']:dict(r) for r in data.execute('select * from gazetteer')}
    for k,(name,typ) in NEW.items():
        places[k]=dict.fromkeys(next(iter(places.values())))
        places[k].update(place_id=k,canonical_name=name,type=typ,geometry_type='нет',status='вне территории' if k.endswith('_ext') else
            'неоднозначно' if k in {'kystyby','pelmennaya'} else 'пространственных сведений недостаточно',
            verification='Название проверено в свидетельстве. Геометрия проверяется отдельно.')
    a,decisions,_=supplement(pubs,places,raw)
    geoms=geom_catalog(p,data,places)
    hexes={r['fid']:(dict(r),build.qgeom(r['geom'])) for r in data.execute('select * from hex_reference')}
    assert len(hexes)==len({x[0]['hex_id'] for x in hexes.values()})==11572
    assert all(g.isGeosValid() and not g.isEmpty() for r,g in hexes.values())
    idx=QgsSpatialIndex()
    for fid,(ref,geom) in hexes.items():
        idx.addFeature(fid,geom.boundingBox())
    boundary=build.qgeom(data.execute('select geom from kazan_boundary').fetchone()[0])
    visits,evidence,ambiguous=visits_rows(a,pubs,places,geoms,hexes,idx,boundary)
    audit=[audit_row(r,decisions,pubs[r['publication_id']]) for r in raw]
    review_table=publication_table(pubs,fragments,visits,ambiguous,audit)
    ranks,cells,membership,areas,lines,points,compact,sites=results(pubs,places,geoms,hexes,visits,audit)
    assert set(sites)=={'irecommend','otzovik','tourister'},sites
    spatial={name:len({r['publication_id'] for r in visits+ambiguous if r['spatial_status']==name}) for name in (EXACT,WIDE,UNPLACED,UNCERTAIN,OUT)}
    exact={r['publication_id'] for r in membership}
    assert len(exact)==spatial[EXACT]==sum(r['classification']==EXACT for r in review_table)
    all_city=[r for r in ranks if r['spatial_status'] not in (OUT,UNCERTAIN)]
    by_platform=[dict(platform=s,corpus=sum(r['platform']==s for r in review_table),city=sum(r['platform']==s and r['city_confirmed'] for r in review_table),
        exact=sum(r['platform']==s and r['exact_places_n']>0 for r in review_table)) for s in sites]
    sensitivity=[]
    counts={r['hex_id']:r['reviews_n'] for _,r in cells}
    for name,selected in [('полный расчёт',membership),('без непосредственных подходов', [r for r in membership if not r['exterior_only']])]+[
            (f'без {s}',[r for r in membership if r['platform']!=s]) for s in sites]:
        c=Counter(r['hex_id'] for r in selected)
        top=sorted(c,key=lambda h:(-c[h],h))[:5]
        sensitivity.append(dict(scenario=name,reviews_n=len({r['publication_id'] for r in selected}),active_hex_n=len(c),
            max_n=max(c.values(),default=0),top_hex='|'.join(top),top_counts='|'.join(str(c[h]) for h in top)))
    evidence_n=Counter(r['decision'] for r in audit)
    summary=dict(corpus_n=len(pubs),processed_n=len(review_table),cities_n=sum(r['city_confirmed'] for r in review_table),
        visited_city_places=len(all_city),spatial=spatial,active_hex_n=sum(n>0 for n in counts.values()),cells_n=len(counts),
        pairs_city=sum(r['spatial_status'] not in (OUT,UNCERTAIN) for r in visits),pairs_hex=len(membership),confirmed_evidence_n=len(evidence),
        without_city=sum(not r['city_confirmed'] for r in review_table),exclusive=dict(Counter(r['classification'] for r in review_table)),
        manual_groups=len({r['group_id'] for r in audit if r['method']=='ручная проверка'}),
        pending_groups=len({r['group_id'] for r in audit if r['decision']=='на проверку'}),
        pending_pubs=sum(r['remaining_cases']>0 for r in review_table),audit_counts=evidence_n,by_platform=by_platform,
        hist=sorted(Counter(n for n in counts.values() if n>0).items()),top=all_city[:20],
        focus=[r for r in all_city if r['place_id'] in KEYS],sensitivity=sensitivity,
        dates=[min(r['publication_date'] for r in review_table if r['publication_date']),max(r['publication_date'] for r in review_table if r['publication_date'])])
    for key,wkb,rows in [('t2_hex','MultiPolygon',cells),('t2_wide_areas','MultiPolygon',areas),
            ('t2_wide_lines','MultiLineString',lines),('t2_points','MultiPoint',points),('t2_compact_areas','MultiPolygon',compact)]:
        if rows:
            build.save_layer(key,wkb,rows,p)
    sheets=[('t2_publications','01_Аудит_570_отзывов',review_table),('t2_confirmed_visits','02_Подтверждённые_посещения',visits),
        ('t2_evidence','03_Подтверждающие_фрагменты',evidence),('t2_audit','04_Решения_по_фрагментам',audit),
        ('t2_places','05_Справочник_посещённых_мест',ranks),('t2_hex_members','06_Отзывы_по_ячейкам',membership),
        ('t2_hex_counts','07_Частоты_по_всем_ячейкам',[row for g,row in cells]),('t2_top20','08_Двадцать_мест',all_city[:20]),
        ('t2_unmapped','09_Посещения_без_точной_ячейки',[r for r in visits if r['spatial_status'] not in (EXACT,OUT)]+[dict(r,evidence_n=1,evidence_ids=json.dumps([r['evidence_id']]),exterior_only=r['exterior_context']) for r in ambiguous]),
        ('t2_outside','10_Посещения_вне_Казани',[r for r in visits if r['spatial_status']==OUT]),
        ('t2_sensitivity','11_Чувствительность',sensitivity),('t2_focus','12_Ключевые_места',summary['focus'])]
    with sqlite3.connect(PACKAGE) as target:
        for name,filename,rows in sheets:
            save_table(target,name,rows)
            build.write_csv(TABLES/(filename+'.csv'),rows)
        assert target.execute('pragma integrity_check').fetchone()[0]=='ok'
    with sqlite3.connect(SOURCE/CORPUS.name) as c:
        c.execute('attach database ? as gis',(str(PACKAGE.resolve()),))
        for name,filename,rows in sheets:
            c.execute(f'drop table if exists main.{name}')
            c.execute(f'create table main.{name} as select * from gis.{name}')
        assert c.execute('select count(*) from t2_publications').fetchone()[0]==570
    (WORK/'results.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'Проверка_расчётов.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:v for k,v in summary.items() if k not in {'top','focus'}})


if __name__=='__main__':
    main()
