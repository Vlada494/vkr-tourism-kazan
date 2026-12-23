"""Сверяет показатели по листам проверенной базы Л1.1."""
import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT.parent/"NIR3_LOCAL_STAGE1_QA"/"Л1_Локальные_данные_QA.xlsx"
BB_SOURCE_INDICATOR="Туристская многолюдность"
BB_INDICATOR="Места скопления туристов по оценкам жителей"
PANEL={
    "L1":("Использование","H+AE+AH",{"Q_H","Q_AE","Q_AH"}),
    "AX":("Рекомендация впервые","Q_AX",{"Q_AX"}),
    "AY":("Рекомендация знакомому с городом","Q_AY",{"Q_AY"}),
    "BB":(BB_SOURCE_INDICATOR,"Q_BB",{"Q_BB"}),
}
FIELDS={"L1":("H","AE","AH"),"AX":("AX",),"AY":("AY",),"BB":("BB",)}

BP_NOTES={
    'german_switzerland':'Сохранить неурбанизированный уголок, где природа в приоритете. Участник считает такие места важными для баланса.',
    'blue_lakes':'Сберечь Голубые озёра.',
}

def survey_blocks(rows,current,denominators,evidence):
    keys=('Q_BA','Q_BB','Q_BC','Q_BN','Q_BO','Q_BP')
    answers={q:{} for q in keys}
    for rid,group,q,cells,status,value,marked in rows('14_Ответы_и_статусы'):
        if rid in current and q in answers:
            answers[q][rid]={'cell':cells,'status':status,'value':value,'marked':(marked or '').split(' | ')}
    assert all(set(a)==current for a in answers.values())
    themes={(r[2],r[3]):r for r in rows('06_Опрос_темы') if r[0]=='Нынешние' and r[2] in keys}
    dict_bc=next(r[2] for r in rows('03_Вопросы') if r[0]=='Q_BC')
    options=dict(item.split(' = ',1) for item in dict_bc.split(' | '))
    ordered=('Да','Скорее да','Скорее нет','Нет','Затрудняюсь ответить')

    def counts(q,options,multi):
        result=[]
        for code,label in options:
            ids=sorted(rid for rid,row in answers[q].items() if
                       (code in row['marked'] if multi else label==row['value']))
            qa=themes.get((q,label))
            if qa:
                assert len(ids)==qa[4] and set(ids)==set(qa[11].split())
                if qa[12]:
                    assert {evidence[eid][1] for eid in qa[12].split()}==set(ids)
            else:
                assert not ids
            result.append({'code':code,'label':label,'n':len(ids),'ids':ids})
        covered={rid for option in result for rid in option['ids']}
        assert len(covered)==denominators[q][3]
        if not multi:
            assert sum(option['n'] for option in result)==len(covered)
        return result

    ba=counts('Q_BA',[(v,v) for v in ordered],False)
    bo=counts('Q_BO',[(v,v) for v in ordered],False)
    bc=counts('Q_BC',options.items(),True)
    statuses={q:{'answered':denominators[q][3],'blank':denominators[q][4],
        'na':denominators[q][5],'technical':denominators[q][6]} for q in keys}
    bp_rows={}
    for rid,row in answers['Q_BP'].items():
        if row['status']!='Содержательно':
            continue
        places=[{'id':e[8],'name':e[9],'scope':e[10],'raw_name':e[7],'reason':BP_NOTES.get(e[8],'Причина не указана.'),
                 'evidence':eid} for eid,e in evidence.items() if e[1]==rid and e[3]=='Q_BP' and e[8]]
        assert places and all(evidence[p['evidence']][4]==row['cell'] for p in places)
        bp_rows[rid]={**row,'places':places}
    expected={(r[3],rid) for r in rows('05_Опрос_места') if r[0]=='Нынешние' and r[2]=='Q_BP' for rid in r[13].split()}
    assert expected=={(p['id'],rid) for rid,row in bp_rows.items() for p in row['places']}
    assert len(bp_rows)==statuses['Q_BP']['answered']
    for parent,child in [('Q_BA','Q_BB'),('Q_BO','Q_BP')]:
        eligible={rid for rid,row in answers[parent].items() if row['value'] in ('Да','Скорее да')}
        assert eligible=={rid for rid,row in answers[child].items() if row['status']!='Не применим'}
    bn=[{'id':rid,**row} for rid,row in answers['Q_BN'].items() if row['status']=='Содержательно']
    assert len(bn)==statuses['Q_BN']['answered']
    excluded_bb=[{'id':e[1],'cell':e[4],'text':e[6],'role':e[5],'note':(e[16] or '').replace(
                     'В частоту многолюдности не включено.','В подсчёт упоминаний о скоплении туристов не включено.'),'evidence':eid}
                 for eid,e in evidence.items() if e[1] in current and e[3]=='Q_BB' and e[8] and e[5]!=BB_SOURCE_INDICATOR]
    return {'ba':ba,'bo':bo,'bc':bc,'bn':bn,'bp':bp_rows,'statuses':statuses,'excluded_bb':excluded_bb}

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
        all_results[panel]={"question":question,"indicator":BB_INDICATOR if panel=="BB" else indicator,"answered":stats[3],"substantive":stats[7],
                            "sample":stats[2],"fields":FIELDS[panel],"rows":results}
    active_ids={r["place_id"] for info in all_results.values() for r in info["rows"]}
    assert "L1_8163ea1f090b" not in active_ids
    survey=survey_blocks(rows,current,denominators,evidence)
    target.write_text(json.dumps({"panels":all_results,"context":context,"current":sorted(current),"survey":survey,
        "workbook":str(qa),"workbook_sha256":sha256(qa.read_bytes()).hexdigest(),
        "project":source["S16"][3],"project_sha256":source["S16"][5],
        "gpkg":source["S17"][3],"gpkg_sha256":source["S17"][5],"survey_path":source["S01"][3],
        "survey_sheet":"Sheet","remaps":[list(r) for r in remaps if r[1] in active_ids]},ensure_ascii=False,indent=2),encoding="utf-8")
    print({k:(len(v["rows"]),v["answered"],v["substantive"]) for k,v in all_results.items()})
    print('BA «да / скорее да»:',sum(r['n'] for r in survey['ba'][:2]),
          'BO «да / скорее да»:',sum(r['n'] for r in survey['bo'][:2]),'BP:',len(survey['bp']))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--qa",type=Path,default=QA)
    parser.add_argument("--target",type=Path,default=ROOT/"04_Код/Источники/qa_selected.json")
    args=parser.parse_args()
    export(args.qa.resolve(),args.target.resolve())
