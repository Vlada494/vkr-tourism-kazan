"""Build M/O/C layers and audit tables in the preserved 250 m grid; no network."""
from collections import Counter,defaultdict
from itertools import combinations
from math import ceil
from pathlib import Path
import argparse
import json
import re

from qgis.core import (
    QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsField,
    QgsGeometry,QgsPointXY,QgsProject,QgsRectangle,QgsSpatialIndex,QgsVectorFileWriter,QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant

from content_m import open_ro,read_csv,out_csv,obj,namekeys,KEYS

CRS="EPSG:32639"
GEOLAYERS=("places_points","places_lines","places_areas","t2_points","t2_compact_areas","t2_wide_areas",
           "t2_wide_lines","qa_verified_points","qa_verified_areas","f3_t2_shore")
BROAD_KINDS={"street","linear","park","garden","district","broad","complex","water","embankment","bridge","beach"}
BROAD_IDS={"kremlin","chasha_shore","st_slaboda","rivera","station","north_station","riverport","blue_lakes",
           "zoo","allreligions","kfu","krylay","korston"}
WATER_NAMES={"kazanka":"Казанка","volga":"Волга","kaban":"Нижний Кабан","sredniy_kaban":"Средний Кабан",
             "upper_kaban":"Верхний Кабан","protok_lake":"Проточное озеро"}
ARCHIVE_AREAS={"kfu":"relation/14238623","kachalov":"way/143058762",
               "hotel_riviera":"way/83289881","water_riviera":"way/63205420",
               "palace_church":"way/90161960","temple_cross":"relation/3974311","catholic_cross":"way/104635635",
               "chempark":"way/41459503","uritsky":"relation/14172354"}
PINNED_POINTS={
    "st_slaboda":("node/3688565521","условная точка исторического района; контур не установлен"),
    "sukon_area":("node/10543003748","условная точка исторического района; контур не установлен"),
    "metro_kozya":("node/9022339007","опорная точка станции метро из локального OSM"),
    "metro_sukon":("node/9022338988","опорная точка станции метро из локального OSM"),
}
EXACT_TYPES={"точка","контур малого объекта"}
REC_FIELDS={"object_id":str,"object":str,"category":str,"kind":str,"parent_id":str,"M":int,"share_pct":float,
            "O":int,"C":int,"geo_type":str,"precision":str,"hex_id":str,"geometry_source":str,
            "source_place_id":str,"identity_evidence":str,"M_previous":int}
HEX_FIELDS={"hex_id":str,"M":int,"O":int,"C":int,"m_noplatform":int,"platforms":int,"n_objects":int,
            "stability":int,"group":str}
NODE_FIELDS={"object_id":str,"name":str,"M":int,"O":int,"C":int,"platforms":int,
             "M_after_drop":int,"selected":int,"stable_tests":int,"anchor":str,"why":str}


def load(path,name):
    l=QgsVectorLayer(str(path.resolve())+"|layername="+name,name,"ogr")
    if not l.isValid():
        raise ValueError(f"Некорректный слой {path.name}:{name}")
    return l

def g_union(geoms):
    good=[g for g in geoms if g and not g.isEmpty()]
    if not good:return None
    return QgsGeometry(good[0]) if len(good)==1 else QgsGeometry.unaryUnion(good)

def clean(g,typ):
    x=QgsGeometry(g)
    if x.type()!=typ or x.isEmpty():
        return None
    if typ==QgsWkbTypes.PolygonGeometry and not x.isGeosValid():
        x=x.makeValid()
        if x.type()!=typ or x.isEmpty():
            return None
    x.convertToMultiType()
    return x

def dest_layer(path,name,wkb,cols,data):
    l=QgsVectorLayer(wkb+("?crs="+CRS if wkb!="None" else ""),name,"memory")
    dp=l.dataProvider()
    dp.addAttributes([QgsField(k,{str:QVariant.String,int:QVariant.Int,float:QVariant.Double}[v]) for k,v in cols.items()])
    l.updateFields()
    fs=[]
    for a,g in data:
        f=QgsFeature(l.fields())
        f.setAttributes([a.get(k) for k in cols])
        if g is not None:f.setGeometry(g)
        fs.append(f)
        if len(fs)==250:
            assert dp.addFeatures(fs)[0];fs=[]
    if fs:assert dp.addFeatures(fs)[0]
    l.updateExtents()
    o=QgsVectorFileWriter.SaveVectorOptions()
    o.driverName="GPKG";o.layerName=name;o.fileEncoding="UTF-8"
    if path.exists():o.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    r=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(path),QgsProject.instance().transformContext(),o)
    if r[0]!=QgsVectorFileWriter.NoError:raise RuntimeError((name,r))

