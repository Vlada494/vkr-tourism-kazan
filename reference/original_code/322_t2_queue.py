import json,re
from collections import Counter,defaultdict
from t2_extract import *


def quality(r):
    low=norm(r['fragment'])
    a,b=r['start'],r['end']
    lo,hi=parts(low,a,b)
    left,right=low[lo:a],low[b:hi]
    local=left+low[a:b]+right
    ref=r['place_id']
    named=ref is not None
    prior=r['prior']
    if prior=='посещение':
        return 14
    rel,why=direct_relation(low,a,b,[])
    strong=bool(ACTION.search(left[-110:]))
    affirmative=strong and not (OBS.search(left[-38:]) or UNREAL.search(left[-45:]))
    context=norm(r['previous'][-220:]+' '+r['next'][:200])
    clause_self=bool(FIRST.search(local))
    collocate=bool(AFTER.search(left[-45:])) or bool(re.search(r'^(?:,?\s*)?(?:мы|я)\b',right[:25]) and ACTION.search(right[:75]))
    head=bool(re.search(r'^\s*(?:[\d]+[.)]|[•●*—–]|📍)',r['fragment']) or len(r['fragment'].strip())<55)
    if rel or affirmative:
        return 10 if named else 9
    if collocate and (clause_self or FIRST.search(context)):
        return 10
    if r['prior']=='прохождение / проезд' and named:
        return 10
    if head and (LINKED.search(context) and ACTION.search(context) or re.search(r'\b(?:посетили|побывали|мы увидели|гуляли|пошли|следующим)\b',context)):
        return 8
    if clause_self and (AFTER.search(local) or LOCAL_ACTIVITY.search(local)) and not UNREAL.search(local):
        return 7
    if LOCAL_ACTIVITY.search(right[:80]) and clause_self and named:
        return 6
    if head and ACTION.search(context):
        return 5
    if named and prior=='наблюдение' and clause_self and LOCAL_ACTIVITY.search(local):
        return 5
    return 2


def main():
    rs=json.loads((WORK/'candidates.json').read_text(encoding='utf-8'))
    groups=defaultdict(list)
    known=set()
    for r in rs:
        pair=(r['publication_id'],r['place_id'] or '?'+norm(r['original']))
        if r['decision']=='проверить':
            r['priority']=quality(r)
            groups[pair].append(r)
        elif r['decision']=='принято':
            known.add(pair)
    print('manual groups',Counter(max(r['priority'] for r in x) for x in groups.values()))
    print('new manual groups',Counter(max(r['priority'] for r in x) for k,x in groups.items() if k not in known))
    ordered=[]
    for key,m in sorted(groups.items()):
        m.sort(key=lambda r:(-r['priority'],r['start_cp']))
        ordered.append(dict(gid=len(ordered)+1,publication=key[0],place=key[1],already=int(key in known),priority=m[0]['priority'],candidates=m))
    (WORK/'queue.json').write_text(json.dumps(ordered,ensure_ascii=False),encoding='utf-8')
    with (WORK/'queue.tsv').open('w',encoding='utf-8') as f:
        for g in sorted(ordered,key=lambda r:(-r['priority'],r['already'],r['gid'])):
            if g['priority']<7:
                continue
            items=[]
            for i,r in enumerate(g['candidates'][:4],1):
                txt=r['fragment']
                if len(txt)>240:
                    txt=txt[max(0,r['start']-105):min(len(txt),r['end']+115)]
                if len(txt.strip())<75:
                    txt=clean(r['previous'])[-70:]+' ⟪'+clean(txt)+'⟫ '+clean(r['next'])[:95]
                items.append(f"{i} {clean(txt)}")
            f.write(f"{g['gid']}|{g['priority']}|{g['already']}|{g['place']}|"+' /// '.join(items)+'\n')


if __name__=='__main__':
    main()
