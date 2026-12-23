"""Recompute section 6 and export the classified grid and all verification tables."""
from collections import Counter,defaultdict
import csv
import json
import os
from pathlib import Path
import shutil
import sys

from osgeo import gdal
from qgis.core import QgsApplication,QgsProject

from geo import Grid,GEOM_TYPES,family,input_projects,layer,partition,write_layer,save
from inputs import add_resources,add_restrictions,add_route_units,add_tourism,load_named
from model import (BASE,FOCUS,NAMES,OLD_DB,QUAL,RESTRICTIONS,VARIABLES,build_values,classify,csv_rows,
                   or3,ref,sql,thresholds)
from residents import collect

WORK=Path(__file__).resolve().parent
OUT=WORK.parent/'outputs'/'НИР-3_Пункт6'
DB=OUT/'Казань_Пункт6.gpkg'
TABLES=OUT/'Таблицы'
STATE=('z1','z2','z3','z4','z5','z2_Q40','z2_Q50','z2_Q60','z4_observed','z4_risk')
DIAGNOSTICS=('water_pct','steps_n','steps_m','rail_m','cross_n','rail_cross_n','gate_n','bridge_n','tunnel_n',
             'walk_state','legal_state','walk_stop_min','walk_metro_min','has_anchor','n_toilet','n_categories')
FORMULAS={
    'z1':'GEO AND (O ≥ 1 OR C ≥ 1 OR V ≥ 1)',
    'z2':'GEO AND RESOURCE AND LOW_O AND LOW_C AND LOW_M',
    'z3':'GEO AND L ≥ 1',
    'z4':'Z4_OBSERVED OR Z4_RISK',
    'z5':'GEO AND (ACCESS_RESTRICTION OR CONNECTION_BREAK OR ACCESSIBILITY_RESTRICTION OR DOCUMENTED_REGIME)',
}


def export(name,rows,columns=None):
    columns=list(columns or dict.fromkeys(k for row in rows for k in row))
    with (TABLES/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,columns,delimiter=';',extrasaction='ignore')
        w.writeheader()
        w.writerows({k:'NULL' if v is None else v for k,v in r.items()} for r in rows)


def overlay(units,grid,cuts):
    members=defaultdict(list)
    links=[]
    for u in units:
        for h,(size,measure) in u.intersections.items():
            members[h].append(u)
            scale=('whole_object' if u.is_extended and u.family=='named_place' else
                   'documented_section' if u.family=='route_section' else
                   'affected_geometry' if u.family=='restriction_site' else 'point')
            location='unspecified_segment' if scale=='whole_object' else u.precision
            row=dict(hex_id=h,object_id=u.object_id,SUPPORTED_INTERSECTION=1,measure=size,measure_unit=measure,
                     evidence_scale=scale,localization_precision=location,
                     spatial_transfer='унаследовано от объекта целиком' if scale=='whole_object' else 'локализовано в ячейке')
            row.update({k:u.result[k] for k in STATE})
            links.append(row)

    results=[]
    counts={}
    condition_names=('GEO','O_ge1','C_ge1','M_ge1','V_ge1','tourist_known','mention_without_confirmed_visit','H','K','G',
                     'REC_ge1','L_ge1','N_CONFLICT_ge1','LINK','RESOURCE',
                     *(f'LOW_{k}_Q{q}' for q in (40,50,60) for k in ('O','C','M','TOURISM')),
                     'SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP',*RESTRICTIONS,*STATE)
    for h,d in grid.diagnostics.items():
        us=members[h]
        r={'hex_id':h}
        for k in condition_names:
            domain=us
            if k in ('O_ge1','C_ge1','M_ge1','V_ge1','tourist_known','mention_without_confirmed_visit','z1'):
                domain=[u for u in us if u.family in ('named_place','route_section')]
                # Outside the footprint of all verified tourist objects/paths,
                # no intersection was found in the spatialized corpus.
                empty=0
            else:
                if k in ('H','K','G','REC_ge1','L_ge1','N_CONFLICT_ge1','SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP','z3','z4','z4_observed','z4_risk'):
                    domain=[u for u in us if u.family=='named_place']
                if k in ('LINK','RESOURCE','z2','z2_Q40','z2_Q50','z2_Q60') or k.startswith('LOW_'):
                    domain=[u for u in us if u.family in ('named_place','route_section')]
                if k in RESTRICTIONS or k=='z5':
                    domain=[u for u in us if u.family=='restriction_site']
                empty=None
            r[k]=or3(*(u.result.get(k) for u in domain)) if domain else empty
        # Distinguish precisely located evidence from object-scale inheritance.
        for k in ('z1','z2','z3','z4_observed','z4_risk','z5'):
            positive=[u for u in us if u.result[k]==1]
            direct=[u for u in positive if not (u.is_extended and u.family=='named_place')]
            inherited=[u for u in positive if u.is_extended and u.family=='named_place']
            r[f'{k}_direct_n']=len(direct)
            r[f'{k}_inherited_n']=len(inherited)
            r[f'{k}_objects']=' | '.join(u.object_id for u in positive)
        reason_by_zone={
            'z1':'Нет проверенной пространственной связи с туристским свидетельством.',
            'z2':'Ресурс и слабая представленность не установлены для одной пространственной единицы.',
            'z3':'Нет адресных сведений жителей, достаточных для проверки локальной ценности.',
            'z4':'Нет комплекта сведений о местной практике, туристском использовании, механизме и совпадении условий.',
            'z5':'Нет подтверждённого ограничения для конкретного действия, связи или группы пользователей.',
        }
        for k in NAMES:
            r[f'{k}_null_reason']=reason_by_zone[k] if r[k] is None else ''
            r[f'old_{k}']=d[k]
        r['z1_archival_only']=int(r['z1']==1 and
            all(u.object_id.startswith('PATH:O34@archive:') for u in us if u.result['z1']==1))
        r['combination']=' + '.join(NAMES[k].split('.')[0]+'.'+k[-1] for k in NAMES if r[k]==1)
        r['classification_status']='подтверждён хотя бы один тип' if r['combination'] else (
            'данных недостаточно' if any(r[k] is None for k in NAMES) else 'типы по исследованным данным не выявлены')
        r['matched_unit_n']=len(us)
        r['heritage_regime_overlap']=int(r['DOCUMENTED_REGIME']==1)
        r['service_deficit_no_wc']=int(d['n_toilet']==0)
        r['network_data_gap']=int(d['has_anchor']==0)
        r.update({k:d.get(k) for k in DIAGNOSTICS})
        results.append(r)
    for key in condition_names:
        counts[key]=(Counter(u.result.get(key) for u in units),Counter(r[key] for r in results))
    return results,links,counts,members


