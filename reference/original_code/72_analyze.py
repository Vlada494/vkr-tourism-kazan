import json, collections, pathlib, openpyxl

src=pathlib.Path('C:/Users/Vlada/Desktop/казань/2026-10-14 Опрос жителей Казани о восприятии города и туристических мес.xlsx')
w=openpyxl.load_workbook(src,read_only=True,data_only=True)
s=w.worksheets[0]
rows=list(s.iter_rows(values_only=True))
headers=list(rows[0])
data=[list(r)+[None]*(len(headers)-len(r)) for r in rows[1:] if any(v is not None for v in r)]
out={'source':src.name,'headers':headers,'rows':data}
pathlib.Path('work/source.json').write_text(json.dumps(out,ensure_ascii=False,default=str),encoding='utf-8')
print('ROWS',len(data),'COLUMNS',len(headers),'DUPLICATE_IDS',len(data)-len(set(r[0] for r in data)))
print('DATES',min(r[1] for r in data),max(r[1] for r in data))
for j,h in enumerate(headers):
    c=collections.Counter(str(r[j]).strip() for r in data if r[j] is not None and str(r[j]).strip())
    print(json.dumps({'col':j,'header':h,'answered':sum(c.values()),'unique':len(c),'top':c.most_common(12) if j not in [0,1,2,3,79] else []},ensure_ascii=False))
