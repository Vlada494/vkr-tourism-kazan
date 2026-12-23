from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,shutil,zipfile
from qgis.core import *
from framework_compute import ROOT,WORK,INPUT,GIS,DATA,BASE,MAPS,PROJECT,common,SOURCE


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify():
    src=common.ro(SOURCE)
    d=common.ro(DATA)
    osm=common.ro(BASE)
    for c in (src,d,osm):
        assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    source_grid=dict(src.execute('select hex_id,geom from hex_reference'))
    assert len(source_grid)==11572 and source_grid==dict(d.execute('select hex_id,geom from hex_reference'))
    assert src.execute('select geom from kazan_boundary').fetchone()[0]==d.execute('select geom from kazan_boundary').fetchone()[0]
    for t in ('t2_hex_members','t2_confirmed_visits','t2_places','t2_publications','t2_evidence','program_position'):
        assert list(map(tuple,src.execute(f'select * from {t} order by fid')))==list(map(tuple,d.execute(f'select * from {t} order by fid'))),t
    r=dict(d.execute('select hex_id,count(distinct publication_id) from t2_confirmed_visits where hex_id is not null group by hex_id'))
    off,com=({h:n for h,n in d.execute("select hex_id,count(distinct program_id) from program_position where period='актуальный снимок' and kind=? and hex_id is not null group by hex_id",(k,))}
             for k in ('официальное','коммерческое'))
    counts={}
    for h,geom,R,O,C in d.execute('select hex_id,geom,R,O,C from f3_hex'):
        assert (R,O,C)==(r.get(h,0),off.get(h,0),com.get(h,0)),h
        assert common.qgeom(geom).isGeosEqual(common.qgeom(source_grid[h])),h
        counts[h]=R,O,C
    assert len(counts)==11572
    summary=json.loads((WORK/'summary.json').read_text(encoding='utf-8'))
    for row in d.execute('select * from f3_clusters'):
        ids=row['hex_ids'].split('|')
        assert row['hex_n']==len(ids)
        union=QgsGeometry.unaryUnion([common.qgeom(source_grid[h]) for h in ids])
        assert common.qgeom(row['geom']).isGeosEqual(union)
        publications=set()
        psets=defaultdict(set)
        for h in ids:
            publications.update(x[0] for x in d.execute('select publication_id from t2_hex_members where hex_id=?',(h,)))
            for program,kind in d.execute("select program_id,kind from program_position where period='актуальный снимок' and hex_id=?",(h,)):
                psets[kind].add(program)
        assert row['reviews_n']==len(publications)
        assert row['official_n']==len(psets['официальное']) and row['commercial_n']==len(psets['коммерческое'])
    for r in d.execute('select * from f3_nodes'):
        support=defaultdict(set)
        for k,v in d.execute('select source_type,source_id from f3_node_sources where node_id=?',(r['node_id'],)):
            support[k].add(v)
        assert (r['reviews_n'],r['official_n'],r['commercial_n'])==tuple(len(support[t]) for t in ('отзыв','официальное','коммерческое'))
    assert {tuple(row) for row in d.execute('select link_id,on_main from f3_routes')}=={('V01',1),('V02',1),('V03',1)}
    assert d.execute('select count(*) from f3_archive_routes').fetchone()[0]==10
    full_water={r['osm_id']:common.qgeom(r['geom']) for r in osm.execute("select osm_id,geom from water where osm_id in ('relation/116061','relation/116060','relation/7493502','relation/3974315','relation/3060471')")}
    assert len(full_water)==5 and all(g.isGeosValid() for g in full_water.values()),{k:g.isGeosValid() for k,g in full_water.items()}
    boundary=common.qgeom(d.execute('select geom from kazan_boundary').fetchone()[0])
    volga=full_water['relation/116061']
    assert volga.intersection(boundary).area()>1e7 and volga.difference(boundary).area()>1e8
    relocated=(WORK/'portable').resolve()
    relocated.mkdir(exist_ok=True)
    for path in (PROJECT,DATA,BASE,GIS/'osm_t1_context.gpkg'):
        shutil.copyfile(path,relocated/path.name)
    p=QgsProject()
    assert p.read(str(relocated/PROJECT.name))
    assert all(l.isValid() and str(relocated).casefold() in l.source().replace('/','\\').casefold() for l in p.mapLayers().values())
    layouts={l.name()[:2]:l for l in p.layoutManager().layouts()}
    assert set(layouts)=={'01','02','03','04','05','07'}
    for key,n in [('01',4),('02',3),('03',2)]:
        items=[i for i in layouts[key].items() if isinstance(i,QgsLayoutItemMap)]
        assert len(items)==n
        for item in items:
            assert item.crs().authid()=='EPSG:32639'
            ls=item.layers()
            basis=[l for l in ls if 'osm_full_context.gpkg' in l.source()]
            assert len(basis)>=6 and any('layername=water'==l.source().split('|')[-1] for l in basis)
            assert item.backgroundColor().name().casefold()=='#fafaf8'
            outline=next(l for l in ls if l.name()=='Граница Казани · только контур')
            assert outline.renderer().symbol().color().alpha()==0
    t2labels={i.text() for i in layouts['02'].items() if isinstance(i,QgsLayoutItemLabel)}
    assert 'Нет точно локализованных свидетельств посещения в корпусе' in t2labels
    assert 'Места, посещение которых чаще всего описано в туристских отзывах' in t2labels
    assert 'Метро «Аметьево»' in t2labels
    assert len(list(MAPS.glob('*.pdf')))==len(list(MAPS.glob('*.png')))==4
    check=dict(original_geometry_equal=True,base_crs='EPSG:32639',checked_cells=len(counts),t1_t2_source_tables_equal=True,
        exact_reviews=summary['audit']['exact'],exact_cells=summary['audit']['active_hex'],clusters=summary['cluster'],
        selected_nodes=len(summary['nodes']),documented_map_axes=3,analysis_tests=len(summary['sens']),
        water_intersection_city_km2=round(volga.intersection(boundary).area()/1e6,3),
        water_outside_city_km2=round(volga.difference(boundary).area()/1e6,3),
        layouts_valid=len(layouts),portable_test=True,original_geodata_sha256=sha(SOURCE))
    (ROOT/'Проверка_серии.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf-8')
    print(check,flush=True)


def archive():
    target=ROOT.parent/'НИР-3_Казань_Т1–Т3_итоговая_серия.zip'
    paths=[p for p in sorted(ROOT.rglob('*')) if p.is_file() and not p.name.endswith(('.qgz~','.wal','.shm','.aux.xml','.pyc'))]
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in paths:
            z.write(path,path.relative_to(ROOT.parent))
    with zipfile.ZipFile(target) as z:
        assert len(z.namelist())==len(paths) and z.testzip() is None
    print(target,target.stat().st_size,len(paths),flush=True)


if __name__=='__main__':
    app=QgsApplication([],False)
    app.initQgis()
    verify()
    archive()
