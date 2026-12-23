"""Read the frozen NIR-3 releases and update only the affected T3 calculations."""
from collections import Counter, defaultdict
import csv
import json
from math import ceil
from pathlib import Path
import sqlite3

from qgis.core import QgsGeometry, QgsVectorLayer
from shapely import from_wkb
from shapely.geometry import LineString


def records(path, delimiter=';'):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=delimiter))


def export_csv(path, rows, columns=None):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,columns or list(rows[0]),delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def sql(path, query):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        return [dict(r) for r in db.execute(query)]


def layer(path,name):
    v=QgsVectorLayer(f'{path}|layername={name}',name,'ogr')
    assert v.isValid(),(path,name)
    return v


def geom(f):
    return from_wkb(bytes(f.geometry().asWkb()))


def to_qgis(s, multi=True):
    g=QgsGeometry()
    g.fromWkb(s.wkb)
    if multi:
        g.convertToMultiType()
    return g


def loc(path,fragment=''):
    return path.resolve().as_uri()+('#'+str(fragment) if fragment else '')


def quantile(values,q):
    ordered=sorted(values)
    return ordered[ceil(q*len(ordered))-1] if ordered else 0


def components(items,adjacency):
    left=set(items)
    groups=[]
    while left:
        first=min(left)
        group={first}
        pending=[first]
        left.remove(first)
        for h in pending:
            for nxt in sorted(left & adjacency[h]):
                left.remove(nxt)
                group.add(nxt)
                pending.append(nxt)
        groups.append(group)
    return groups


