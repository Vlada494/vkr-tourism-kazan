"""Берёт три показателя Л1.1 и сверяет их по исходным ID свидетельств."""
import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT.parent/"NIR3_LOCAL_STAGE1_QA"/"Л1_Локальные_данные_QA.xlsx"
PANEL={
    "L1":("Использование","H+AE+AH",{"Q_H","Q_AE","Q_AH"}),
    "AX":("Рекомендация впервые","Q_AX",{"Q_AX"}),
    "AY":("Рекомендация знакомому с городом","Q_AY",{"Q_AY"}),
}
FIELDS={"L1":("H","AE","AH"),"AX":("AX",),"AY":("AY",)}

def export(qa,target):
    book=load_workbook(qa,read_only=True,data_only=True)
    def rows(sheet):
        return list(book[sheet].values)[1:]
    source={r[0]:r for r in rows("01_Источники")}
    people={r[0]:r for r in rows("02_Участники") if str(r[0]).startswith("R")}
    current={rid for rid,r in people.items() if r[3]=="Нынешние"}
    assert len(people)==74 and len(current)==63
    evidence={r[0]:r for r in rows("04_Опрос_свидетельства")}
    ready={tuple(r[k] for k in (17,18,0)):r for r in rows("21_Для_карт") if r[16]=="Нынешние"}
    geo={r[0]:r for r in rows("20_Геометрии")}
    names=defaultdict(set)
    for row in rows("11_Справочник_мест"):
        names[row[0]].add(row[2])
    remaps=rows("24_Соответствие_ID")
    pending=defaultdict(list)
    for row in rows("31_Неоднозначные_Л1"):
        if row[1] in current and row[7]:
            pending[row[7]].append(row[0])
    denominators={r[1]:r for r in rows("18_Знаменатели") if r[0]=="Нынешние"}
    all_results={}
    context=[]
    for panel,(indicator,question,questions) in PANEL.items():
        expected=defaultdict(set)
        for eid,e in evidence.items():
            if e[1] in current and e[5]==indicator and e[3] in questions:
                if e[8]:
                    expected[e[8]].add(eid)
                else:
                    context.append({"panel":panel,"evidence":eid,"participant":e[1],"cell":e[4],
                                    "quote":e[6],"scope":e[10],"note":e[16] or ""})
        results=[]
        observed={r[3]:r for r in rows("05_Опрос_места") if tuple(r[:3])==("Нынешние",indicator,question)}
        assert set(expected)==set(observed)
        for pid,row in observed.items():
            _,_,_,_,name,kind,n,total,answered,blank,na,technical,share,ids,eids=row
            assert set(eids.split())==expected[pid]
            assert set(ids.split())=={evidence[e][1] for e in expected[pid]} and len(set(ids.split()))==n
            geo_row=geo[pid]
            table_row=ready[indicator,question,pid]
            assert list(table_row[:16])==list(geo_row)
            assert (table_row[19],table_row[20],table_row[21],table_row[25],table_row[27])==(n,answered,total,ids,eids)
            assert name in names[pid]
            selected=sorted((evidence[e] for e in expected[pid]),key=lambda e:(e[1],e[3],e[4],e[0]))
            cells=sorted({e[4] for e in selected})
            assert set(cells)==set(table_row[26].split())
            results.append({"place_id":pid,"name":name,"kind":kind,"n":n,"answered":answered,"sample":total,
                            "participants":ids.split(),"evidence":eids.split(),"cells":cells,
                            "qa":list(geo_row),"ambiguous_cells":sorted(set(pending[pid])&set(cells)),
                            "refs":[[e[0],e[1],e[3],e[4],e[7]] for e in selected]})
        stats=denominators["Q_"+question if panel=="L1" else question]
        assert all(r["answered"]==stats[3] and r["sample"]==stats[2] for r in results)
        all_results[panel]={"question":question,"indicator":indicator,"answered":stats[3],"substantive":stats[7],
                            "sample":stats[2],"fields":FIELDS[panel],"rows":results}
    active_ids={r["place_id"] for info in all_results.values() for r in info["rows"]}
    assert "L1_8163ea1f090b" not in active_ids
    target.write_text(json.dumps({"panels":all_results,"context":context,
        "workbook":str(qa),"workbook_sha256":sha256(qa.read_bytes()).hexdigest(),
        "project":source["S16"][3],"project_sha256":source["S16"][5],
        "gpkg":source["S17"][3],"gpkg_sha256":source["S17"][5],"survey_path":source["S01"][3],
        "survey_sheet":"Sheet","remaps":[list(r) for r in remaps if r[1] in active_ids]},ensure_ascii=False,indent=2),encoding="utf-8")
    print({k:(len(v["rows"]),v["answered"],v["substantive"]) for k,v in all_results.items()})

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--qa",type=Path,default=QA)
    parser.add_argument("--target",type=Path,default=ROOT/"04_Код/Источники/qa_selected.json")
    args=parser.parse_args()
    export(args.qa.resolve(),args.target.resolve())