def explain(units):
    explanations=[]
    for u in units:
        r=u.result
        for key,label in NAMES.items():
            if r[key]!=1:
                continue
            if key=='z1':
                metric=('GEO','O','C','V','M')
                evidence_keys=('O','C','V')
                description='Подтверждено включение в программу или посещение указанного объекта либо прохождение указанного пути.'
            elif key=='z2':
                metric=('GEO','H','K','G','REC','REC_min','LINK','O','C','M','LOW_O_Q50','LOW_C_Q50','LOW_M_Q50')
                evidence_keys=('H','K','G','REC','O','C','M')
                description='Есть ресурс и все три условия слабой представленности выполнены для этой единицы.'
            elif key=='z3':
                metric=('GEO','L','L_min','L_max_coded')
                evidence_keys=('L',)
                description=r['L_status']+'. Указана местная практика или значимость этого места.'
            elif key=='z4':
                metric=('GEO','N_CONFLICT','N_CONFLICT_min','z4_observed','z4_risk','SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP')
                evidence_keys=('N_CONFLICT','RISK')
                description=' '.join(dict.fromkeys(e['reason'] for k in evidence_keys for e in u.evidence[k]))
            else:
                metric=('GEO',*RESTRICTIONS)
                evidence_keys=RESTRICTIONS
                description=' '.join(dict.fromkeys(e['action'] for k in evidence_keys for e in u.evidence[k]))
            ev=[e for k in evidence_keys for e in u.evidence[k]]
            # Keep source list compact. Every individual pointer is retained in
            # the evidence register and can be looked up by object ID.
            source=' | '.join(dict.fromkeys(e['source'] for e in ev[:3])) or u.geometry_source
            numbers='; '.join(f'{k}={"NULL" if r[k] is None else r[k]}' for k in metric)
            if u.family=='named_place' and u.is_extended:
                localization='whole_object / unspecified_segment · '+u.precision
            else:
                localization=u.precision
            explanations.append(dict(type=label,object_id=u.object_id,object=u.name,formula=FORMULAS[key],
                values=numbers,source=source,localization_precision=localization,conclusion=description,
                evidence_n=len(ev),hex_n=len(u.intersections)))
    return explanations


