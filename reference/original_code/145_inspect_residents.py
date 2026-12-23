from inspect_data import *
from collections import defaultdict,Counter
import re

r=csv_rows(QUAL/'Реестр_кодированных_упоминаний.csv')
d=defaultdict(list)
for x in r:
    if x['source_type']=='survey':
        continue
    topics=set(x['themes'].split('|'))
    if topics&{'everyday','leisure','comfort','own','guest_primary','guest_repeat','guest_alternative','sensitive','tourism_conflict'}:
        d[x['case_id'],x['locator']].append(x)
for (k, loc), rows in d.items():
    print(k,loc,','.join(x['evidence_id'][-3:]+':'+x['place_key']+'('+x['themes']+')' for x in rows))
    s=re.sub(r'\s+',' ',rows[0]['quote'])
    print(s[:750])
