"""Native QGIS layouts with a city-wide extent derived from all administrative polygons."""
import argparse
from pathlib import Path
import shutil
from collections import defaultdict
from qgis.core import (QgsApplication,QgsLayoutItemMap,QgsLayoutItemScaleBar,QgsLayoutPoint,
                       QgsLayoutExporter,QgsRectangle,QgsProject,QgsGeometry,Qgis)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QFont,QFontMetrics
from maps_m import (sheet,txt,frame,fill,dot,rect,stroke,north,overview_indicator,frame_at,
                    labels,clone_add,font,GREEN,CLASSES,INK,line_symbol,show)
from maps_t4 import (SPECS,GEO,BACKGROUND,geometry_layers,related,validate_local_template)
from common import digest,save,read,rows
from spatial_m import load
from t2_corrections import apply_t2_corrections,count_label

W,H=180,192
X2,W2=201,206
LEADER_COLOR="#667B6D"
OV_CLASS=CLASSES
THEME_LEGEND={
    "walk": ("Пешие прогулки", "#9D590E"),
    "museum": ("Музеи и выставки", "#51469A"),
    "waterfront": ("Прогулки и отдых у воды", "#007584"),
    "architecture": ("Архитектура и городской облик", "#177550"),
    "scenic": ("Панорамы с набережной", "#2568A5"),
    "affordability": ("Доступные цены и бесплатный вход", "#9A5E15"),
    "crowds": ("Многолюдность", "#AE306A"),
    "access": ("Ограничения входа, закрытия и ремонт", "#56439A"),
}
THEME_LISTS={
    "scenario": ("Туристские_сценарии.csv", "Другие сценарии",
                 (("Условия поездки", ("lodging","transit")),)),
    "positive": ("Положительные_оценки.csv", "Другие положительные оценки",
                 (("Оценки без уточнения", ("overall_positive",)),)),
    "problem": ("Проблемы_и_неудобства.csv", "Другие проблемы городской среды",
                (("Туристское обслуживание", ("queue","prices","service_bad","food_bad","street_sales")),
                 ("Условия поездки", ("traffic","wayfinding","transit_problem")),
                 ("Погодные неудобства", ("weather",)), ("Оценки без уточнения", ("dislike",)))),
}

def linked_scale(l,m,x,y):
    unit=1000 if m.extent().width()>=8000 else 1
    aim=m.extent().width()/unit*.075
    n=max(v for v in (.1,.2,.25,.5,1,2,2.5,5,10,20,25,50,100,200,250,500,1000) if v<=max(aim,.1))
    s=QgsLayoutItemScaleBar(l);s.setStyle("Single Box");s.setLinkedMap(m)
    s.setUnits(Qgis.DistanceUnit.Kilometers if unit==1000 else Qgis.DistanceUnit.Meters)
    s.setUnitsPerSegment(n);s.setNumberOfSegments(2);s.setNumberOfSegmentsLeft(0)
    s.setUnitLabel("км" if unit==1000 else "м")
    s.setFont(font(8));s.setHeight(1.2)
    s.setBackgroundEnabled(True)
    from qgis.PyQt.QtGui import QColor
    s.setBackgroundColor(QColor(255,255,255,231))
    l.addLayoutItem(s);s.attemptMove(QgsLayoutPoint(x,y))

def caption(l,x,w,s):
    txt(l,x,38,w,9,s,11,True)

def map_item(l,x,w,extent,layers,key,top=43,height=H):
    m=frame(l,x,top,w,height,extent,layers,key)
    linked_scale(l,m,x+4,top+height-11)
    north(l,x+w-8,top+9)
    return m