def summarize(units,rows,counts,members,restrictions,grid):
    result=[]
    transitions=[]
    for k,title in NAMES.items():
        counter=Counter((r[f'old_{k}'],r[k]) for r in rows)
        for before in (1,0,None):
            for after in (1,0,None):
                transitions.append(dict(type=title,previous=before,recalculated=after,cells=counter[before,after]))
        result.append(dict(type=title,code=k,old_1=sum(r[f'old_{k}']==1 for r in rows),
            objects_1=counts[k][0][1],objects_0=counts[k][0][0],objects_NULL=counts[k][0][None],
            cells_1=counts[k][1][1],cells_0=counts[k][1][0],cells_NULL=counts[k][1][None],
            retained=counter[1,1],added=counter[0,1]+counter[None,1],removed=counter[1,0]+counter[1,None],
            area_km2=round(sum(grid.geom[r['hex_id']].area for r in rows if r[k]==1)/1e6,5)))
    reason_rows=[]
    for k in RESTRICTIONS:
        matches=[r for r in rows if r[k]==1]
        only=sum(sum(r[sub]==1 for sub in RESTRICTIONS)==1 for r in matches)
        reason_rows.append(dict(restriction_type=k,objects_1=counts[k][0][1],objects_0=counts[k][0][0],
            objects_NULL=counts[k][0][None],cells_1=len(matches),cells_0=counts[k][1][0],cells_NULL=counts[k][1][None],
            cells_only_this_reason=only))
    reason_sets=defaultdict(set)
    for r in restrictions:
        if r['verification_status']==1:
            reason_sets[r['restriction_type'],r['affected_action']].add(r['object_id'])
    by_id={u.object_id:u for u in units}
    for (k,action),ids in sorted(reason_sets.items()):
        affected=set().union(*(by_id[i].intersections.keys() for i in ids))
        only=sum({u.object_id for u in members[h] if u.result['z5']==1}<=ids for h in affected)
        reason_rows.append(dict(restriction_type=k,affected_action=action,objects_1=len(ids),cells_1=len(affected),
                                cells_only_this_reason=only))
    return result,transitions,reason_rows


