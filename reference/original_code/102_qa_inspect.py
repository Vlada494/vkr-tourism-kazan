from collections import Counter
from pathlib import Path
import json,sys,sqlite3

BASE=Path("outputs/NIR3_LOCAL_STAGE1")
sys.path.insert(0,str(BASE/"Код"))
from sources import file
t=json.loads((BASE/"Данные/tables.json").read_text("utf-8"))["sheets"]
a={(r[0],r[2]):r[5] for r in t["14_Ответы_и_статусы"][1:]}
f=[r for r in t["12_Проверка"][1:] if r[0]=="Фрагмент вне словаря"]
mode=sys.argv[1]
if mode in ("frag","unmatched"):
    items=f if mode=="frag" else [r for r in t["12_Проверка"][1:] if r[0]=="Без установленного объекта"]
    start,end=map(int,sys.argv[2:4])
    for i,r in enumerate(items,1):
        if start<=i<=end:
            col=r[1].rstrip("0123456789")
            txt=a[r[2],"Q_"+col].replace("\n"," ")
            print(f"{i:03} {r[1]} | {r[4]}"+(f" ← {txt}" if mode=="frag" and txt!=r[4] else ""))
elif mode=="geo":
    con=sqlite3.connect(file("S17").as_uri()+"?mode=ro",uri=True)
    for table in ("places_points","places_lines","places_areas","qa_verified_points","qa_verified_areas","t2_points","t2_wide_lines","t2_wide_areas","t2_compact_areas"):
        columns="canonical_name,geometry_source,precision,verification" if table.startswith("places_") else "name,source_url,precision,basis" if table.startswith("qa_") else "name,geometry_source,precision,verification"
        rows=con.execute(f"select fid,place_id,{columns} from {table} order by fid").fetchall()
        print(table)
        for row in rows:
            print(*row,sep=" | ")
elif mode=="top":
    keep={"Использование","Положительная оценка","Явное избегание","Конкретное неудобство","Неприятная оценка","Рекомендация впервые","Рекомендация знакомому с городом","Редко показывают","Туристская многолюдность","Ограничить популяризацию"}
    counts=Counter()
    for r in t["05_Опрос_места"][1:]:
        if r[0]=="Нынешние" and r[1] in keep and counts[r[1],r[2]]<6:
            counts[r[1],r[2]]+=1
            print(r[1],r[2],r[3],r[4],r[6])
elif mode=="voices":
    for i,r in enumerate((x for x in t["07_Интервью"][1:] if "сверка" in x[8]),1):
        print(f"{i:02} {r[0]} {r[1]} {r[2]} {r[4]} {r[6]} | {r[9]} | {r[14]}")
