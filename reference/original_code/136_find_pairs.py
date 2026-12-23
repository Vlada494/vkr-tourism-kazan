from inspect_data import *
from collections import defaultdict
import itertools,re
d=Path('outputs/НИР-3_Пункт6/Казань_Пункт6.gpkg')
rows={r['object_id']:r for r in sql(d,"select object_id,name,geometry_type,hex_n,O,C,M,V,z2,H,K,G from object_values where unit_type='named_place' and GEO=1")}
cells=defaultdict(set)
for r in sql(d,'select hex_id,object_id from object_hex'):
    if r['object_id'] in rows:
        cells[r['hex_id']].add(r['object_id'])
seen=set()
stop=set('дом зданию здание казань казани г д казанский казанская имени им рт татарстан республика улица ул парк сквер центр театр музей государственный спортивный общественный детский памятник бывший бывшая территория тц трц трк жк школа культурный локатор'.split())
for keys in cells.values():
    for a,b in itertools.combinations(sorted(keys),2):
        if (a,b) in seen:
            continue
        seen.add((a,b))
        x,y=rows[a],rows[b]
        if not (max(x['z2'] or 0,y['z2'] or 0) or a.islower() and b.islower()):
            continue
        def tokens(x):
            return set(re.findall(r'[a-zа-я]{3,}',x['name'].lower().replace('ё','е')))-stop
        xx,yy=tokens(x),tokens(y)
        if not xx or not yy:
            continue
        common=xx&yy
        if len(common)>=2 and (xx<=yy or yy<=xx or len(common)/len(xx|yy)>.48) or xx==yy:
            print(a,b,x['name'][:92],'|',y['name'][:92], 'Q',x['z2'],y['z2'],'OM',x['O'],x['M'],y['O'],y['M'])