def controls(units,rows,members):
    idx={u.object_id:u for u in units}
    output=[]
    for k in FOCUS:
        u=idx[k]
        output.append(dict(record=k,name=u.name,geometry=u.precision,matched_cells=' '.join(sorted(u.intersections)),
                           **{x:u.result[x] for x in ('O','C','M','V','H','K','G','REC','REC_min','L','L_min','N_CONFLICT',
                                                      'z1','z2','z3','z4','z4_observed','z4_risk','z5','potential_reason')}))
    stair_candidates=[r for r in rows if r['steps_n'] and r['old_z5']==1 and r['z5']!=1]
    wet_candidates=[r for r in rows if (r['water_pct'] or 0)>90 and r['old_z5']==1 and r['z5']!=1]
    bridge_candidates=[r for r in rows if (r['water_pct'] or 0)>20 and r['bridge_n'] and r['old_z5']==1]
    for label,selection in (
        ('Лестница',sorted(stair_candidates,key=lambda r:(-r['steps_n'],r['hex_id']))[:3]),
        ('Водная поверхность',sorted(wet_candidates,key=lambda r:(-r['water_pct'],r['hex_id']))[:2]),
        ('Вода и мост',sorted(bridge_candidates,key=lambda r:(-r['water_pct'],r['hex_id']))[:2]),
    ):
        for r in selection:
            h=r['hex_id']
            output.append(dict(record=h,name=label,matched_cells=h,
                reason='Профиль и нужный подход без пригодных альтернатив не проверены.' if label=='Лестница' else
                       'Вода и мост зафиксированы раздельно. Конкретный разрыв связи между берегами не доказан.',
                unit_ids=' '.join(u.object_id for u in members[h] if u.family=='restriction_site'),
                **{k:r[k] for k in (*STATE,'steps_n','bridge_n','tunnel_n','water_pct','old_z5',*RESTRICTIONS)}))
    return output


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    TABLES.mkdir(parents=True,exist_ok=True)
    paths=input_projects(WORK)
    grid=Grid()
    units,aliases=load_named()
    identity=add_tourism(units,aliases)
    add_resources(units,aliases,paths,identity,grid)
    linkage=add_route_units(units)
    restrictions=add_restrictions(units)
    doc_paths={r['source_id']:Path(r['path']) for r in csv_rows(QUAL/'Источники_и_контрольные_суммы.csv') if r['source_id']}
    residents,conflicts,risks=collect(units,aliases,doc_paths)
    for u in units.values():
        if u.geo==1:
            u.intersections=grid.intersect(u.geometry)
        build_values(u)
    cuts,quantile_rows=thresholds(units.values())
    for u in units.values():
        classify(u,cuts)
    rows,links,counts,members=overlay(units.values(),grid,cuts)
    summary,transitions,reason_rows=summarize(units.values(),rows,counts,members,restrictions,grid)
    explanation=explain(units.values())
    control=controls(units.values(),rows,members)

    print('Units',len(units),'thresholds',cuts,'counts',summary,flush=True)
    # Keep the original GeoPackage layers in the copy, including the previous
    # grid and source features. Only new tables and layers are written here.
    if not DB.exists():
        shutil.copyfile(OLD_DB,DB)
    attrs=list(rows[0])
    numeric_states=set(counts)|{f'old_{k}' for k in NAMES}
    write_layer(DB,'hex_250_recalculated','MultiPolygon',rows,[grid.features[r['hex_id']].geometry() for r in rows],
                int_fields=numeric_states)
    published={f['hex_id']:bytes(f.geometry().asWkb()) for f in layer(DB,'hex_250_recalculated').getFeatures()}
    assert set(published)==set(grid.features)
    assert all(published[k]==bytes(f.geometry().asWkb()) for k,f in grid.features.items())
    graphic_rows=[]
    graphic_geometry=[]
    for r in rows:
        types=[k for k in ('z1','z2','z3') if r[k]==1]
        if not types:
            continue
        h=r['hex_id']
        for key,g in zip(types,partition(grid.geom[h],len(types))):
            graphic_rows.append(dict(hex_id=h,type=key,type_name=NAMES[key],inherited_only=int(not r[f'{key}_direct_n'])))
            graphic_geometry.append(g)
    write_layer(DB,'recalculated_graphics','MultiPolygon',graphic_rows,graphic_geometry)
    object_rows=[]
    geometry_index=defaultdict(list)
    ev=[]
    uncertain=[]
    for u in units.values():
        k=u.object_id
        row=dict(object_id=k,name=u.name,unit_type=u.family,geometry_type=family(u.geometry),
            geometry_source=u.geometry_source,precision=u.precision,scope=u.scope,
            quantile_sample=int(u.eligible and bool(u.intersections)),hex_n=len(u.intersections),
            old_O=u.original.get('O'),old_C=u.original.get('C'),old_M=u.original.get('M'),**u.result)
        object_rows.append(row)
        for m,reasons in sorted(u.uncertain.items()):
            if u.result.get(m) is None or m in ('O','C','M','V'):
                uncertain.append(dict(object_id=k,name=u.name,variable=m,reason=reasons))
        if u.geo==1 and u.geometry is not None:
            geometry_index[family(u.geometry)].append((row,u.geometry))
        ev.extend(e for records in u.evidence.values() for e in records)
    object_schema=list(dict.fromkeys(k for r in object_rows for k in r))
    for kind,tab in geometry_index.items():
        a,b=zip(*tab)
        write_layer(DB,'classified_'+kind,GEOM_TYPES[kind],a,b,schema=object_schema,
                    int_fields=numeric_states|{'O','C','M','V','REC','L','N_CONFLICT'})
    for v in ('service_rest_areas','heritage_forming_buildings','heritage_forming',
              'heritage_okn_register','heritage_forming_register'):
        save(DB,layer(paths[v],v),v)
    compare_rows=[{'condition':k,**{f'{unit}_{v if v is not None else "NULL"}':counter[v] for unit,counter in
                   zip(('objects','hex'),c) for v in (1,0,None)}} for k,c in counts.items()]
    criteria=[]
    for category,items,columns,id_field in (
        ('CONFLICT_EVIDENCE',conflicts,('resident_source','identified_place','identified_tourism_activity',
           'identified_local_interest_or_practice','explicit_negative_relationship','CONFLICT_EVIDENCE'),'affected_object_id'),
        ('LINK',linkage,('identified_node_A','identified_node_B','distinct_nodes','spatially_defined_connection',
           'connection_supported_by_existing_spatial_analysis','LINK'),'object_id'),
        ('Z4_RISK',risks,('SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP'),'affected_object_id'),
        ('Z5',restrictions,('has_document','geometry_verified','action_defined','profile_checked','physical_obstacle',
           'alternatives_checked','network_segment_checked','necessary_connection','verification_status'),'object_id'),
    ):
        for column in columns:
            applicable=[r for r in items if column in r]
            for v in (1,0,None):
                matching=[r for r in applicable if r[column]==v]
                object_ids={r[id_field] for r in matching}&units.keys()
                affected=set().union(*(units[key].intersections.keys() for key in object_ids))
                criteria.append(dict(group=category,criterion=column,value=v,records=len(matching),objects=len(object_ids),cells=len(affected)))
    combinations=[dict(combination=k or 'без положительного типа',cells=v) for k,v in
                  sorted(Counter(r['combination'] for r in rows).items(),key=lambda r:(-r[1],r[0]))]
    sensitivity=[dict(quantile=pct,objects_1=counts[f'z2_Q{pct}'][0][1],objects_0=counts[f'z2_Q{pct}'][0][0],
                      objects_NULL=counts[f'z2_Q{pct}'][0][None],cells_1=counts[f'z2_Q{pct}'][1][1],
                      cells_0=counts[f'z2_Q{pct}'][1][0],cells_NULL=counts[f'z2_Q{pct}'][1][None])
                 for pct in (40,50,60)]
    vars=[dict(variable=a,project_fields=b,rule=c) for a,b,c in VARIABLES]
    excluded=[r for r in object_rows if r['RESOURCE']==1 and r['z2']!=1]
    tables=[
        ('01_Классификация_ячейки','hex_values',rows),
        ('02_Классификация_объекты_участки','object_values',object_rows),
        ('03_Объекты_и_ячейки','object_hex',links),
        ('04_Переменные_и_поля','variables',vars),
        ('05_Пороги','thresholds',quantile_rows),
        ('06_Проверки_и_формулы','checks',compare_rows),
        ('07_Было_стало','comparison',summary),
        ('08_Переходы_между_значениями','transitions',transitions),
        ('09_Чувствительность_потенциала','sensitivity',sensitivity),
        ('10_Ресурсы_вне_потенциала','resource_exclusions',excluded),
        ('11_Свидетельства_конфликтов','observed_conflicts',conflicts),
        ('12_Проверка_риска','conflict_risk',risks),
        ('13_Проверка_ограничений','restriction_checks',restrictions),
        ('14_Ограничения_по_причинам','restriction_causes',reason_rows),
        ('15_Кодировка_свидетельств_жителей','resident_coding',residents),
        ('16_Основания_и_идентификаторы','evidence_register',ev),
        ('17_Объяснения_положительных_решений','zone_explanations',explanation),
        ('18_Причины_NULL','unknown_reasons',uncertain),
        ('19_Сверка_идентичности','identity_matches',identity),
        ('20_Проверка_связей_Т3','link_checks',linkage),
        ('21_Контрольные_места_и_ячейки','focus_cases',control),
        ('22_Сочетания','combinations',combinations),
        ('23_Составные_условия','component_checks',criteria),
    ]
    for filename,tab,records in tables:
        export(filename,records)
        if tab!='hex_values':
            write_layer(DB,tab,'None',records,int_fields=numeric_states|{'O','C','M','V','L','REC','N_CONFLICT','verification_status','q','decision'})

    for f in ('Т4_Локализованные_фрагменты.csv','Т3_Узлы.csv'):
        shutil.copyfile(BASE/'Таблицы'/f,TABLES/f)
    status_counts=Counter(r['classification_status'] for r in rows)
    details=dict(summary=summary,quantiles=quantile_rows,sensitivity=sensitivity,causes=reason_rows[:4],
                 controls=control,status_counts=dict(status_counts),
                 count_object_types=dict(Counter(u.family for u in units.values())),
                 count_resident_codes=dict(Counter(r['code'] for r in residents if r['decision']==1)),
                 checks=compare_rows,conflicts=[r for r in conflicts if r['CONFLICT_EVIDENCE']==1],
                 risks=risks,links=linkage,
                 archival_only_cells=sum(r['z1_archival_only'] for r in rows),
                 missing_restrictions_by_legacy_diagnostic={label:sum(r['old_z5']==1 and r['z5']!=1 and
                         (grid.diagnostics[r['hex_id']].get(k) or 0)>0 for r in rows) for k,label in
                         [('water_m2_6','акватория'),('stairs_m6','лестницы'),('rail_m6','железная дорога'),
                          ('access_m6','ограждения'),('access_points6','проходы')]},
                 unique_confirmed={k:len(set().union(*(u.ids(k) for u in units.values() if u.geo==1 and u.intersections)))
                                   for k in ('O','C','M','V','L','REC','N_CONFLICT')})
    (WORK/'result.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
    print('tables and geometry exported',flush=True)
    QgsProject.instance().clear()


if __name__=='__main__':
    main()