def qpct(values,q):
    v=sorted(values)
    return v[max(0,ceil(q*len(v))-1)] if v else 0

def grid_components(items,adj):
    left=set(items);groups=[]
    while left:
        start=min(left);left.remove(start)
        stack=[start];seen={start}
        while stack:
            h=stack.pop()
            ns=left&adj[h];left-=ns;seen|=ns;stack.extend(sorted(ns))
        groups.append(seen)
    return groups


def run(a):
    app=QgsApplication([],False);app.initQgis()
    if hasattr(app,"setMaxThreads"):app.setMaxThreads(1)
    qproj=QgsProject.instance()
    cat=json.loads((a.tables/"object_catalog.json").read_text(encoding="utf-8"))
    xwalk=json.loads((a.tables/"gazetteer_crosswalk.json").read_text(encoding="utf-8"))
    texts=read_csv(a.tables/"Реестр_570.csv")
    psite={r["id"]:r["site"] for r in texts}
    pairs=read_csv(a.tables/"Пары_M.csv")
    by_obj=defaultdict(set)
    for r in pairs:by_obj[r["object_id"]].add(r["review_id"])
    grid=load(a.source,"hex_reference")
    hexes={f.id(): (str(f["hex_id"]),f.geometry(),QgsPointXY(float(f["center_e"]),float(f["center_n"]))) for f in grid.getFeatures()}
    assert len(hexes)==len({v[0] for v in hexes.values()})==11572
    by_hex={h:(g,c) for h,g,c in hexes.values()}
    sidx=QgsSpatialIndex(grid.getFeatures())
    bound=next(load(a.source,"kazan_boundary").getFeatures()).geometry()
    with open_ro(a.source) as con:
        gzt={r["place_id"]:dict(r) for r in con.execute("SELECT * FROM gazetteer")}
        offers=[dict(r) for r in con.execute("SELECT * FROM program_position WHERE period='актуальный снимок'")]
        links=[dict(r) for r in con.execute("SELECT * FROM f3_links")]
        lproof=[dict(r) for r in con.execute("SELECT * FROM f3_link_sources")]
    by_g=defaultdict(list)
    need_geo={k for p in cat for k in p["gazetteer_ids"]}|set(by_obj)
    for name in GEOLAYERS:
        l=load(a.source,name)
        for f in l.getFeatures():
            k=str(f["place_id"])
            if k not in need_geo:continue
            geo=f.geometry()
            if geo.isNull() or geo.isEmpty():continue
            by_g[k].append((name,geo,gzt.get(k,{})))
    verified_archive={}
    for f in load(a.old_geometry,"review_places_point").getFeatures():
        k=str(f["place_key"]);source=str(f["geo_source"] or "")
        if (k in need_geo and str(f["geo_kind"])=="Опорная точка" and source.startswith("Набор НИР-3")
                and not f.geometry().isEmpty() and f.geometry().intersects(bound)):
            verified_archive[k]=(f.geometry(),source)
    # Saved water bodies are not clipped on the map. Their full geometry is retained.
    waters=defaultdict(list)
    water_layer=load(a.base,"water")
    for f in water_layer.getFeatures():
        if (n:=obj(str(f["name"]))) in {obj(x) for x in WATER_NAMES.values()}:
            waters[n].append((f.geometry(),str(f["osm_id"])))
    need_roads={obj(n) for p in cat for n in p.get("local_names",[])}
    roads=defaultdict(list)
    for f in load(a.source,"osm_context_streets").getFeatures():
        if (n:=obj(str(f["name"]))) in need_roads:
            roads[n].append((str(f["osm_way_id"]),f.geometry()))
    raw={}
    for fn in ("osm_named_public_places.json","osm_city_named_streets.json","osm_local_linear_geometries.json"):
        for e in json.loads((a.osm/fn).read_text(encoding="utf-8"))["elements"]:
            key=f'{e["type"]}/{e["id"]}'
            if key not in raw or e.get("geometry") or e.get("members"):
                raw[key]=e
    trans=QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),grid.crs(),qproj)
    wanted=set(ARCHIVE_AREAS.values())
    archive={r["osm"]:r for r in json.loads(a.osm_areas.read_text(encoding="utf-8")) if r["osm"] in wanted}

    def old_osm_area(ref):
        x=archive[ref]["geometry"]
        polys=x["coordinates"] if x["type"]=="MultiPolygon" else [x["coordinates"]]
        g=QgsGeometry.fromMultiPolygonXY([[[QgsPointXY(float(v[0]),float(v[1])) for v in ring]
                                           for ring in poly] for poly in polys])
        g.transform(trans)
        return g

    def osm_shapes(ids,typ):
        result=[]
        for k in ids:
            e=raw.get(k,{})
            if e.get("geometry"):
                vs=[QgsPointXY(float(v["lon"]),float(v["lat"])) for v in e["geometry"]]
                if typ=="area" and len(vs)>3 and vs[0]==vs[-1]:
                    gg=QgsGeometry.fromPolygonXY([vs])
                elif typ=="line" and len(vs)>1:
                    gg=QgsGeometry.fromPolylineXY(vs)
                else:continue
            elif typ=="point" and (e.get("center") or "lat" in e):
                v=e.get("center",e)
                gg=QgsGeometry.fromPointXY(QgsPointXY(float(v["lon"]),float(v["lat"])))
            else:continue
            gg.transform(trans)
            if gg.intersects(bound):result.append((k,gg))
        return result

    kinds={}; summary=[]; sites=defaultdict(set); audits=[]
    geoms={}; symbols={}; supports=defaultdict(set); loc_coverage=Counter()
    for p in cat:
        k=p["object_id"]
        n=int(p["M"])
        assert n==len(by_obj[k]) and 0<n<=570
        broad=p["kind"] in BROAD_KINDS or k in BROAD_IDS
        cand=[(sid,name,g,attrs) for sid in dict.fromkeys([k,*p["gazetteer_ids"]]) for name,g,attrs in by_g[sid]]
        # A broad object's points never feed M on hexes.
        cand.sort(key=lambda t: (t[0]!=k,{"f3_t2_shore":0,"t2_compact_areas":1,"qa_verified_areas":1,
            "t2_wide_areas":2,"t2_wide_lines":2,"qa_verified_points":2,"places_areas":3,"places_lines":3,
            "t2_points":4,"places_points":5}[t[1]],t[0]))
        use=None;source="";source_id="";prec="нет надёжной геометрии"
        if k in WATER_NAMES and (w:=waters.get(obj(WATER_NAMES[k]))):
            use=g_union([gg for gg,_ in w]);source="Локальный слой воды OSM: "+"|".join(s for _,s in w)
            prec="именованный контур водного объекта"
        elif k in ARCHIVE_AREAS and ARCHIVE_AREAS[k] in archive:
            source_id=ARCHIVE_AREAS[k];use=old_osm_area(source_id)
            source="Сохранённые полигоны OSM: "+source_id
            prec="именованный контур OSM; проверен тип или адрес"
        elif k in PINNED_POINTS and (q:=osm_shapes([PINNED_POINTS[k][0]],"point")):
            source_id,use=q[0];prec=PINNED_POINTS[k][1]
            source="Локальный снимок OSM: "+source_id
        else:
            best=next((t for t in cand if t[2].type()!=QgsWkbTypes.PointGeometry and t[2].intersects(bound)),None)
            if best:
                source_id,layer,use,attrs=best
                source=attrs.get("geometry_source") or "Локальная проверенная геометрия НИР-3: "+layer
                prec="исходная линия / контур именованного места"
            else:
                typ="line" if p["kind"] in {"street","linear","embankment","bridge"} else "area"
                src=osm_shapes(p["osm_candidates"],typ)
                if typ=="line" and not src:
                    src=[(i,g) for n in p.get("local_names",[]) for i,g in roads[obj(n)]]
                if src and (typ=="line" or len(src)==1):
                    use=g_union([g for _,g in src]);source="Локальный снимок OSM: "+"|".join(x for x,_ in src)
                    prec="именованная ось OSM" if typ=="line" else "именованный контур OSM"
                if use is None:
                    point=next((t for t in cand if t[2].type()==QgsWkbTypes.PointGeometry and t[2].intersects(bound)),None)
                    if point:
                        source_id,layer,use,attrs=point
                        source=attrs.get("geometry_source") or "Проверенная точка НИР-3: "+layer
                        prec="условная точка крупного объекта" if broad else "проверенная опорная точка малого объекта"
                    else:
                        src=osm_shapes(p["osm_candidates"],"point")
                        if src and all(g.distance(src[0][1])<=28 for _,g in src):
                            src.sort(key=lambda z:(not z[0].startswith("node/"),z[0]))
                            source_id,use=src[0]
                            source="Локальный снимок OSM: "+source_id
                            prec=("точка именованного малого объекта OSM" if source_id.startswith("node/") and not broad
                                  else "условная точка (центр контура или крупный объект)")
                        elif src:
                            prec="несколько одноимённых точек: привязка не выбрана"
        if use is None and k in verified_archive and not prec.startswith("несколько одноимённых"):
            use,src=verified_archive[k]
            source="Архивная геопривязка: "+src;source_id=k
            prec="условная точка из архивного реестра" if broad else "проверенная опорная точка архивного реестра"
        h="";wkb="нет";anchor=None
        if use is not None:
            t=use.type()
            use=clean(use,t)
            if use and not use.intersects(bound) and k not in WATER_NAMES:
                use=None;prec="за границей принятой территории";source_id=""
            if use:
                bb=use.boundingBox()
                compact=(not broad and (t==QgsWkbTypes.PointGeometry or max(bb.width(),bb.height())<=230)
                         and "условная" not in prec)
                if compact and t!=QgsWkbTypes.LineGeometry:
                    common=[hexes[i][0] for i in sidx.intersects(bb) if hexes[i][1].contains(use)]
                    if len(common)==1:h=common[0]
                wkb={QgsWkbTypes.PointGeometry:"точка",QgsWkbTypes.LineGeometry:"линия",
                     QgsWkbTypes.PolygonGeometry:"контур малого объекта" if h else "территория / контур"}[t]
                if not h and t==QgsWkbTypes.PointGeometry and "условная" not in prec:
                    prec+="; без однозначной ячейки"
                anchor=use if t==QgsWkbTypes.PointGeometry else use.pointOnSurface() if t==QgsWkbTypes.PolygonGeometry else use.interpolate(use.length()/2)
                if anchor is not None and not anchor.isEmpty():
                    anchor=clean(anchor,QgsWkbTypes.PointGeometry)
                geoms[k]=use
                symbols[k]=anchor
        if h:
            supports[h].add(k)
            sites[h].update(by_obj[k])
        loc_coverage[("точная ячейка" if h else "геометрия отдельно" if use else "нет геометрии")]+=1
        record={i:p[i] for i in ("object_id","object","category","kind","parent_id","M","share_pct","M_previous","identity_evidence")}
        record.update(O=0,C=0,geo_type=wkb,precision=prec,hex_id=h,geometry_source=source,source_place_id=source_id)
        kinds[k]=record
        summary.append(record)
        audits.append(dict(object_id=k,object=p["object"],candidates_gazetteer="|".join(p["gazetteer_ids"]),
                           candidates_OSM="|".join(p["osm_candidates"]),selected_source=source,precision=prec,hex_id=h))
    # O and C are independent sets of program IDs. Use only valid contemporary catalog positions.
    op_obj={"O":defaultdict(set),"C":defaultdict(set)}
    op_hex={"O":defaultdict(set),"C":defaultdict(set)}
    offered=[]; of_tot=defaultdict(set)
    for r in offers:
        kind="O" if r["kind"]=="официальное" else "C"
        prog=r["program_id"];of_tot[kind].add(prog)
        if r["status"] not in {"привязано","широкая география"}:
            continue
        if r["hex_id"] in by_hex:op_hex[kind][r["hex_id"]].add(prog)
        k=xwalk.get(r["place_id"],r["place_id"])
        if k in kinds:op_obj[kind][k].add(prog)
        offered.append(dict(source=kind,program_id=prog,stop_id=r["stop_id"],object_id=k,previous_id=r["place_id"],
                            source_url=r["source_url"],hex_id=r["hex_id"],status=r["status"]))
    for r in summary:
        k=r["object_id"]
        r.update(O=len(op_obj["O"][k]),C=len(op_obj["C"][k]))
    rows={}
    for h in by_hex:
        cnt=Counter(psite[r] for r in sites[h]);m=len(sites[h])
        rows[h]=dict(hex_id=h,M=m,O=len(op_hex["O"][h]),C=len(op_hex["C"][h]),
                     m_noplatform=m-max(cnt.values(),default=0),platforms=len(cnt),n_objects=len(supports[h]),stability=0,group="")
    assert all(0<=r["M"]<=570 for r in rows.values())
    eligible={h for h,r in rows.items() if r["M"] and (r["O"] or r["C"])}
    # Physical contiguity: shared land edge, not neighboring centroids across water.
    adj=defaultdict(set); adjacency=[]
    barrier=load(a.source,"barrier_water")
    wb={f.id():f.geometry() for f in barrier.getFeatures()}
    wi=QgsSpatialIndex(barrier.getFeatures())
    for h in sorted(eligible):
        g,c=by_hex[h]
        for i in sidx.intersects(g.boundingBox()):
            h1,g1,c1=hexes[i]
            if h1<=h or h1 not in eligible:continue
            if not (220<c.distance(c1)<270):continue
            shared=g.boundary().intersection(g1.boundary()).length() if hasattr(g,"boundary") else g.buffer(.035,2).intersection(g1).area()/.035
            if shared<25:continue
            seg=QgsGeometry.fromPolylineXY([c,c1])
            wet=sum(seg.intersection(wb[j]).length() for j in wi.intersects(seg.boundingBox()))
            admitted=wet<=15
            adjacency.append(dict(hex1=h,hex2=h1,shared_edge_m=round(shared,2),water_m=round(wet,2),used=int(admitted)))
            if admitted:adj[h].add(h1);adj[h1].add(h)
    scenario=[]; cell_trials=[]; robust=set(eligible); additional=Counter()
    hcounts=[rows[h]["M"] for h in eligible]
    for name,lo,hi in (("lower",.40,.65),("base",.50,.75),("strict",.60,.85)):
        low,high=qpct(hcounts,lo),qpct(hcounts,hi)
        hi_cells={h for h in eligible if rows[h]["M"]>=high}
        lo_cells={h for h in eligible if rows[h]["M"]>=low}
        hp=[c for c in grid_components(hi_cells,adj) if len(c)>=2]
        lp=[c for c in grid_components(lo_cells,adj) if len(c)>=2]
        hstable=set().union(*hp)
        lstable=set().union(*lp)
        robust&=hstable
        additional.update(lstable)
        scenario.append(dict(test=name,lower_quantile=lo,upper_quantile=hi,min_M_low=low,min_M_high=high,
                        eligible=len(eligible),high_cells=len(hi_cells),high_connected=len(hstable),
                        low_connected=len(lstable),high_components=len(hp),low_components=len(lp)))
        for h in sorted(hi_cells|lstable):
            cell_trials.append(dict(test=name,hex_id=h,M=rows[h]["M"],high=int(h in hstable),low=int(h in lstable)))
    cs=[c for c in grid_components(robust,adj) if len(c)>=2]
    cs.sort(key=lambda c:(-len(set().union(*(sites[h] for h in c))),min(c)))
    nucleus=cs[0] if cs else set()
    # Stable additional zones may touch core but do not enlarge it by interpolation.
    extra_pool={h for h,v in additional.items() if v>=2}-nucleus
    groups=([("устойчивое ядро",nucleus)] if nucleus else [])+[
        ("дополнительная концентрация",c) for c in grid_components(extra_pool,adj) if len(c)>=2]
    clusters=[]
    for j,(label,group) in enumerate(groups,1):
        rids=set().union(*(sites[h] for h in group))
        os=set().union(*(op_hex["O"][h] for h in group));cc=set().union(*(op_hex["C"][h] for h in group))
        names=Counter({k:kinds[k]["M"] for h in group for k in supports[h]})
        for h in group:rows[h]["group"]=label
        clusters.append(dict(cluster_id=j,group=label,hex_n=len(group),M=len(rids),O=len(os),C=len(cc),
                         main_objects=" | ".join(kinds[k]["object"] for k,_ in names.most_common(5)),hex_ids="|".join(sorted(group))))
    for h in eligible:rows[h]["stability"]=additional[h]
    # Check dependence on each publication platform, recalibrating thresholds within the subsample.
    for site in sorted(set(psite.values())):
        mm={h:sum(psite[r]!=site for r in sites[h]) for h in eligible}
        rem={h for h in eligible if mm[h]>0}
        cut=qpct([mm[h] for h in rem],.75)
        kept=set().union(*(c for c in grid_components({h for h in rem if mm[h]>=cut},adj) if len(c)>=2))
        scenario.append(dict(test="без "+site,lower_quantile="",upper_quantile=.75,min_M_low="",min_M_high=cut,
                             eligible=len(rem),high_cells=sum(mm[h]>=cut for h in rem),high_connected=len(kept),
                             low_connected="",high_components="",low_components="",core_overlap=len(nucleus&kept),
                             core_n=len(nucleus)))
    # Offer-supported point/area nodes, not concatenated sets of review counts.
    pool=[r for r in summary if (r["O"] or r["C"]) and symbols.get(r["object_id"]) and
          r["geo_type"] not in {"линия","нет"} and r["kind"] not in {"water","district","broad","street","square"}]
    thresholds=[qpct([r["M"] for r in pool],q) for q in (.65,.75,.85)]
    node_rows=[]
    for r in pool:
        k=r["object_id"]
        p=Counter(psite[rid] for rid in by_obj[k]);leave=r["M"]-max(p.values())
        tests=sum(r["M"]>=c and leave>=max(2,ceil(c/4)) and len(p)>=2 for c in thresholds)
        anchor="точка местоположения объекта" if r["geo_type"]=="точка" else "внутренняя условная точка контура"
        node_rows.append(dict(object_id=k,name=r["object"],M=r["M"],O=r["O"],C=r["C"],platforms=len(p),M_after_drop=leave,
                             selected=int(tests>=2),stable_tests=tests,anchor=anchor,
                             why="порог M и устойчивость; O и C раздельно"))
    node_rows.sort(key=lambda r:(-r["selected"],-r["M"],r["object_id"]))
    # Generalize symbol overlap on the map, but keep all selected nodes in the registry.
    visible=[]
    for r in node_rows:
        k=r["object_id"]
        if r["selected"] and all(symbols[k].distance(symbols[v["object_id"]])>=125 for v in visible):
            visible.append(r)
    # Independent route geometries and their old documented source provenance.
    f3=load(a.source,"f3_routes")
    link_geoms={str(f["link_id"]):f.geometry() for f in f3.getFeatures()}
    link_rows=[r for r in links if r["on_main"] and r["link_id"] in link_geoms and any(x["link_id"]==r["link_id"] for x in lproof)]
    assert len(link_rows)==len(link_geoms)
    # Spatial and statistical layers.
    a.out.parent.mkdir(parents=True,exist_ok=True)
    target=a.out.resolve()
    dest_layer(target,"m_hex","MultiPolygon",HEX_FIELDS,((rows[h],g) for h,(g,c) in by_hex.items()))
    for typ,name,geomtype in ((QgsWkbTypes.PointGeometry,"m_places_points","MultiPoint"),
            (QgsWkbTypes.LineGeometry,"m_places_lines","MultiLineString"),
            (QgsWkbTypes.PolygonGeometry,"m_places_areas","MultiPolygon")):
        dest_layer(target,name,geomtype,REC_FIELDS,((kinds[k],g) for k,g in geoms.items() if g.type()==typ))
    dest_layer(target,"m_catalog","None",REC_FIELDS,((r,None) for r in summary))
    dest_layer(target,"m_nodes","MultiPoint",NODE_FIELDS,((r,symbols[r["object_id"]]) for r in visible))
    dest_layer(target,"m_routes","MultiLineString",{k:str for k in ("link_id","name","from_place","to_place","category","geometry_rule")},
               ((r,clean(link_geoms[r["link_id"]],QgsWkbTypes.LineGeometry)) for r in link_rows))
    dest_layer(target,"m_clusters","MultiPolygon",{"cluster_id":int,"group":str,"hex_n":int,"M":int,"O":int,"C":int,
                      "main_objects":str,"hex_ids":str},((r,clean(g_union([by_hex[h][0] for h in r["hex_ids"].split("|")]),
                       QgsWkbTypes.PolygonGeometry)) for r in clusters))
    label_ids=set(KEYS)|{"kaban_bank","ekiyat","water_riviera","syuyumbike","bell_tower","museum_rt"}
    label_rows=[]
    brief={"kremlin":"Казанский Кремль","baumana":"Улица Баумана","kulsharif":"Кул-Шариф","chasha":"Чаша",
          "farmers":"Дворец земледельцев","kaban":"Нижний Кабан","st_slaboda":"Старо-Татарская слобода",
          "kremlin_bank":"Кремлёвская набережная","allreligions":"Храм всех религий","ekiyat":"Театр «Экият»",
          "water_riviera":"Аквапарк «Ривьера»","kaban_bank":"Набережная Кабана","bell_tower":"Богоявленская колокольня",
          "syuyumbike":"Башня Сююмбике","museum_rt":"Национальный музей"}
    for k in sorted(label_ids):
        if symbols.get(k):
            label_rows.append((dict(object_id=k,name=brief[k],label=f'{brief[k]} · {kinds[k]["M"]}',M=kinds[k]["M"]),symbols[k]))
    dest_layer(target,"m_labels","MultiPoint",{"object_id":str,"name":str,"label":str,"M":int},label_rows)
    dest_layer(target,"m_hex_reviews","None",{"hex_id":str,"review_id":str,"source":str},
               ((dict(hex_id=h,review_id=r,source=psite[r]),None) for h in sorted(sites) for r in sorted(sites[h])))
    dest_layer(target,"m_pair_index","None",{"review_id":str,"object_id":str,"object":str,"context":str,"quote":str},
               ((r,None) for r in pairs))
    out_csv(a.tables/"Частоты_M.csv",summary)
    out_csv(a.tables/"Топ-30_M.csv",[dict(rank=i,**r) for i,r in enumerate(summary[:30],1)])
    out_csv(a.tables/"Геопривязка.csv",audits)
    out_csv(a.tables/"M_O_C_250м.csv",(dict(**r,objects="|".join(sorted(supports[h])),
           O_ids="|".join(sorted(op_hex["O"][h])),C_ids="|".join(sorted(op_hex["C"][h]))) for h,r in rows.items()))
    out_csv(a.tables/"Отзывы_по_гексагонам.csv",(dict(hex_id=h,review_id=r,site=psite[r]) for h in sorted(sites) for r in sorted(sites[h])))
    out_csv(a.tables/"Программы_и_места.csv",offered)
    out_csv(a.tables/"Концентрации_Т3.csv",clusters)
    out_csv(a.tables/"Узлы_Т3.csv",node_rows)
    out_csv(a.tables/"Сценарии_порогов_Т3.csv",scenario)
    out_csv(a.tables/"Ячейки_по_сценариям_Т3.csv",cell_trials)
    out_csv(a.tables/"Смежность_Т3.csv",adjacency)
    out_csv(a.tables/"Связи_Т3.csv",links)
    out_csv(a.tables/"Источники_связей_Т3.csv",lproof)
    categories=defaultdict(set);pcount=Counter()
    for r in summary:
        categories[r["category"]].update(by_obj[r["object_id"]]);pcount[r["category"]]+=r["M"]
    out_csv(a.tables/"Категории.csv",(dict(category=c,objects=sum(x["category"]==c for x in summary),
            reviews=len(rs),pairs=pcount[c]) for c,rs in sorted(categories.items(),key=lambda kv:(-len(kv[1]),kv[0]))))
    core=set(nucleus)
    extent=None
    for k in ("kremlin","baumana","kulsharif","chasha","farmers","kaban","st_slaboda","kremlin_bank","ekiyat","water_riviera"):
        if k in geoms:
            e=geoms[k].boundingBox()
            if extent is None:extent=QgsRectangle(e)
            else:extent.combineExtentWith(e)
    if extent is not None:extent.grow(470)
    mvals=[r["M"] for r in rows.values() if r["M"]]
    assert sum(len(v) for v in sites.values())==sum(r["M"] for r in rows.values())
    meta=dict(grid=len(rows),active_hex=len(mvals),M_hex_max=max(mvals,default=0),exact_reviews=len(set().union(*sites.values())),
              hex_review_pairs=sum(len(s) for s in sites.values()),coverage=dict(loc_coverage),O_total=len(of_tot["O"]),C_total=len(of_tot["C"]),
              clusters=clusters,nodes_selected=sum(r["selected"] for r in node_rows),nodes_displayed=len(visible),
              routes=len(link_rows),scenario=scenario,node_thresholds=thresholds,core=len(core),
              detail=[extent.xMinimum(),extent.yMinimum(),extent.xMaximum(),extent.yMaximum()] if extent else [])
    (a.tables/"spatial_summary.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(meta,ensure_ascii=False),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("source","base","osm","osm-areas","old-geometry","tables","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    run(p.parse_args())
