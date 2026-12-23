from inspect_data import *
from collections import defaultdict
import re

d=Path('outputs/НИР-3_Пункт6/Казань_Пункт6.gpkg')
rows=sql(d,"select object_id,name,geometry_type,hex_n,O,C,M,V,z2,H,K,G from object_values where unit_type='named_place' and GEO=1")
g=defaultdict(list)
for r in rows:
    raw=r['name'].lower().replace('ё','е').strip()
    n=' '.join(sorted(re.findall(r'[а-яa-z0-9]+',raw)))
    g[n,r['geometry_type']].append(r)
for k,v in g.items():
    if len(v)>1:
        print(*[(r['object_id'],r['name'],r['hex_n'],r['O'],r['M'],r['z2']) for r in v])
for r in rows:
    if any(x in r['name'].lower() for x in ('горького','савиново','берёзовая роща','березовая роща','урс','миллениум')):
        print('check',r)
