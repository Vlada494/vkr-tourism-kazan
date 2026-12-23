"""Build T4 GeoPackage, append 3 layouts to a copy of the local project, export A3."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import shutil
import zipfile
from xml.etree import ElementTree as ET
from qgis.core import (
    QgsApplication,QgsGeometry,QgsLayoutExporter,QgsLayoutItemMap,QgsPointXY,
    QgsProject,QgsRectangle,QgsRuleBasedRenderer,QgsRelation,QgsWkbTypes,
)
from qgis.PyQt.QtGui import QFont,QFontMetrics
from maps_m import (fill,line_symbol,dot,show,txt,rect,stroke,frame,sheet,scale,north,
                    overview_indicator,labels,clone_add)
from spatial_m import load,dest_layer
from common import rows,read,save,digest

SPECS={
    "scenario":("4.1","Сценарии туристского использования Казани","Т4_1_Сценарии",
               ["#FFF0AD","#F9C56A","#EC9257","#B75B13"],"#754110"),
    "positive":("4.2","Положительные оценки городской среды в туристских отзывах","Т4_2_Положительные_оценки",
               ["#D8F0D8","#A7D8A7","#69B981","#115B3D"],"#144733"),
    "problem":("4.3","Проблемы городской среды, отмеченные туристами","Т4_3_Проблемы",
               ["#F6D7E2","#EBA6BD","#D56D98","#A92F69"],"#79224D"),
}
TITLES={
    "walk":"Пешие прогулки","museum":"Музеи и выставки","waterfront":"Прогулки и отдых у воды",
    "architecture":"Архитектура и облик","scenic":"Панорамы и виды","affordability":"Цены и бесплатный вход",
    "crowds":"Многолюдность","access":"Закрытия и ограничения входа",
}
SHORT={
    "kremlin":"Казанский Кремль","baumana":"Улица Баумана","kremlin_bank":"Кремлёвская набережная",
    "water_riviera":"Аквапарк «Ривьера»","tatderevnya":"Туган Авылым","st_slaboda":"Старо-Татарская слобода",
    "kulsharif":"Кул-Шариф","museum_rt":"Национальный музей РТ",
    "library":"НКЦ «Казань» / Нац. библиотека","chasha":"Центр семьи «Казан»",
    "transfiguration_tower":"Преображенская башня","kaban":"Нижний Кабан",
}
CLASSES=[(1,1),(2,4),(5,14),(15,570)]
GEO=[("points","MultiPoint"),("lines","MultiLineString"),("areas","MultiPolygon")]
BACKGROUND={"Граница Казани · только контур","Основные дороги · обзор","Основные дороги · фрагменты",
            "Второстепенные улицы · обзор","Второстепенные улицы · фрагменты","Пешеходные дорожки",
            "Застройка","Реки и каналы · оси","Вода · полные полигоны",
            "Жилые и промышленные кварталы","Природные территории"}

def validate_local_template(path):
    with zipfile.ZipFile(path) as z:
        doc=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".qgs"))))
    for node in doc.findall("./projectlayers/maplayer/datasource"):
        val=node.text or ""
        if re.search(r"(?i)https?://|dbname=|/vsicurl/|\\\\",val):
            raise ValueError("В проекте найден внешний слой")

def short(row):
    return SHORT.get(row["object_id"],row["object"].replace("Республики Татарстан","РТ"))

def geometry_layers(source,pkg,ts):
    orig=source/"mentions_m.gpkg"
    src={}; kinds={}
    for g,wkb in GEO:
        for f in load(orig,"m_places_"+g).getFeatures():
            k=f["object_id"]
            assert k not in src
            src[k]=f.geometry();kinds[k]=g
    pt={f["object_id"]:f.geometry() for f in load(orig,"m_labels").getFeatures()}
    picked=rows(ts/"Т4_Объекты_на_картах.csv")
    fields={k:(int if k=="n" else str) for k in picked[0]}
    for r in picked:
        r["n"]=int(r["n"]);k=r["object_id"]
        assert k in src and not src[k].isEmpty()
        if k not in pt:
            g=src[k]
            h=g.pointOnSurface() if kinds[k]=="areas" else g.interpolate(g.length()/2) if kinds[k]=="lines" else g.centroid()
            if not h.isNull():h.convertToMultiType();pt[k]=h
        assert k in pt and not pt[k].isEmpty()
        r["name_short"]=short(r)
        r["label"]=f"{r['name_short']} · {r['n']}"
    for kind,wkb in GEO:
        dest_layer(pkg,"t4_"+kind,wkb,fields|{"name_short":str,"label":str},
                   [(r,src[r["object_id"]]) for r in picked if kinds[r["object_id"]]==kind])
    dest_layer(pkg,"t4_labels","MultiPoint",fields|{"name_short":str,"label":str},
               [(r,pt[r["object_id"]]) for r in picked])
    dest_layer(pkg,"t4_reference","MultiPoint",{"name":str},[({"name":"Казанский Кремль"},pt["kremlin"])])
    for stem,table,ints in (
        ("Т4_Все_тематические_свидетельства","t4_evidence",{"quote_start","quote_end","match_start","match_end","anchor_start","anchor_end"}),
        ("Т4_Свидетельства_на_картах","t4_mapped_evidence",{"quote_start","quote_end"}),
        ("Т4_Проверка_привязок_на_карте_проблем","t4_problem_audit",{"quote_start","quote_end"}),
    ):
        data=rows(ts/(stem+".csv"))
        for r in data:
            for k in ints:r[k]=int(r[k]) if r[k] else None
        dest_layer(pkg,table,"None",{k:(int if k in ints else str) for k in data[0]},[(r,None) for r in data])
    return picked,pt

def renderer(layer,kind,palette,ink):
    root=QgsRuleBasedRenderer.Rule(None)
    for i,((lo,hi),c) in enumerate(zip(CLASSES,palette)):
        if kind=="points":s=dot(c,2.2+i*.45,ink,"diamond")
        elif kind=="lines":
            s=line_symbol(ink,.92+i*.16)
            accent=line_symbol(c,.57+i*.16)
            s.appendSymbolLayer(accent.symbolLayer(0).clone())
        else:
            color=f"{int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},188"
            s=fill(color,ink,.31+i*.05)
        r=QgsRuleBasedRenderer.Rule(s)
        expr=f'"n" BETWEEN {lo} AND {hi}'
        water='''"object_id" IN ('kazanka','volga')'''
        r.setFilterExpression(expr+f" AND NOT ({water})" if kind=="areas" else expr)
        r.setLabel(str(lo) if lo==hi else f"{lo}–{hi}" if hi<570 else "15 и более")
        root.appendChild(r)
        if kind=="areas":
            h=QgsRuleBasedRenderer.Rule(fill("transparent",c if i>0 else ink,.35+i*.07))
            h.setFilterExpression(expr+" AND "+water)
            h.setLabel("Русло · "+r.label())
            root.appendChild(h)
    layer.setRenderer(QgsRuleBasedRenderer(root))

def point(geom):
    return QgsPointXY(geom.asMultiPoint()[0] if geom.isMultipart() else geom.asPoint())

def choose_extent(rr,pt,ratio,all_places=False):
    # Smallest deterministic window with at least 80% of reviews and half of places.
    # The map shows geometries, while the window search uses representative positions.
    anchors=[(point(pt[r["object_id"]]),set(r["review_ids"].split("|"))) for r in rr]
    tot=len(set().union(*(rs for p,rs in anchors)))
    target=tot if all_places else (4*tot+4)//5
    count=len(rr) if all_places else (len(rr)+1)//2
    for width in (2900,3600,4500,5650,7000,9000,11500,14500,19000,25000,35000,50000,70000):
        h=width/ratio
        xs=sorted({p.x() for p,_ in anchors}|{p.x()+width*.42 for p,_ in anchors}|{p.x()-width*.42 for p,_ in anchors})
        ys=sorted({p.y() for p,_ in anchors}|{p.y()+h*.42 for p,_ in anchors}|{p.y()-h*.42 for p,_ in anchors})
        best=None
        for x in xs:
            for y in ys:
                here=[(p,rs) for p,rs in anchors if abs(p.x()-x)<=width*.42 and abs(p.y()-y)<=h*.42]
                if len(here)<count:continue
                k=len(set().union(*(rs for p,rs in here)))
                score=(k,len(here),-sum(((p.x()-x)/width)**2+((p.y()-y)/h)**2 for p,_ in here),x,y)
                if k>=target and (best is None or score>best):best=score
        if best:
            k,m,_,x,y=best
            return QgsRectangle(x-width/2,y-h/2,x+width/2,y+h/2),k,m
    raise RuntimeError("Не удалось выбрать фрагмент")

def related(p,layer,evidence):
    r=QgsRelation()
    r.setId("proof_"+layer.id());r.setName("Свидетельства Т4")
    r.setReferencedLayer(layer.id());r.setReferencingLayer(evidence.id())
    for k in ("object_id","code"):r.addFieldPair(k,k)
    if r.isValid():p.relationManager().addRelation(r)
    else:raise ValueError("Неверная связь со свидетельствами")

def main(source,out,dpi):
    assert dpi>=180
    app=QgsApplication([],False);app.initQgis()
    if hasattr(app,"setMaxThreads"):app.setMaxThreads(1)
    assert QFontMetrics(QFont("Arial")).inFont("К"),"Кириллица недоступна"
    g=out/"gis";g.mkdir(exist_ok=True)
    template=next((f for f in (source/"gis").glob("*.qgz") if f.name.startswith("Казань")),
                  g/"source_T1_T3_template.qgz")
    validate_local_template(template)
    for name in ("mentions_m.gpkg","osm_full_context.gpkg","osm_t1_context.gpkg","tourism_series.gpkg"):
        d=g/name;s=template.parent/name
        if d.exists():
            if digest(d)!=digest(s):raise ValueError(f"Непредусмотренный файл {d}")
        else:shutil.copyfile(s,d)
    t=g/"source_T1_T3_template.qgz"
    if not t.exists():shutil.copyfile(template,t)
    elif digest(t)!=digest(template):raise ValueError("Другая версия шаблона")
    p=QgsProject.instance()
    assert p.read(str(t.resolve()))
    lm=p.layoutManager()
    original=sorted(l.name() for l in lm.layouts())
    original_layers=set(p.mapLayers())
    assert len(original)==3 and all(l.isValid() for l in p.mapLayers().values())
    old2=next(l for l in lm.layouts() if l.name().startswith("02 ·"))
    overview=old2.itemById("m2_overview");detail=old2.itemById("m2_detail")
    bg=lambda m:[l for l in m.layers() if l.name() in BACKGROUND]
    city_bg,detail_bg=bg(overview),bg(detail)
    assert all(any("полные полигоны" in l.name() for l in ll) for ll in (city_bg,detail_bg))
    ce=QgsRectangle(next(l for l in city_bg if l.name().startswith("Граница Казани")).extent())
    ce.grow(2300)
    pkg=g/"t4_theme.gpkg";ts=out/"tables"
    picked,pts=geometry_layers(g,pkg,ts)
    print("Геометрии Т4: "+str(len(picked)),flush=True)
    meta=read(ts/"t4_maps.json")
    root=p.layerTreeRoot().insertGroup(0,"Т4 · Сценарии и оценки")
    tabs=root.addGroup("Тематическая база и контроль")
    evidence=clone_add(p,tabs,pkg,"t4_mapped_evidence","Свидетельства, включённые в карты")
    clone_add(p,tabs,pkg,"t4_evidence","Все автоматические свидетельства")
    clone_add(p,tabs,pkg,"t4_problem_audit","Контроль привязок на карте проблем")
    ref=labels(clone_add(p,tabs,pkg,"t4_reference","Ориентир · Казанский Кремль"),"name",8.6)
    show(ref,dot("#FFFFFF",1.7,"#4A5850","diamond"))
    root.setItemVisibilityCheckedRecursive(False)
    root.setExpanded(False)
    maps_dir=out/"Карты";maps_dir.mkdir(exist_ok=True)
    exports=[];focus_log=[]
    for group,(number,title,stem,colors,ink) in SPECS.items():
        print("Макет "+stem,flush=True)
        options=[m for m in meta if m["group"]==group]
        assert options
        gr=root.addGroup("Т"+number+" · "+title)
        layout=sheet(p,"Т"+number+" · "+title,title,
                "Т"+number+"   /   НИР-3     •     Уникальные отзывы с тематическим свидетельством о конкретном месте")
        layout.renderContext().setDpi(dpi)
        width=(394-(len(options)-1)*8)/len(options)
        for i,m in enumerate(options):
            c=m["code"]
            rr=sorted((r for r in picked if r["code"]==c),key=lambda x:(-x["n"],x["object_id"]))
            x=13+i*(width+8)
            y=148;h=89
            f,fit,nfit=choose_extent(rr,pts,width/h,all_places=(group=="problem"))
            sg=gr.addGroup(TITLES[c]);sub=f'''"code" = '{c}' '''
            ls=[]
            for kind,_ in GEO:
                v=clone_add(p,sg,pkg,"t4_"+kind,{"points":"Условные точки","lines":"Линии","areas":"Контуры"}[kind],sub)
                renderer(v,kind,colors,ink)
                related(p,v,evidence)
                ls.append(v)
            detail_labels=labels(clone_add(p,sg,pkg,"t4_labels","Места и частоты",sub),"label",8.7,False)
            ref_here=not any(r["object_id"]=="kremlin" for r in rr)
            txt(layout,x,37,width,8,TITLES[c],14.5,True,ink)
            txt(layout,x,46,width,6,f"Отзывов: {m['shown_reviews']}   /   Мест на карте: {m['shown_objects']}",9.3)
            txt(layout,x,54,width,5,"КАЗАНЬ  /  ОБЗОР",8,True)
            ov=frame(layout,x,60,width,77,ce,[ref,*ls,*city_bg],f"{c}_overview")
            txt(layout,x,140,width,6,"ФРАГМЕНТ  /  ПО РАСПОЛОЖЕНИЮ СВИДЕТЕЛЬСТВ",8,True)
            dt=frame(layout,x,y,width,h,f,[detail_labels,*([ref] if ref_here else []),*ls,*detail_bg],f"{c}_detail")
            overview_indicator(ov,dt);north(layout,x+width-7,67)
            scale(layout,ov,x+5,131,25,width);scale(layout,dt,x+5,231,28,width)
            txt(layout,x,239,width,5,"ЧАЩЕ ВСЕГО НА КАРТЕ",7.8,True,ink)
            for j,r in enumerate(rr if group=="problem" else rr[:3]):
                xx=x+(j//3)*width/2
                txt(layout,xx,244+(j%3)*4.1,width/2 if group=="problem" else width,4.2,f"{short(r)} · {r['n']}",8.2)
            focus_log.append(dict(code=c,overview=[ce.xMinimum(),ce.yMinimum(),ce.xMaximum(),ce.yMaximum()],
              focus=[f.xMinimum(),f.yMinimum(),f.xMaximum(),f.yMaximum()],n_reviews_at_representative_positions=fit,
              n_places_at_representative_positions=nfit))
        stroke(layout,[(13,260),(407,260)])
        txt(layout,13,262,130,5,"ОТЗЫВЫ НА ОДНО МЕСТО В ПАНЕЛИ",8.7,True)
        for j,((lo,hi),color) in enumerate(zip(CLASSES,colors)):
            x=13+36*j
            rect(layout,x,269,13,4,color,ink,.2)
            txt(layout,x+16,267.6,19,7,str(lo) if lo==hi else f"{lo}–{hi}" if hi<570 else "≥15",9)
        txt(layout,13,276,175,5,"Ромб — точка; цветные линии и контуры — геометрия места.",8.4)
        txt(layout,13,282,175,5,"Рамка на обзоре показывает положение увеличенного фрагмента.",8.4)
        base="Локальные свидетельства из корпуса 570 отзывов. Фон: OpenStreetMap, локальный архив Т1–Т3."
        notes={
            "scenario":("Один отзыв может относиться к нескольким местам. Порог: ≥2 отзыва на место.",
                        "Результаты предварительные: автоматическая привязка часто пропускает места."),
            "positive":("Порог: ≥2 отзыва на место. Панорамы могут обозначать объект, на который смотрят.",
                        "Результаты предварительные: автоматическая привязка часто пропускает места."),
            "problem":("Все нанесённые привязки сверены с текстом. 1 отзыв — единичное свидетельство.",
                       "Многолюдность включает наблюдаемое скопление. Символы не показывают риск."),
        }[group]
        txt(layout,178,263,229,5,base,8.3)
        txt(layout,178,270,229,5,notes[0],8.3)
        txt(layout,178,276,229,5,notes[1],8.3)
        txt(layout,178,282,229,5,"Остальные категории, оценки Казани в целом и неясные места — в таблицах и диаграммах Т4.",8.3)
        lm.addLayout(layout)
        exports.append((layout,stem))
    root.setItemVisibilityCheckedRecursive(False)
    p.setFileName(str((g/"Kazan_NIR3_T1-T4.qgz").resolve()))
    assert p.write()
    assert original_layers<=set(p.mapLayers()) and all(l.isValid() for l in p.mapLayers().values())
    assert len(lm.layouts())==6
    qa=dict(old_layouts=original,layouts=sorted(l.name() for l in lm.layouts()),old_layers=len(original_layers),
            total_layers=len(p.mapLayers()),dpi=dpi,focus=focus_log,geom_records=len(picked))
    for layout,stem in exports:
        ex=QgsLayoutExporter(layout)
        settings=QgsLayoutExporter.PdfExportSettings();settings.dpi=dpi;settings.rasterizeWholeImage=True
        im=QgsLayoutExporter.ImageExportSettings();im.dpi=dpi;im.generateWorldFile=False;im.exportMetadata=False
        print("Экспорт "+stem,flush=True)
        assert ex.exportToPdf(str((maps_dir/(stem+".pdf")).resolve()),settings)==QgsLayoutExporter.Success
        assert ex.exportToImage(str((maps_dir/(stem+".png")).resolve()),im)==QgsLayoutExporter.Success
    save(out/"Проверка_QGIS_Т4.json",qa)
    print(qa,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("source","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--dpi",type=int,default=240)
    a=p.parse_args();main(a.source.resolve(),a.out.resolve(),a.dpi)
