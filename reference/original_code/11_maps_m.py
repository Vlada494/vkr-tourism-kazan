"""Create a portable QGIS project by retaining T1 and replacing T2/T3 layouts."""
from pathlib import Path
from collections import Counter
import argparse
import json
import os
import shutil
import zipfile
from xml.etree import ElementTree

from qgis.core import (
    QgsApplication,QgsFillSymbol,QgsLayoutExporter,QgsLayoutItemLabel,QgsLayoutItemMap,
    QgsLayoutItemMapOverview,QgsLayoutItemPolyline,QgsLayoutItemShape,QgsLayoutPoint,QgsLayoutSize,
    QgsLineSymbol,QgsMarkerSymbol,QgsPalLayerSettings,QgsPrintLayout,QgsProject,QgsRectangle,
    QgsRuleBasedRenderer,QgsSingleSymbolRenderer,QgsTextBufferSettings,QgsTextFormat,
    QgsVectorLayerSimpleLabeling,Qgis,
)
from qgis.PyQt.QtCore import QPointF,Qt
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase,QFontMetrics,QPolygonF

from spatial_m import load

INK="#25302A"; MUTED="#4A5850"; RULE="#B6C1BB"; CORE="#09593D"; SECOND="#80BE9D"
GREEN=["#D8F0D8","#A7D8A7","#69B981","#32945D","#115B3D"]
MARK="#1E4A43"; ROUTE="#9B5130"
T2="Пространственное распределение упоминаний городских мест в туристских отзывах"
T3="Туристский каркас Казани: ядро, опорные узлы и связи"
CLASSES=[(1,4),(5,14),(15,39),(40,99),(100,570)]


def fill(color,outline="transparent",w=.15):
    return QgsFillSymbol.createSimple({"color":color,"outline_color":outline,"outline_width":str(w),
                                       "outline_style":"no" if outline=="transparent" else "solid"})
def line_symbol(color,w,style="solid"):
    return QgsLineSymbol.createSimple({"line_color":color,"line_width":str(w),"line_style":style,
                                       "capstyle":"round","joinstyle":"round"})
def dot(color,w,outline="#FFFFFF",shape="circle"):
    return QgsMarkerSymbol.createSimple({"name":shape,"color":color,"size":str(w),"outline_color":outline,
                                        "outline_width":"0.24"})
def show(l,s):
    l.setRenderer(QgsSingleSymbolRenderer(s));return l
def thematic(l,field,classes,colors,w=.08):
    rr=QgsRuleBasedRenderer.Rule(None)
    for (lo,hi),col in zip(classes,colors):
        r=QgsRuleBasedRenderer.Rule(fill(col,"#F8FBF8",w))
        r.setFilterExpression(f'"{field}" BETWEEN {lo} AND {hi}')
        r.setLabel(str(lo) if lo==hi else f"{lo}–{hi}")
        rr.appendChild(r)
    l.setRenderer(QgsRuleBasedRenderer(rr));return l
def group_rules(l,field,variants):
    rr=QgsRuleBasedRenderer.Rule(None)
    for key,sym in variants:
        r=QgsRuleBasedRenderer.Rule(sym);r.setFilterExpression(f'''"{field}" = '{key}' ''')
        r.setLabel(key);rr.appendChild(r)
    l.setRenderer(QgsRuleBasedRenderer(rr));return l

def font(pt,bold=False):
    f=QFont("Arial");f.setPointSizeF(pt);f.setBold(bold);return f
def txt(l,x,y,w,h,value,pt=10,bold=False,color=INK,align=Qt.AlignLeft):
    t=QgsLayoutItemLabel(l);t.setText(value);t.setFont(font(pt,bold))
    t.setFontColor(QColor(color));t.setMargin(0);t.setHAlign(align);t.setVAlign(Qt.AlignVCenter)
    l.addLayoutItem(t);t.attemptMove(QgsLayoutPoint(x,y));t.attemptResize(QgsLayoutSize(w,h));return t
