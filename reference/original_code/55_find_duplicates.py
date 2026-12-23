from pathlib import Path
from collections import defaultdict,Counter
import json,re,hashlib,difflib,sys,argparse
sys.stdout.reconfigure(encoding='utf-8')
import gzip
p=argparse.ArgumentParser(description='Signal duplicate pairs using word shingles; inspect pairs before excluding.')
p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--size',type=int,choices=[3,6],default=6)
opts=p.parse_args();size=opts.size
rows=json.loads(gzip.decompress(opts.input.read_bytes()).decode('utf-8') if opts.input.suffix=='.gz' else opts.input.read_text(encoding='utf-8'))
exact=defaultdict(list)
for r in rows:exact[r['normalized_clean_sha256']].append(r['id'])
exact_groups=[ids for ids in exact.values() if len(ids)>1]
shingles=[];index=defaultdict(list)
for n,r in enumerate(rows):
    words=re.findall(r'[а-яёa-z0-9]+',r['clean_text'].lower())
    ss={hashlib.blake2b(' '.join(words[i:i+size]).encode(),digest_size=8).digest() for i in range(max(0,len(words)-size+1))}
    shingles.append(ss)
    for s in ss:index[s].append(n)
overlap=Counter()
for ids in index.values():
    if len(ids)>20:continue
    for i,a in enumerate(ids):
        for b in ids[i+1:]:
            if min(len(shingles[a]),len(shingles[b]))>=30:overlap[(a,b)]+=1
near=[]
for (a,b),count in overlap.items():
    if count/min(len(shingles[a]),len(shingles[b]))<(.30 if size==3 else .45):continue
    inter=len(shingles[a]&shingles[b]);union=len(shingles[a]|shingles[b]);j=inter/union if union else 0
    containment=inter/min(len(shingles[a]),len(shingles[b]))
    if j>=(.25 if size==3 else .35) or containment>=.80:
        near.append({'a':rows[a]['id'],'b':rows[b]['id'],'jaccard':round(j,4),'shorter_containment':round(containment,4),'a_chars':rows[a]['clean_chars'],'b_chars':rows[b]['clean_chars'],'a_title':rows[a]['title'],'b_title':rows[b]['title']})
result={'word_shingle_size':size,'exact_normalized_groups':exact_groups,'near_pairs':sorted(near,key=lambda p:-p['jaccard'])}
opts.output.parent.mkdir(parents=True,exist_ok=True)
opts.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