def t3_snapshot(tour, grid, original_objects, water, neighbors):
    src=tour/'gis/mentions_m.gpkg'
    official=tour/'gis/tourism_series.gpkg'
    tables=tour/'Паспорт_Т3/Расчётные_таблицы'
    correction_path=tour/'tables/Т2_Поправки.json'
    correction=json.loads(correction_path.read_text(encoding='utf-8-sig'))
    correction_evidence=tour/'tables/Т2_Свидетельства_поправок.csv'
    correction_rows=records(correction_evidence,',')
    old={r['hex_id']:r for r in sql(src,'SELECT hex_id,M,O,C,stability,"group" FROM m_hex')}
    assert grid.keys()==old.keys()
    sites=defaultdict(set)
    before_pairs=defaultdict(set)
    m_proof=defaultdict(set)
    objects={r['object_id']:r for r in sql(src,'SELECT * FROM m_catalog')}
    for r in sql(src,'SELECT review_id,object_id FROM m_pair_index'):
        key=r['object_id']
        before_pairs[key].add(r['review_id'])
        h=objects[key]['hex_id']
        if h:
            m_proof[h,r['review_id']].add(key)
    for r in sql(src,'SELECT hex_id,review_id FROM m_hex_reviews'):
        sites[r['hex_id']].add(r['review_id'])
    assert all(old[h]['M']==len(sites[h]) for h in old)
    assert all((h,review) in m_proof for h in old for review in sites[h])
    platform={r['id']:r['site'] for r in records(tour/'source_M/Таблицы/Реестр_570.csv',',')}
    assert len(platform)==570
    after={h:set(s) for h,s in sites.items()}
    object_to_hex={r['object_id']:r['hex_id'] for r in correction['objects']}
    updates=[]
    patched_proof=defaultdict(list)
    for line,r in enumerate(correction_rows,2):
        if not r['action'].startswith('добавлена'):
            continue
        key,rev=r['object_id'],r['review_id']
        h=object_to_hex[key]
        before_pairs[key].add(rev)
        m_proof[h,rev].add(key)
        after[h].add(rev)
        patched_proof[h,rev].append(loc(correction_evidence,line))
    for r in correction['excluded']:
        key=r['object_id']
        assert not objects[key]['hex_id']  # The excluded café had no cell.
        before_pairs.pop(key)
    for r in correction['objects']:
        assert len(before_pairs[r['object_id']])==r['M']
    for r in correction['cells']:
        h=r['hex_id']
        assert len(after[h])==r['M'] and old[h]['M']==r['M_before']
        updates.append({'hex_id':h,'M_before':old[h]['M'],'M_after':len(after[h])})
    assert sum(bool(ids) for ids in after.values())==correction['active_cells']

    old_adjacency=defaultdict(set)
    adj_path=tables/'Смежность_Т3.csv'
    for r in records(adj_path,','):
        if r['used']=='1':
            old_adjacency[r['hex1']].add(r['hex2'])
            old_adjacency[r['hex2']].add(r['hex1'])
    offer={'O':defaultdict(set),'C':defaultdict(set)}
    offer_rows=defaultdict(list)
    for r in sql(official,"SELECT fid,stop_id,kind,program_id,place_id,canonical_name,hex_id,status,source_url,role_in_program FROM program_position WHERE period='актуальный снимок'"):
        h=r['hex_id']
        if h in grid and r['status'] in ('привязано','широкая география') and r['role_in_program']!='состав не установлен':
            k='O' if r['kind']=='официальное' else 'C'
            offer[k][h].add(r['program_id'])
            offer_rows[h].append(r)
    assert all(old[h]['O']==len(offer['O'][h]) and old[h]['C']==len(offer['C'][h]) for h in old)

    def evaluate(ids,adjacency,version):
        eligible={h for h in grid if ids[h] and (offer['O'][h] or offer['C'][h])}
        robust=set(eligible)
        lo_pass=Counter()
        trials=[]
        for label,ql,qh in (('lower',.4,.65),('base',.5,.75),('strict',.6,.85)):
            lo,hi=(quantile([len(ids[h]) for h in eligible],q) for q in (ql,qh))
            upper={h for h in eligible if len(ids[h])>=hi}
            hp=set().union(*(c for c in components(upper,adjacency) if len(c)>=2))
            lp=set().union(*(c for c in components({h for h in eligible if len(ids[h])>=lo},adjacency) if len(c)>=2))
            robust &= hp
            lo_pass.update(lp)
            trials.append({'version':version,'test':label,'eligible':len(eligible),'low':lo,'high':hi,
                           'high_cells':len(upper),'high_connected':len(hp),'low_connected':len(lp),'core_overlap':None})
        groups=[c for c in components(robust,adjacency) if len(c)>=2]
        nucleus=min(groups,key=lambda c:(-len(set().union(*(ids[h] for h in c))),min(c))) if groups else set()
        extra=[c for c in components({h for h,v in lo_pass.items() if v>=2}-nucleus,adjacency) if len(c)>=2]
        for name in sorted(set(platform.values())):
            m={h:sum(platform[r]!=name for r in ids[h]) for h in eligible}
            rem={h for h in eligible if m[h]>0}
            cut=quantile([m[h] for h in rem],.75)
            upper={h for h in rem if m[h]>=cut}
            kept=set().union(*(c for c in components(upper,adjacency) if len(c)>=2))
            trials.append({'version':version,'test':'без '+name,'eligible':len(rem),'low':None,'high':cut,
                           'high_cells':len(upper),'high_connected':len(kept),'low_connected':None,'core_overlap':len(nucleus&kept)})
        return eligible,nucleus,extra,lo_pass,trials

    old_eligible,old_core,old_extra,old_low,before_trials=evaluate(sites,old_adjacency,'исходный')
    old_group={h:'устойчивое ядро' for h in old_core}
    old_group.update({h:'дополнительная концентрация' for group in old_extra for h in group})
    assert all((old[h]['group'] or '')==old_group.get(h,'') and old[h]['stability']==old_low[h] for h in old)
    changed_adj=defaultdict(set,{h:set(n) for h,n in old_adjacency.items()})
    eligible={h for h in grid if after[h] and (offer['O'][h] or offer['C'][h])}
    new_edges=[]
    for h in sorted(eligible-old_eligible):
        a=grid[h]
        for k in neighbors(a):
            if k==h or k not in eligible:
                continue
            b=grid[k]
            if not 220<a.centroid.distance(b.centroid)<270:
                continue
            shared=a.buffer(.035,quad_segs=2).intersection(b).area/.035
            if shared<25:
                continue
            line=LineString([a.centroid,b.centroid])
            wet=sum(line.intersection(w).length for w in water(line))
            new_edges.append({'hex1':h,'hex2':k,'shared_edge_m':round(shared,2),'water_m':round(wet,2),'used':int(wet<=15)})
            if wet<=15:
                changed_adj[h].add(k)
                changed_adj[k].add(h)
    new_eligible,core,extra,low,after_trials=evaluate(after,changed_adj,'исправленный')
    group={h:'устойчивое ядро' for h in core}
    group.update({h:'дополнительная концентрация' for g in extra for h in g})
    per_cell={h:{'T3_M_before':old[h]['M'],'T3_M':len(after[h]),'T3_eligible':int(h in new_eligible),
                 'T3_group':group.get(h),'T3_stability':low[h]} for h in grid}
    group_rows=[]
    for j,hs in enumerate([core,*extra],1):
        if not hs:
            continue
        group_rows.append({'group_id':j,'group':group[min(hs)],'hex_ids':' '.join(sorted(hs)),
                           'hex_n':len(hs),'M':len(set().union(*(after[h] for h in hs))),
                           'O':len(set().union(*(offer['O'][h] for h in hs))),
                           'C':len(set().union(*(offer['C'][h] for h in hs)))})
    node_path=tables/'Узлы_Т3.csv'
    nodes=records(node_path,',')
    new_key=next(iter(object_to_hex))
    temple=original_objects[new_key]
    assert all(r['object_id']!=new_key for r in nodes) and int(temple['O'])>0
    nodes.append({'object_id':new_key,'name':temple['name'],'M':'0','O':temple['O'],'C':temple['C'],
                  'platforms':'0','M_after_drop':'0','selected':'0','stable_tests':'0','anchor':'точка местоположения объекта','why':'поправка Т2'})
    cutoff_before=[quantile([int(r['M']) for r in nodes[:-1]],q) for q in (.65,.75,.85)]
    updated_M={r['object_id']:r['M'] for r in correction['objects']}
    cutoff_after=[quantile([updated_M.get(r['object_id'],int(r['M'])) for r in nodes],q) for q in (.65,.75,.85)]
    for r in nodes:
        k=r['object_id']
        p=Counter(platform[x] for x in before_pairs[k])
        m=updated_M.get(k,int(r['M']))
        assert m==sum(p.values())
        remaining=m-max(p.values(),default=0)
        checks=sum(m>=x and remaining>=max(2,ceil(x/4)) and len(p)>=2 for x in cutoff_after)
        r.update(M_before=int(r['M']),selected_before=int(r['selected']),M=m,platforms=len(p),M_after_drop=remaining,
                 selected=int(checks>=2),stable_tests=checks)
    selected={r['object_id']:r for r in nodes if r['selected']}
    meta={'core_before':len(old_core),'core_after':len(core),'extra_before':sum(len(g) for g in old_extra),
          'extra_after':sum(len(g) for g in extra),'new_extra_cells':sorted(set(group)-set(old_group)),
          'node_cutoffs_before':cutoff_before,'node_cutoffs_after':cutoff_after,'node_selected':len(selected),
          'node_changes':[r['object_id'] for r in nodes if r['selected']!=r['selected_before']]}
    return per_cell,after,offer,offer_rows,m_proof,patched_proof,updates,new_edges,before_trials+after_trials,group_rows,nodes,meta