def rect(l,x,y,w,h,color,border="transparent",width=.15):
    i=QgsLayoutItemShape(l);i.setShapeType(QgsLayoutItemShape.Rectangle)
    i.setSymbol(fill(color,border,width));l.addLayoutItem(i)
    i.attemptMove(QgsLayoutPoint(x,y));i.attemptResize(QgsLayoutSize(w,h));return i
def stroke(l,points,color=RULE,w=.25,style="solid"):
    v=QgsLayoutItemPolyline(QPolygonF([QPointF(x,y) for x,y in points]),l)
    v.setSymbol(line_symbol(color,w,style));l.addLayoutItem(v);return v

def frame(l,x,y,w,h,extent,layers,item):
    m=QgsLayoutItemMap(l);m.setId(item);l.addLayoutItem(m)
    m.attemptMove(QgsLayoutPoint(x,y));m.attemptResize(QgsLayoutSize(w,h))
    m.setLayers(layers);m.setKeepLayerSet(True);m.setCrs(l.project().crs())
    m.setBackgroundColor(QColor("#FFFFFF"));m.setFrameEnabled(True)
    m.setFrameStrokeColor(QColor("#78857D"));m.zoomToExtent(extent)
    return m

def sheet(p,name,title,sub):
    l=QgsPrintLayout(p);l.initializeDefaults();l.setName(name)
    l.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297))
    txt(l,13,5,388,14,title,22,True)
    txt(l,13,23,389,8,sub,12,False,MUTED)
    stroke(l,[(13,35),(407,35)],RULE,.25)
    return l

def scale(l,m,x,y,width,map_width):
    meters=m.extent().width()*width/map_width
    candidates=[100,250,500,1000,2000,5000,10000]
    n=max([i for i in candidates if i<=meters] or [100])
    mm=n*map_width/m.extent().width()
    rect(l,x-2,y-5,mm+16,9,"255,255,255,232")
    rect(l,x,y,mm/2,1.2,INK)
    rect(l,x+mm/2,y,mm/2,1.2,"#FFFFFF",INK,.15)
    txt(l,x+mm+2,y-2,13,5,f"{n:g} м" if n<1000 else f"{n/1000:g} км",8)

def north(l,x,y):
    txt(l,x-2.5,y-5,5,5,"С",8,True,INK,Qt.AlignHCenter)
    stroke(l,[(x,y+7),(x,y+1)],INK,.3)
    stroke(l,[(x-1.3,y+3),(x,y),(x+1.3,y+3)],INK,.3)

def overview_indicator(m,detail):
    o=QgsLayoutItemMapOverview("Увеличенный фрагмент",m)
    o.setLinkedMap(detail)
    o.setFrameSymbol(fill("transparent","#394D40",.49))
    m.overviews().addOverview(o)

def frame_at(m,detail,x,y,w,h,side):
    ref=m.extent()
    ext=detail.extent()
    a=ext.xMaximum() if side=="right" else ext.xMinimum()
    b=(ext.yMinimum()+ext.yMaximum())/2
    return x+(a-ref.xMinimum())/ref.width()*w, y+(ref.yMaximum()-b)/ref.height()*h

def labels(l,field="label",size=9,vis=True):
    if vis:show(l,dot(MARK,1.6))
    else:show(l,dot("transparent",.1,"transparent"))
    s=QgsPalLayerSettings();s.fieldName=field
    ff=QgsTextFormat();ff.setFont(font(size,True));ff.setSize(size);ff.setColor(QColor(INK))
    b=QgsTextBufferSettings();b.setEnabled(True);b.setColor(QColor("#FFFFFF"));b.setSize(.8)
    ff.setBuffer(b);s.setFormat(ff);s.dist=1.25
    l.setLabeling(QgsVectorLayerSimpleLabeling(s));l.setLabelsEnabled(True)
    return l

def clone_add(p,grp,path,layer,name,subset=None):
    v=load(path,layer);v.setName(name)
    if subset and not v.setSubsetString(subset):raise ValueError(subset)
    p.addMapLayer(v,False)
    grp.addLayer(v)
    return v

