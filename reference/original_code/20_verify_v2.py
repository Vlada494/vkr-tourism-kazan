"""Check frozen inputs, literal links, chart-to-map counts and presentation geometry."""
import argparse
from collections import defaultdict
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET
from common import rows,read,save,ro,digest
from context_v2 import FILES
from map_account import PREFERRED,WATER_BODIES

def xml(p):
    with zipfile.ZipFile(p) as z:
        return ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".qgs"))))

def verify_map_counts(g,t,reviews,cart):
    with ro(g/"tourism_series.gpkg") as offer:
        t1={}
        for kind,field in (("официальное","official_n"),("коммерческое","commercial_n")):
            counts=dict(offer.execute(f"SELECT hex_id,{field} FROM hex_metrics WHERE {field}>0"))
            calculated=dict(offer.execute(
                "SELECT hex_id,count(DISTINCT program_id) FROM program_position "
                "WHERE kind=? AND period='актуальный снимок' AND coalesce(hex_id,'')<>'' GROUP BY hex_id",(kind,)))
            assert counts==calculated
            t1[kind]={"cells":len(counts),"max_per_cell":max(counts.values())}

    corrections=read(t/"Т2_Поправки.json")
    assert corrections==cart["t2_correction"]
    evidence=rows(t/"Т2_Свидетельства_поправок.csv")
    added=defaultdict(set);removed=defaultdict(set)
    for row in evidence:
        review_id=row["review_id"];text=reviews[review_id]["text"]
        a,b,c,d=map(int,(row["quote_start"],row["quote_end"],row["start"],row["end"]))
        assert a<=c<d<=b and text[a:b]==row["quote"] and text[c:d]==row["surface"]
        (removed if row["action"].startswith("исключено") else added)[row["object_id"]].add(review_id)
    assert len(evidence)==sum(map(len,added.values()))+sum(map(len,removed.values()))
    with ro(g/"mentions_m.gpkg") as base,ro(g/"t2_corrections.gpkg") as delta:
        assert delta.execute("PRAGMA quick_check").fetchone()[0]=="ok"
        catalog=dict(base.execute("SELECT object_id,M FROM m_catalog"))
        pairs=defaultdict(set)
        for k,r in base.execute("SELECT object_id,review_id FROM m_pair_index"):pairs[k].add(r)
        assert catalog=={k:len(v) for k,v in pairs.items()}
        assert all(pairs[k]==v for k,v in removed.items())
        assert corrections["places"]==len((catalog.keys()|added.keys())-removed.keys())
        assert corrections["reviews"]==len(reviews)
        cells={r["hex_id"]:r for r in corrections["cells"]}
        for r in corrections["objects"]:
            key,h=r["object_id"],r["hex_id"]
            assert not (added[key]&pairs[key])
            assert r["M"]==len(added[key]|pairs[key])
            stored=delta.execute("SELECT M FROM t2_corrected_objects WHERE object_id=? AND hex_id=?",(key,h)).fetchone()
            assert stored[0]==r["M"]
            previous={q[0] for q in base.execute("SELECT review_id FROM m_hex_reviews WHERE hex_id=?",(h,))}
            assert cells[h]["M_before"]==len(previous)
            assert cells[h]["M"]==len(previous|added[key])
            original=base.execute("SELECT geom FROM m_hex WHERE hex_id=?",(h,)).fetchone()
            changed=delta.execute("SELECT M,geom FROM t2_corrected_hex WHERE hex_id=?",(h,)).fetchone()
            assert changed["M"]==cells[h]["M"] and changed["geom"]==original["geom"]
        active=base.execute("SELECT count(*) FROM m_hex WHERE M>0").fetchone()[0]
        assert corrections["active_cells"]==active+sum(r["M_before"]==0 for r in cells.values())

        groups=base.execute('SELECT "group",count(*),sum(hex_n) FROM m_clusters GROUP BY "group"').fetchall()
        t3={group:{"groups":n,"cells":hexes} for group,n,hexes in groups}
        t3["shown_nodes"]=base.execute("SELECT count(*) FROM m_nodes").fetchone()[0]
        t3["routes"]=base.execute("SELECT count(*) FROM m_routes").fetchone()[0]
        assert t3["shown_nodes"]==14 and t3["routes"]==3
    return {"T1":t1,"T2":corrections,"T3":t3}