def inset_leader(layout, overview, detail):
    overview_indicator(overview,detail)
    origin=overview.positionWithUnits()
    size=overview.sizeWithUnits()
    target=detail.positionWithUnits()
    detail_width=detail.sizeWithUnits().width()
    overview_on_left=origin.x()<target.x()
    side="right" if overview_on_left else "left"
    x,y=frame_at(overview,detail,origin.x(),origin.y(),size.width(),size.height(),side)
    overview_edge=origin.x()+size.width() if overview_on_left else origin.x()
    detail_edge=target.x() if overview_on_left else target.x()+detail_width
    knee=(overview_edge+detail_edge)/2
    leader=stroke(layout,[(x,y),(knee,y),(detail_edge,target.y()+15)],LEADER_COLOR,.24)
    leader.setId("inset_leader")

def t1_reference(layout, overview, extent):
    position=overview.positionWithUnits()
    size=overview.sizeWithUnits()
    bounds=overview.extent()
    left=position.x()+(extent.xMinimum()-bounds.xMinimum())*size.width()/bounds.width()
    top=position.y()+(bounds.yMaximum()-extent.yMaximum())*size.height()/bounds.height()
    width=extent.width()*size.width()/bounds.width()
    height=extent.height()*size.height()/bounds.height()
    indicator=rect(layout,left,top,width,height,"transparent",LEADER_COLOR,.32)
    indicator.setId("t1_reference_frame")

def swatches(l,x,y,title,ranges,pal,step=27):
    txt(l,x,y,194,5,title,9,True)
    for i,((a,b),c) in enumerate(zip(ranges,pal)):
        xx=x+i*step
        rect(l,xx,y+7,9,4,c,"#84908A",.13)
        tag=str(a) if a==b else f"{a}–{b}" if b<500 else f"≥{a}"
        txt(l,xx+11,y+5.5,step-10,6.5,tag,9)

def layer_legend(l,x,y,title,layer):
    txt(l,x,y,192,5,title,9,True)
    for i,r in enumerate(layer.renderer().rootRule().children()):
        if r.symbol() is None:continue
        xx=x+i*27
        rect(l,xx,y+7,9,4,r.symbol().color().name(),"#84908A",.13)
        txt(l,xx+11,y+5.5,16,6.5,r.label(),9)

def extent_record(m,city=False):
    e=m.extent()
    return dict(item=m.id(),city=city,xmin=e.xMinimum(),ymin=e.yMinimum(),xmax=e.xMaximum(),ymax=e.yMaximum(),
                mm=[m.sizeWithUnits().width(),m.sizeWithUnits().height()],scale=m.scale(),
                water=any("полные полигоны" in l.name() for l in m.layers()))

def theme_symbol(layer,kind,code):
    _,color=THEME_LEGEND[code]
    if kind=="points":
        symbol=dot(color,3.2 if code=="affordability" else 2.35)
    elif kind=="lines":
        width,style=(.65,"dash") if code in {"scenic","waterfront"} else (1.15,"solid")
        symbol=line_symbol(color,width,style)
    elif code in {"access","affordability"}:
        symbol=fill("transparent",color,.67)
        symbol.symbolLayer(0).setStrokeStyle(Qt.DashLine)
    else:
        rgba=",".join(str(int(color[i:i+2],16)) for i in (1,3,5))+",75"
        symbol=fill(rgba,color,.45)
    show(layer,symbol)

def theme_notes(layout,folder,theme,shown):
    filename,heading,extra=THEME_LISTS[theme]
    data={r["code"]:r["category"] for r in rows(folder/filename) if int(r["unique_reviews"])>0}
    special={code for _,codes in extra for code in codes}
    x,y=269,38
    txt(layout,x,y,138,8,"На карте",13,True)
    y+=13
    for code in shown:
        caption,color=THEME_LEGEND[code]
        rect(layout,x,y+2,3,3,color)
        txt(layout,x+7,y-1,129,8,caption,11.3,True)
        y+=9
    y+=5
    stroke(layout,[(x,y),(407,y)])
    y+=5
    for title,codes in [(heading,[c for c in data if c not in shown and c not in special]),*extra]:
        txt(layout,x,y,138,8,title,12,True)
        y+=10
        for code in codes:
            if code in data:
                txt(layout,x,y,137,7,"•  "+data[code],10.4)
                y+=7.5
        y+=5
    assert y<289

