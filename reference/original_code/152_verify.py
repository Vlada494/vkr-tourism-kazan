"""Verify the published package against the grid, formulas and source inventory."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import csv
import json
import math
import sys

from osgeo import gdal
from qgis.core import QgsApplication,QgsProject

from geo import Grid,family,geo_reader,layer
from model import (BASE,K1,L1,L23,M_DB,OLD_DB,P1P4,QA,QUAL,QUAL_DB,ROOT,T1,TOUR,
                   NAMES,RESTRICTIONS,csv_rows,ref,sql)
from recalculate import DB,OUT,STATE,TABLES,WORK


def all3(*v):
    return min(v) if None not in v else 0 if 0 in v else None


def any3(*v):
    return max(v) if None not in v else 1 if 1 in v else None


def provenance():
    downloads=ROOT.parent.parent/'Downloads'
    survey=next(downloads.glob('2026-11-10 Опрос жителей Казани*.xlsx'))
    sources=[
        ('Предыдущий пункт 6',OLD_DB),
        ('Предыдущий проект',BASE/'Казань_НИР-3_К1_Пункт6.qgz'),
        ('Т1–Т3, исходные позиции, посещения и пути',T1),
        ('Т2, реестр упоминаний',M_DB),
        ('Т2, поправки к адресатам',TOUR/'tables/Т2_Свидетельства_поправок.csv'),
        ('Т2, исходные тексты',TOUR/'source_M/Таблицы/Реестр_570.csv'),
        ('Т4, проверка тематических фрагментов',BASE/'Таблицы/Т4_Локализованные_фрагменты.csv'),
        ('К1, исходные именованные объекты',K1/'Объекты.csv'),
        ('К1, исходные свидетельства',K1/'Свидетельства.csv'),
        ('П1–П4, проект с исходными слоями',P1P4),
        ('Л1, статусы и исходные ответы',L1/'14_Ответы_и_статусы.csv'),
        ('Л1.1, сверка анкет',QA/'04_Опрос_свидетельства.csv'),
        ('Л4, смысл и адресаты',L23/'12_Л4_Свидетельства_AG_AW.csv'),
        ('Анкета S01, исходная таблица',survey),
        ('Интервью и карты, реестр упоминаний',QUAL/'Реестр_кодированных_упоминаний.csv'),
        ('Интервью и карты, объединение участников',QUAL/'Состав_интервью_и_связь_с_картами.csv'),
        ('Геометрия объектов интервью и ментальных карт',QUAL_DB),
    ]
    for row in csv_rows(QUAL/'Источники_и_контрольные_суммы.csv'):
        p=Path(row['path'])
        if row['source_id'] and p.exists():
            sources.append((row['source_id'],p))
    with (TABLES/'24_Исходные_материалы.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f,delimiter=';')
        out.writerow(('блок','исходный_файл','SHA256'))
        for label,path in sources:
            with path.open('rb') as original:
                import hashlib
                out.writerow((label,str(path),hashlib.file_digest(original,'sha256').hexdigest()))


def main():
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    expected=json.loads((WORK/'result.json').read_text(encoding='utf-8'))
    assert sql(DB,'PRAGMA integrity_check')==[{'integrity_check':'ok'}]
    grid=Grid()
    reread=layer(DB,'hex_250_recalculated')
    assert reread.crs()==grid.layer.crs()
    for f in reread.getFeatures():
        assert bytes(f.geometry().asWkb())==bytes(grid.features[f['hex_id']].geometry().asWkb())
    grid_rows={r['hex_id']:r for r in sql(DB,'SELECT * FROM hex_250_recalculated')}
    for base in ('city','streets','railways','water','buildings','hex_250_types'):
        a=sql(DB,f'SELECT count(*) n, sum(length(geom)) size FROM "{base}"')
        b=sql(OLD_DB,f'SELECT count(*) n, sum(length(geom)) size FROM "{base}"')
        assert a==b,base
    objects={r['object_id']:r for r in sql(DB,'SELECT * FROM object_values')}
    thresholds={}
    for row in sql(DB,'SELECT * FROM thresholds'):
        key,pct=row['metric'],row['quantile']
        sample=sorted(r[key] for r in objects.values() if r['quantile_sample'] and r[key] is not None and r[key]>0)
        n=math.ceil(pct/100*len(sample))
        assert row['q']==(sample[n-1] if n else None) and len(sample)==row['positive_n']
        thresholds[pct,key]=row['q']
    for o in objects.values():
        assert o['z1']==all3(o['GEO'],any3(*(o[k+'_ge1'] for k in ('O','C','V'))))
        assert o['z3']==all3(o['GEO'],o['L_ge1'])
        assert o['z4_observed']==all3(o['GEO'],o['N_CONFLICT_ge1'])
        assert o['z4_risk']==all3(o['GEO'],*(o[k] for k in ('SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP')))
        assert o['z4']==any3(o['z4_observed'],o['z4_risk'])
        assert o['z5']==all3(o['GEO'],any3(*(o[k] for k in RESTRICTIONS)))
        assert o['z2']==o['z2_Q50']
        for pct in (40,50,60):
            parts=[]
            for k in ('O','C','M'):
                low=int(o[k]<=thresholds[pct,k]) if o[k] is not None and thresholds[pct,k] is not None else 1 if o[k]==0 else None
                assert low==o[f'LOW_{k}_Q{pct}']
                parts.append(low)
            assert o[f'z2_Q{pct}']==all3(o['GEO'],o['RESOURCE'],*parts)
    overlaps=defaultdict(set)
    for r in sql(DB,'SELECT * FROM object_hex'):
        assert r['hex_id'] in grid_rows and r['object_id'] in objects
        assert r['SUPPORTED_INTERSECTION']==1 and r['measure']>0
        overlaps[r['object_id']].add(r['hex_id'])
    for kind in ('point','line','area'):
        v=layer(DB,'classified_'+kind)
        read=geo_reader(v)
        for f in v.getFeatures():
            assert set(grid.intersect(read(f)))==overlaps[f['object_id']],f['object_id']
    for name in STATE:
        true=set().union(*(overlaps[k] for k,o in objects.items() if o[name]==1))
        assert true=={h for h,r in grid_rows.items() if r[name]==1},name
    required={(o['object_id'],title) for o in objects.values() for name,title in NAMES.items() if o[name]==1}
    exported={(r['object_id'],r['type']) for r in sql(DB,'SELECT object_id,type FROM zone_explanations')}
    assert required==exported
    assert all(r['resident_source']==1 for r in sql(DB,'SELECT * FROM observed_conflicts WHERE CONFLICT_EVIDENCE=1'))
    restrictions=sql(DB,'SELECT * FROM restriction_checks WHERE verification_status=1')
    for r in restrictions:
        assert all(r[k] for k in ('restriction_type','source_id','affected_object_or_connection','affected_action',
                                  'user_profile','affected_geometry','reason'))
    for r in expected['summary']:
        assert r['cells_1']==sum(row[r['code']]==1 for row in grid_rows.values())
    assert len(grid_rows)==11572
    assert csv_rows(TABLES/'01_Классификация_ячейки.csv')[0]['hex_id'] in grid_rows
    project=QgsProject.instance()
    qgz=Path(sys.argv[1]) if len(sys.argv)>1 else OUT/'Казань_НИР-3_Пункт6.qgz'
    assert project.read(str(qgz))
    assert all(v.isValid() and Path(v.source().split('|')[0]).parent.resolve()==qgz.parent.resolve()
               for v in project.mapLayers().values())
    assert len(project.layoutManager().layouts())==1
    for name in ('6.4 · Зафиксировано по объекту целиком · ось','6.4 · Зафиксировано по объекту целиком · контур'):
        assert project.mapLayersByName(name)[0].featureCount()>0
    if len(sys.argv)==1:
        provenance()
    print('OK:',len(grid_rows),'cells,',len(objects),'objects and sections,',sum(map(len,overlaps.values())),
          'verified intersections,',len(project.mapLayers()),'project layers.',flush=True)
    project.clear()


if __name__=='__main__':
    main()