def verify(source,previous,out):
    t=out/"tables";g=out/"gis";m=source/"Таблицы"
    s=read(t/"t4_summary.json");cart=read(out/"Картографический_контроль.json")
    for name,h in s["source_sha"].items():assert digest(m/name)==h
    for name,h in s["algorithm_sha"].items():assert digest(out/"code"/name)==h
    for name,h in cart["old_immutable"].items():assert digest(g/name)==h
    reviews={r["id"]:r for r in rows(m/"Реестр_570.csv")}
    series=verify_map_counts(g,t,reviews,cart)
    places={r["object_id"]:r for r in rows(m/"Частоты_M.csv")}
    cover=rows(t/"Т4_Покрытие_570.csv")
    assert len(reviews)==len(cover)==570 and len(places)==348 and set(reviews)=={x["review_id"] for x in cover}
    e=rows(t/"Т4_Все_тематические_свидетельства.csv")
    es={x["evidence_id"]:x for x in e};assert len(es)==len(e)==s["evidence"]
    scope=defaultdict(set)
    for z in e:
        tx=reviews[z["review_id"]]["text"];a,b,c,d=map(int,(z["quote_start"],z["quote_end"],z["match_start"],z["match_end"]))
        assert a<=c<d<=b and tx[a:b]==z["quote"] and tx[c:d]==z["reason"]
        assert reviews[z["review_id"]]["site"]==z["site"]
        if z["scope"]=="local":
            i,j=map(int,(z["anchor_start"],z["anchor_end"]))
            assert a<=i<j<=b and tx[i:j]==z["anchor_surface"] and z["object_id"] in places
        else:assert not z["object_id"]
        scope[z["code"],z["scope"]].add(z["review_id"])
    for nm in FILES.values():
        for v in rows(t/(nm+".csv")):
            c=v["code"]
            loc,city=scope[c,"local"],scope[c,"city"]
            ids=set().union(*(scope[c,k] for k in ("city","local","ambiguous","unlocated")))
            assert list(map(int,(v["local_reviews"],v["city_reviews"],v["unique_reviews"],v["both_city_local"])))==list(map(len,(loc,city,ids,loc&city)))
    show=defaultdict(set);spatial={}
    for x in rows(t/"Т4_Объекты_на_картах.csv"):
        k=x["code"],x["object_id"]
        rr=set(x["review_ids"].split("|"))
        assert len(rr)==int(x["n"])
        spatial[k]=int(x["n"])
        show[k[0]]|=rr
    assert not any(k in WATER_BODIES|{"kaban_bank"} for (c,k) in spatial if c in {"walk","waterfront","scenic"})
    assert {k for (c,k) in spatial if c=="scenic"}=={"kremlin_bank"}
    assert len(spatial)==cart["thematic_geometries_inside_kazan"]
    for theme in read(t/"t4_maps.json"):
        code=theme["code"]
        assert len(show[code])==theme["shown_reviews"]
        assert sum(c==code for c,_ in spatial)==theme["shown_objects"]
    coastal=rows(t/"Т4_Сверка_береговых_привязок.csv")
    assert len({x["review_id"] for x in coastal if x["status"]=="mapped"})==spatial["scenic","kremlin_bank"]
    for x in coastal:
        text=reviews[x["review_id"]]["text"]
        assert text[int(x["quote_start"]):int(x["quote_end"])]==x["quote"]
    for z in rows(t/"Т4_Сверка_диаграмм_и_карт.csv"):
        d=lambda name:int(z[name])
        assert d("excluded")==sum(d(k) for k in PREFERRED)
        assert d("local_reviews")==d("shown_from_local")+d("excluded")
        assert d("shown_reviews")==d("shown_from_local")+d("added_on_map")
        if z["version"]=="v2":assert d("shown_reviews")==len(show[z["code"]])
    with ro(g/"mentions_m.gpkg") as old,ro(g/"t4_theme_v2.gpkg") as db:
        assert db.execute("PRAGMA quick_check").fetchone()[0]=="ok"
        assert db.execute("SELECT count(*) FROM t4_evidence").fetchone()[0]==len(e)
        actual={}
        for suffix in ("points","lines","areas"):
            src={r["object_id"]:r["geom"] for r in old.execute("select object_id,geom from m_places_"+suffix)}
            for r in db.execute("select code,object_id,n,geom from t4_"+suffix):
                assert r["geom"]==src[r["object_id"]]
                actual[r["code"],r["object_id"]]=r["n"]
        assert actual==spatial
    proj=xml(g/"Kazan_NIR3_T1-T4_v2.qgz")
    orig=xml(g/"source_T1_T3_template.qgz")
    layers=lambda p:{x.findtext("id"):x for x in p.findall("./projectlayers/maplayer")}
    aa,bb=layers(orig),layers(proj)
    assert set(aa)<set(bb)
    for k in aa:
        assert aa[k].findtext("datasource")==bb[k].findtext("datasource")
        r0,r1=aa[k].find("renderer-v2"),bb[k].find("renderer-v2")
        if r0 is not None:
            attrs=lambda r:[(n.get("filter"),n.get("label")) for n in r.findall(".//rule")]
            assert attrs(r0)==attrs(r1)
    xmin,ymin,xmax,ymax=cart["admin_bbox"]
    layouts=proj.findall("./Layouts/Layout")
    assert len(layouts)==cart["layout_n"]==7
    leaders=0
    references=0
    for layout in layouts:
        items=layout.findall(".//LayoutItem")
        titles=[item.get("labelText","").casefold() for item in items]
        removed_labels=("казань целиком","увеличенный фрагмент","openstreetmap","привязаны",
                        "ромб —","охват карт","подложка ©")
        assert not any(fragment in title for title in titles for fragment in removed_labels)
        leaders+=sum(item.get("id")=="inset_leader" for item in items)
        references+=sum(item.get("id")=="t1_reference_frame" for item in items)
        name=layout.get("name","")
        if name.startswith("02 "):
            for item in (i for i in items if i.get("id") in {"m2_overview","m2_detail"}):
                sources=[bb[q.text].findtext("datasource") for q in item.findall("./LayerSet/Layer")]
                assert any("layername=t2_corrected_hex" in v for v in sources)
                assert any("layername=t2_corrected_objects" in v for v in sources)
                assert len([v for v in sources if "layername=m_hex|" in v and "NOT IN" in v])==1
        elif name.startswith("Т4."):
            panels=[i for i in items if i.find("Extent") is not None]
            assert len(panels)==1
            codes={r["code"] for r in read(t/"t4_maps.json") if name.startswith(
                {"scenario":"Т4.1 ","positive":"Т4.2 ","problem":"Т4.3 "}[r["group"]])}
            sources=[bb[q.text].findtext("datasource") for q in panels[0].findall("./LayerSet/Layer")]
            assert all(sum(f"'{c}'" in s and "|layername=t4_" in s for s in sources)==3 for c in codes)
    assert leaders==2 and references==2
    city_n=0
    for l in cart["layouts"]:
        for u in l["items"]:
            assert u["water"]
            if u["city"]:
                city_n+=1
                assert u["xmin"]<=xmin and u["ymin"]<=ymin and u["xmax"]>=xmax and u["ymax"]>=ymax
                assert (ymax-ymin)/(u["ymax"]-u["ymin"])>.87
    assert city_n==4
    for pair in cart["layouts"][:2]:
        x,y=pair["items"]
        assert all(x[k]==y[k] for k in ("xmin","xmax","ymin","ymax","scale","mm"))
    if (out/"Независимая_разметка_48.xlsx").exists():
        from openpyxl import load_workbook
        w=load_workbook(out/"Независимая_разметка_48.xlsx",read_only=True,data_only=True)
        assert w.sheetnames==["Инструкция","Разметка","Просмотрено","Тексты","Кодбук","Объекты"]
        assert len(list(w["Просмотрено"].values))==49 and len(list(w["Объекты"].values))==349
        parts=defaultdict(str)
        for _,k,_,j,off,text in list(w["Тексты"].values)[1:]:
            assert len(parts[k])==off
            parts[k]+=text
        assert len(parts)==48 and all(v==reviews[k]["text"] for k,v in parts.items())
        assert all(not z[0] for z in list(w["Разметка"].values)[1:])
        w.close()
    save(out/"Проверка_Т4_v2.json",dict(reviews=len(cover),literal_evidence=len(e),catalog=len(places),
        layouts=cart["layout_n"],full_city_windows=city_n,inset_leaders=leaders,t1_reference_frames=references,
        source_qgis_layers_preserved=len(aa),
        map_category_objects=len(spatial),result="OK"))
    save(out/"Проверка_серии_Т1–Т4.json",series|{"T4":{"mapped_category_place_pairs":len(spatial),"sheets":3},
         "presentation":{"sheets":len(layouts),"full_city_windows":city_n},"result":"OK"})
    print("Проверены входы, цитаты, счёт, карты и книга для разметки.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source","previous","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();verify(a.source,a.previous,a.out)