def build(previous,out,dpi,pdf_temp,only,source=None):
    app=QgsApplication([],False);app.initQgis()
    if hasattr(app,"setMaxThreads"):app.setMaxThreads(1)
    assert QFontMetrics(QFont("Arial")).inFont("К")
    g=out/"gis";g.mkdir(parents=True,exist_ok=True)
    src=previous/"gis" if (previous/"gis").is_dir() else g
    copied=("source_T1_T3_template.qgz","mentions_m.gpkg","osm_full_context.gpkg","osm_t1_context.gpkg","tourism_series.gpkg")
    for f in copied:
        s=src/f;d=g/f
        if s.resolve()!=d.resolve():
            if not d.exists():shutil.copyfile(s,d)
            assert digest(s)==digest(d)
    t=g/copied[0];validate_local_template(t)
    p=QgsProject.instance();assert p.read(str(t.resolve()))
    assert all(v.isValid() for v in p.mapLayers().values())
    lm=p.layoutManager()
    a,b,c=sorted(lm.layouts(),key=lambda l:l.name())
    bm=[x for x in a.items() if isinstance(x,QgsLayoutItemMap)]
    def old(x,y):
        return next(m for m in bm if abs(m.positionWithUnits().x()-x)<.01 and abs(m.positionWithUnits().y()-y)<.01)
    old1=[[old(x,y) for x in (13,215)] for y in (54,149)]
    b0,b1=b.itemById("m2_overview"),b.itemById("m2_detail")
    c0,c1=c.itemById("m3_overview"),c.itemById("m3_detail")
    bg=lambda m:[l for l in m.layers() if l.name() in BACKGROUND]
    citybg,detailbg=bg(b0),bg(b1)
    boundary=next(l for l in citybg if l.name().startswith("Граница Казани"))
    geoms=[f.geometry() for f in boundary.getFeatures() if f.hasGeometry()]
    assert geoms
    bb=QgsRectangle(boundary.extent())
    padded=QgsRectangle(bb);padded.grow(.04*max(bb.width(),bb.height()))
    group=p.layerTreeRoot().insertGroup(0,"Т4 v2 · Тематическая база")
    refs=group.addGroup("Ориентиры и свидетельства")
    names=labels(clone_add(p,refs,g/"mentions_m.gpkg","m_labels","Ориентиры на общегородских листах",
        '''"object_id" IN ('kremlin','allreligions','chasha','arena')'''),"name",8.3,True)
    stages=[]
    def stage(l,stem,group,mi):
        l.renderContext().setDpi(dpi)
        lm.addLayout(l)
        data=[extent_record(m,city) for m,city in mi]
        for row in data:
            assert row["water"]
            if row["city"]:
                assert row["xmin"]<=bb.xMinimum() and row["xmax"]>=bb.xMaximum() and row["ymin"]<=bb.yMinimum() and row["ymax"]>=bb.yMaximum()
        stages.append((l,stem,group,data))
    t1_detail_extent=QgsRectangle(old1[1][0].extent())
    for i,suffix in enumerate(("а","б")):
        l=sheet(p,"01"+suffix+" · Туристское предложение",
            "Официальное и коммерческое туристское предложение",
            "Т1"+suffix+"   /   Туристское предложение")
        temp=[]
        for j,(x,m0) in enumerate(zip((13,214),old1[i])):
            caption(l,x,193,"Официальные маршруты" if j==0 else "Коммерческие экскурсии")
            m=map_item(l,x,193,padded if i==0 else t1_detail_extent,[names,*m0.layers()],f"t1_{i}_{j}",top=50)
            if i==0:
                detail_extent=QgsRectangle(t1_detail_extent)
                center=detail_extent.center()
                width=max(detail_extent.width(),detail_extent.height()*193/H)
                height=width*H/193
                t1_reference(l,m,QgsRectangle(center.x()-width/2,center.y()-height/2,
                                              center.x()+width/2,center.y()+height/2))
            temp.append((m,i==0))
        assert temp[0][0].extent()==temp[1][0].extent()
        layer_legend(l,13,247,"Маршрутов в ячейке сетки 250 м",old1[i][0].layers()[0])
        layer_legend(l,214,247,"Экскурсий в ячейке сетки 250 м",old1[i][1].layers()[0])
        stage(l,"Т1"+("_Казань" if i==0 else "_Фрагмент"),"Т1",temp)
    l=sheet(p,"02 · Упоминания M","Пространственное распределение упоминаний городских мест в туристских отзывах",
        "Т2   /   Количество уникальных отзывов с упоминанием объектов Казани")
    ov=map_item(l,13,W,padded,[names,*[q for q in b0.layers() if q.name()!="Ориентиры на обзоре"]],"m2_overview")
    dt=map_item(l,X2,W2,QgsRectangle(b1.extent()),b1.layers(),"m2_detail")
    t2_stats=apply_t2_corrections(p,ov,dt,out,source or out/"source_M")
    inset_leader(l,ov,dt)
    swatches(l,13,247,"M в ячейке сетки 250 м",OV_CLASS,GREEN)
    txt(l,206,246,199,7,count_label(t2_stats),10,True)
    stage(l,"Т2_Упоминания","Т2",[(ov,True),(dt,False)])
    l=sheet(p,"03 · Туристский каркас","Туристский каркас Казани: ядро, опорные узлы и связи",
         "Т3   /   Туристское предложение и представленность городских мест в опубликованном опыте")
    dt=map_item(l,13,206,QgsRectangle(c1.extent()),c1.layers(),"m3_detail")
    ov=map_item(l,227,180,padded,[names,*[q for q in c0.layers() if q.name()!="Основные ориентиры на Т3"]],"m3_overview")
    inset_leader(l,ov,dt)
    x=13
    for label,color,kind,w in (("Устойчивое ядро","#09593D","rect",65),("Дополнительная концентрация","#80BE9D","rect",93),
         ("Опорный узел","#1E4A43","dot",60),("Участок пути, описанный в отзывах","#9B5130","line",150)):
        if kind=="rect":rect(l,x,249,9,4,color)
        elif kind=="dot":txt(l,x,246,9,9,"●",12,True,color)
        else:stroke(l,[(x,251),(x+9,251)],color,.65)
        txt(l,x+12,246,w-10,9,label,9.5);x+=w
    stage(l,"Т3_Каркас","Т3",[(ov,True),(dt,False)])
    # Replace presentation, leave all previously published source layers and GeoPackages intact.
    for old_layout in (a,b,c):lm.removeLayout(old_layout)
    ts=out/"tables";pkg=g/"t4_theme_v2.gpkg"
    geometry_layers(g,pkg,ts)
    city=QgsGeometry.unaryUnion(geoms)
    assert not city.isEmpty() and city.isGeosValid()
    display_geometries={}
    for kind,_ in GEO:
        layer=load(pkg,"t4_"+kind)
        for f in layer.getFeatures():
            geo=f.geometry()
            test=geo if kind!="areas" or geo.isGeosValid() else geo.makeValid()
            remainder=test.difference(city)
            if not remainder.isEmpty():
                if kind=="points" or (kind=="areas" and remainder.area()>1e-5) or (kind=="lines" and remainder.length()>1e-5):
                    raise ValueError(("Тематическая геометрия вне Казани",f["code"],f["object_id"]))
            display_geometries[f["code"],f["object_id"]]=geo
    assert {k for c,k in display_geometries if c=="scenic"}=={"kremlin_bank"}
    assert {k for c,k in display_geometries if c=="waterfront"}=={"kremlin_bank"}
    e=clone_add(p,refs,pkg,"t4_mapped_evidence","Т4 v2 · Свидетельства, включённые в карты")
    clone_add(p,refs,pkg,"t4_evidence","Т4 v2 · Все автоматические свидетельства")
    clone_add(p,refs,pkg,"t4_problem_audit","Т4 v2 · Сверка карты проблем")
    meta=read(ts/"t4_maps.json")
    for theme,(num,title,stem,_,_) in SPECS.items():
        if theme=="problem":
            title="Проблемы и неудобства в туристских отзывах"
        elif theme=="positive":
            title="Положительные оценки Казани в туристских отзывах"
        gr=group.addGroup("Т"+num+" · "+title)
        codes=[r["code"] for r in meta if r["group"]==theme]
        l=sheet(p,f"Т{num} · {title}",title,f"Т{num}   /   По туристским отзывам")
        layers=defaultdict(list)
        for code in codes:
            sub=f'''"code" = '{code}' '''
            lg=gr.addGroup(THEME_LEGEND[code][0])
            for kind,_ in GEO:
                v=clone_add(p,lg,pkg,"t4_"+kind,{"points":"Точки","lines":"Линии","areas":"Контуры"}[kind],sub)
                theme_symbol(v,kind,code);related(p,v,e);layers[kind].append(v)
        label=labels(clone_add(p,gr,pkg,"t4_labels","Названия мест",f'''"group" = '{theme}' '''),"name_short",9,False)
        # A place with multiple themes should receive one label.
        canonical={}
        for feature in label.getFeatures():
            canonical.setdefault(feature["object_id"],feature.id())
        label.setSubsetString("fid IN ("+",".join(map(str,canonical.values()))+")")
        ext=QgsRectangle()
        ext.setMinimal()
        for (code,_),geometry in display_geometries.items():
            if code in codes:
                ext.combineExtentWith(geometry.boundingBox())
        ext.grow(max(350,.12*max(ext.width(),ext.height())))
        dt=map_item(l,13,244,ext,[label,*layers["points"],*reversed(layers["lines"]),*reversed(layers["areas"]),
                                  *detailbg],theme+"_combined",top=38,height=246)
        assert all(dt.extent().contains(g0.boundingBox()) for (c0,_),g0 in display_geometries.items() if c0 in codes)
        theme_notes(l,ts,theme,codes)
        stage(l,stem,"Т"+num,[(dt,False)])
    group.setExpanded(False);group.setItemVisibilityCheckedRecursive(False)
    assert len(lm.layouts())==len(stages)
    p.setFileName(str((g/"Kazan_NIR3_T1-T4_v2.qgz").resolve()))
    assert p.write() and all(v.isValid() for v in p.mapLayers().values())
    images=out/"Карты";images.mkdir(exist_ok=True);pdf_temp.mkdir(parents=True,exist_ok=True)
    for l,stem,sect,data in stages:
        if only and stem not in only:continue
        print("Экспорт",stem,flush=True)
        ex=QgsLayoutExporter(l)
        pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=dpi;pdf.rasterizeWholeImage=True
        png=QgsLayoutExporter.ImageExportSettings();png.dpi=dpi;png.generateWorldFile=False;png.exportMetadata=False
        assert ex.exportToPdf(str(pdf_temp/(stem+".pdf")),pdf)==QgsLayoutExporter.Success
        assert ex.exportToImage(str(images/(stem+".png")),png)==QgsLayoutExporter.Success
    save(out/"Картографический_контроль.json",dict(dpi=dpi,layout_n=len(stages),layer_n=len(p.mapLayers()),
        t2_correction=t2_stats,
        admin_bbox=[bb.xMinimum(),bb.yMinimum(),bb.xMaximum(),bb.yMaximum()],requested_padding=round(.04*max(bb.width(),bb.height()),2),
        old_immutable={f:digest(g/f) for f in copied},
        thematic_geometries_inside_kazan=len(display_geometries),
        layouts=[dict(name=l.name(),stem=stem,series=s,items=data) for l,stem,s,data in stages]))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--dpi",type=int,default=240)
    p.add_argument("--pdf-temp",type=Path,required=True)
    p.add_argument("--only-stems",nargs="+")
    p.add_argument("--source",type=Path)
    a=p.parse_args();build(a.previous.resolve(),a.out.resolve(),a.dpi,a.pdf_temp.resolve(),a.only_stems,a.source)