def main(a):
    # Before QGIS reads anything, verify providers in the original project are local paths.
    with zipfile.ZipFile(a.original) as z:
        n=next(n for n in z.namelist() if n.endswith(".qgs"))
        doc=ElementTree.fromstring(z.read(n))
        for d in doc.findall("./projectlayers/maplayer/datasource"):
            s=d.text or ""
            if "http://" in s or "https://" in s or "dbname=" in s:
                raise ValueError("В исходном проекте обнаружен внешний источник")
    fontdir=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    if fontdir.is_dir():
        os.environ.setdefault("QT_QPA_FONTDIR",str(fontdir))
    app=QgsApplication([],False);app.initQgis()
    if not QFontMetrics(QFont("Arial")).inFont("К"):
        for f in ("arial.ttf","arialbd.ttf"):
            if (fontdir/f).exists():QFontDatabase.addApplicationFont(str(fontdir/f))
    if not QFontMetrics(QFont("Arial")).inFont("К"):
        raise RuntimeError("Для PDF и PNG требуется локальный шрифт Arial с кириллицей")
    if hasattr(app,"setMaxThreads"):app.setMaxThreads(1)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    for f in ("tourism_series.gpkg","osm_full_context.gpkg","osm_t1_context.gpkg"):
        dest=a.out.parent/f
        if not dest.exists():shutil.copyfile(a.original.parent/f,dest)
    scratch=a.out.with_name("source_T1_template.qgz")
    if not scratch.exists():shutil.copyfile(a.original,scratch)
    p=QgsProject.instance()
    if not p.read(str(scratch.resolve())):raise RuntimeError("QGIS не прочёл копию проекта")
    lm=p.layoutManager()
    old_t2=next(l for l in lm.layouts() if l.name().startswith("02 ·"))
    ms=sorted([i for i in old_t2.items() if isinstance(i,QgsLayoutItemMap)],key=lambda m:-m.sizeWithUnits().width())
    detail_old=next(m for m in ms if m.positionWithUnits().y()>100 and m.sizeWithUnits().width()>200)
    city_old=next(m for m in ms if m.positionWithUnits().y()<100)
    city_bg=[l for l in city_old.layers() if not l.name().startswith("Т2")]
    detail_bg=[l for l in detail_old.layers() if not l.name().startswith("Т2")]
    ce=QgsRectangle(city_old.extent())
    # Full basemap from the previous map, not clipped by a layout mask.
    assert any("полные полигоны" in l.name() for l in city_bg)
    for l in list(lm.layouts()):
        if not l.name().startswith("01 ·"):lm.removeLayout(l)
    oldlayers=set(p.mapLayers())
    for node in p.layerTreeRoot().findLayers():node.setItemVisibilityChecked(False)
    group=p.layerTreeRoot().insertGroup(0,"Т2–Т3 · Частота упоминаний M")
    grp2=group.addGroup("Т2 · Сетка, места и первичные свидетельства")
    grp3=group.addGroup("Т3 · Устойчивость, узлы и документированные связи")
    g=a.m_gpkg
    h2=clone_add(p,grp2,g,"m_hex","M · уникальные отзывы в ячейке",'"M">0')
    thematic(h2,"M",CLASSES,GREEN)
    aa=clone_add(p,grp2,g,"m_places_areas","Контуры именованных мест",
                 '''("hex_id" IS NULL OR "hex_id"='') AND "object_id" NOT IN ('volga','kazanka') AND "M">=4''')
    show(aa,fill("128,198,144,31","#458461",.27))
    ll=show(clone_add(p,grp2,g,"m_places_lines","Оси улиц и набережных",'"M">=4'),line_symbol("#438565",.36,"dash"))
    pp=show(clone_add(p,grp2,g,"m_places_points","Условные точки без ячейки",'"hex_id" IS NULL OR "hex_id" = \'\''),
            dot("#FFFFFF",1.8,"#5B8573","diamond"))
    labels2=labels(clone_add(p,grp2,g,"m_labels","Подписи и объектные M"),size=8.7)
    overview2=labels(clone_add(p,grp2,g,"m_labels","Ориентиры на обзоре",'''"object_id" IN ('kremlin','allreligions','chasha')'''),size=8)
    for layer,n in (("m_catalog","Частоты объектов M, O, C"),("m_pair_index","Пары: отзыв и объект"),
                    ("m_hex_reviews","Отзывы по гексагонам"),("m_hex","Полная сетка 250 м")):
        clone_add(p,grp2,g,layer,n)
    core=clone_add(p,grp3,g,"m_clusters","Устойчивые концентрации")
    group_rules(core,"group",[("устойчивое ядро",fill("9,89,61,206","#064531",.39)),
                              ("дополнительная концентрация",fill("128,190,157,169","#45795E",.27))])
    points=labels(clone_add(p,grp3,g,"m_nodes","Опорные узлы · подписи"),"name",8.3)
    show(points,dot(MARK,2.8))
    points_over=show(clone_add(p,grp3,g,"m_nodes","Узлы на обзорной карте"),dot(MARK,2))
    names_over=labels(clone_add(p,grp3,g,"m_labels","Основные ориентиры на Т3",
                     '''"object_id" IN ('kremlin','allreligions')'''),"name",7.6,False)
    route=show(clone_add(p,grp3,g,"m_routes","Документированные участки"),line_symbol(ROUTE,.63))
    s=json.loads((a.tables/"spatial_summary.json").read_text(encoding="utf-8"))
    stats=json.loads((a.tables/"content_summary.json").read_text(encoding="utf-8"))
    e=QgsRectangle(*s["detail"])
    # T2.
    l2=sheet(p,"02 · "+T2,T2,"Количество уникальных отзывов с упоминанием объектов Казани")
    txt(l2,13,38,140,7,"КАЗАНЬ · ОБЗОР",10.5,True)
    txt(l2,184,38,222,7,"ЦЕНТР · УВЕЛИЧЕНИЕ",10.5,True)
    ov=frame(l2,13,47,154,116,ce,[overview2,h2,ll,aa,*city_bg],"m2_overview")
    dt=frame(l2,184,47,223,221,e,[labels2,pp,ll,h2,aa,*detail_bg],"m2_detail")
    overview_indicator(ov,dt)
    xx,yy=frame_at(ov,dt,13,47,154,116,"right")
    stroke(l2,[(xx,yy),(175,yy),(184,58)],"#667B6D",.24)
    north(l2,399,59);scale(l2,dt,191,260,31,223);scale(l2,ov,20,154,32,154)
    txt(l2,13,168,154,8,"M В ЯЧЕЙКЕ СЕТКИ 250 М",10.5,True)
    for i,((lo,hi),c) in enumerate(zip(CLASSES,GREEN)):
        x=13+i*30
        rect(l2,x,178,23,4.7,c)
        txt(l2,x,184,27,6,f"{lo}–{hi}" if hi<570 else f"от {lo}",9)
    stroke(l2,[(14,195),(34,195)],"#438565",.44,"dash")
    txt(l2,39,191,129,8,"Ось улицы, моста или набережной",9)
    rect(l2,14,203,20,5,"128,198,144,31","#458461",.27)
    txt(l2,39,201,129,8,"Контур парка, водоёма или территории",9)
    txt(l2,13,212,157,10,f'{stats["reviews"]} отзывов · {stats["objects"]} объектов · {s["active_hex"]} ячеек с M',10,True)
    txt(l2,13,223,156,42,"В ячейке каждый отзыв считается один раз.\nЧисла у подписей — M отдельных объектов.\nРомб — условное местоположение объекта.\nОси и контуры (M от 4) не влияют на заливку.\nКарта показывает представленность мест,\nа не перемещение или число туристов.",9,False,MUTED)
    stroke(l2,[(13,277),(407,277)],RULE,.24)
    txt(l2,13,280,394,10,"НИР-3 · Корпус 570 отзывов (2012–2026) · Сетка НИР-3, 250 м · Подложка: © участники OpenStreetMap",8.5,False,MUTED)
    lm.addLayout(l2)
    # T3.
    l3=sheet(p,"03 · "+T3,T3,"Туристское предложение и представленность городских мест в опубликованном туристском опыте")
    txt(l3,13,38,269,7,"ЦЕНТР · УВЕЛИЧЕНИЕ",10.5,True)
    txt(l3,303,38,104,7,"КАЗАНЬ · ОБЗОР",10.5,True)
    d3=frame(l3,13,47,278,221,e,[points,route,core,*detail_bg],"m3_detail")
    o3=frame(l3,303,47,104,82,ce,[names_over,points_over,core,*city_bg],"m3_overview")
    overview_indicator(o3,d3)
    xx,yy=frame_at(o3,d3,303,47,104,82,"left")
    stroke(l3,[(291,66),(297,66),(305,yy),(xx,yy)],"#667B6D",.24)
    north(l3,283,58);scale(l3,d3,19,260,34,278);scale(l3,o3,308,121,23,104)
    txt(l3,303,135,103,7,"СОСТАВ КАРКАСА",10,True)
    rect(l3,304,146,10,5,CORE);txt(l3,319,144,88,8,"Устойчивое ядро" if s["core"] else "Ядро не выделено",9)
    rect(l3,304,156,10,5,SECOND);txt(l3,319,154,88,8,"Доп. концентрация",9)
    txt(l3,304,163,12,8,"●",11,True,MARK);txt(l3,319,163,88,8,"Опорный узел",9)
    stroke(l3,[(304,179),(314,179)],ROUTE,.65);txt(l3,319,175,88,8,"Документированный участок",9)
    txt(l3,303,185,103,27,f"M — уникальные отзывы.\nO — официальные маршруты ({s['O_total']}).\nC — коммерческие экскурсии ({s['C_total']}).",9)
    txt(l3,303,216,103,24,f"Ядро: {s['core']} ячеек в трёх проверках.\nОпорные узлы: {s['nodes_selected']}, на карте {s['nodes_displayed']}.\nДокументированные участки: {s['routes']}.",9)
    txt(l3,303,241,103,25,"Показатели M, O и C не складываются.\nСмежные ячейки не соединяются через воду.\nУзлы обозначают объекты, а не поток.",8.5,False,MUTED)
    stroke(l3,[(13,277),(407,277)],RULE,.24)
    txt(l3,13,280,394,10,"НИР-3 · Корпус отзывов, архив программ и документированные оси · Подложка: © участники OpenStreetMap",8.5,False,MUTED)
    lm.addLayout(l3)
    # Keep the source layer tree available, but open the working view with new layers only.
    for node in p.layerTreeRoot().findLayers():
        l=node.layer()
        if l.id() in {h2.id(),ll.id(),aa.id(),labels2.id(),*([x.id() for x in detail_bg])}:
            node.setItemVisibilityCheckedParentRecursive(True)
    for subgroup in (grp2,grp3):
        subgroup.setExpanded(False)
    p.setTitle("Казань · НИР-3 · Туристское предложение, упоминания и каркас")
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(e,p.crs()))
    p.setFileName(str(a.out.resolve()))
    if not p.write():raise RuntimeError("Не записан QGIS-проект")
    a.maps.mkdir(parents=True,exist_ok=True)
    for l,stem in ((l2,"Т2_Упоминания"),(l3,"Т3_Туристский_каркас")):
        q=QgsLayoutExporter(l)
        opts=QgsLayoutExporter.ImageExportSettings();opts.dpi=200
        if q.exportToImage(str(a.maps/(stem+".png")),opts)!=QgsLayoutExporter.Success:
            raise RuntimeError(q.errorMessage())
        pdf=QgsLayoutExporter.PdfExportSettings();pdf.dpi=200;pdf.rasterizeWholeImage=True
        if q.exportToPdf(str(a.maps/(stem+".pdf")),pdf)!=QgsLayoutExporter.Success:
            raise RuntimeError(q.errorMessage())
        print(stem,flush=True)


if __name__=="__main__":
    from qgis.core import QgsReferencedRectangle
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("original","m-gpkg","tables","out","maps"):p.add_argument("--"+name,required=True,type=Path)
    main(p.parse_args())
