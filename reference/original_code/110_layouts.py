"""Макеты А3 с объектной частотой и единой шкалой двух панелей Л2."""
from collections import Counter
from math import inf

from qgis.core import (
    Qgis,QgsFillSymbol,QgsGeometry,QgsLayoutExporter,QgsLayoutItemLabel,QgsLayoutItemMap,QgsLayoutItemPage,
    QgsLayoutItemPolyline,QgsLayoutItemShape,QgsLayoutMeasurement,QgsLayoutPoint,QgsLayoutRenderContext,QgsLayoutSize,
    QgsLineSymbol,QgsMarkerSymbol,QgsPrintLayout,QgsProject,QgsRectangle,QgsRuleBasedRenderer,
    QgsSingleSymbolRenderer,QgsPointXY,QgsReferencedRectangle,
)
from qgis.PyQt.QtCore import QPointF,Qt
from qgis.PyQt.QtGui import QColor,QFont,QFontMetricsF,QPolygonF
from spatial import CRS,DISTRICTS,SHAPES,layer

INK="#252d29"
MUTED="#505955"
RULE="#c7ceca"
FRAME="#8e9992"
PAPER="#ffffff"
GREEN=["#bee0b6","#8fc985","#5bad72","#278653","#0d5c39"]
PINK=["#ecc0d0","#df96b2","#c86390","#ab3e70","#782349"]
WARM=["#d9a62a","#e58336","#d04b27","#a2242c"]
LAYOUT_NAMES={"L1":"Л1 · Повседневное использование","L2":"Л2 · Рекомендации гостям",
              "L3":"Л3 · Туристская многолюдность"}
CENTRE=QgsRectangle(379100,6180950,385950,6188420)
DETAIL2=QgsRectangle(378550,6181200,386150,6187250)
TITLES={"L1":"Места повседневного использования в Казани",
        "L2":"Места Казани, которые жители рекомендуют гостям",
        "L3":"Восприятие туристской многолюдности в Казани"}
OUTPUT={"L1":"Л1_Повседневное_использование","L2":"Л2_Рекомендации_гостям","L3":"Л3_Туристская_многолюдность"}
DISTRICT_FILTER='"place_id" IN ('+','.join(f"'{p}'" for p in sorted(DISTRICTS))+')'

def breaks(values,classes=5):
    """Классы Дженкса по отображённым местам. Одинаковые n не разъединяются."""
    hist=Counter(values)
    points=sorted(hist)
    k=min(classes,len(points))
    sizes=[0]
    sums=[0]
    squares=[0]
    for x in points:
        w=hist[x]
        sizes.append(sizes[-1]+w)
        sums.append(sums[-1]+w*x)
        squares.append(squares[-1]+w*x*x)
    def cost(i,j):
        return squares[j]-squares[i]-(sums[j]-sums[i])**2/(sizes[j]-sizes[i])
    best=[[inf]*(len(points)+1) for _ in range(k+1)]
    cut=[[None]*(len(points)+1) for _ in range(k+1)]
    best[0][0]=0
    for c in range(1,k+1):
        for j in range(c,len(points)+1):
            best[c][j],cut[c][j]=min((best[c-1][i]+cost(i,j),i) for i in range(c-1,j))
    groups=[]
    j=len(points)
    for c in range(k,0,-1):
        i=cut[c][j]
        groups.append((points[i],points[j-1]))
        j=i
    result=list(reversed(groups))
    assert all(sum(lo<=x<=hi for lo,hi in result)==1 for x in values)
    return result

def label_range(lo,hi):
    return str(lo) if lo==hi else f"{lo}–{hi}"

def continuous(ranges):
    """Проводит границу класса в середине разрыва между наблюдениями."""
    cuts=[ranges[0][0]-1]+[(left[1]+right[0])//2 for left,right in zip(ranges,ranges[1:])]+[ranges[-1][1]]
    return [(a+1,b) for a,b in zip(cuts,cuts[1:])]

def fill(color,outline="transparent",width=.16,style="solid"):
    return QgsFillSymbol.createSimple({"color":color,"outline_color":outline,"outline_width":str(width),
                                       "outline_style":style,"joinstyle":"round"})

def stroke(color,width=.18,style="solid"):
    return QgsLineSymbol.createSimple({"line_color":color,"line_width":str(width),"line_style":style,
                                       "capstyle":"round","joinstyle":"round"})

def marker(color,outline,size):
    return QgsMarkerSymbol.createSimple({"name":"circle","color":color,"outline_color":outline,
                                         "outline_width":".19","size":str(size)})

def font(size,bold=False):
    f=QFont("Segoe UI")
    f.setPointSizeF(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f

def text(a,x,y,w,h,value,size=9,bold=False,color=INK,align=Qt.AlignLeft):
    item=QgsLayoutItemLabel(a)
    item.setMargin(0)
    item.setText(value)
    item.setFont(font(size,bold))
    item.setFontColor(QColor(color))
    item.setHAlign(align)
    item.setVAlign(Qt.AlignVCenter)
    a.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def box(a,x,y,w,h,color,outline="transparent",width=.13,ellipse=False):
    item=QgsLayoutItemShape(a)
    item.setShapeType(QgsLayoutItemShape.Ellipse if ellipse else QgsLayoutItemShape.Rectangle)
    item.setSymbol(fill(color,outline,width))
    a.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def line(a,points,color=RULE,width=.18,style="solid"):
    item=QgsLayoutItemPolyline(QPolygonF([QPointF(x,y) for x,y in points]),a)
    item.setSymbol(stroke(color,width,style))
    a.addLayoutItem(item)
    return item

def rgba(hex_color,alpha):
    c=QColor(hex_color)
    return f"{c.red()},{c.green()},{c.blue()},{alpha}"

def add(project,group,path,table,title,subset="",symbol=None,show=False):
    lyr=layer(path,table)
    lyr.setName(title)
    if subset:
        assert lyr.setSubsetString(subset)
    if symbol:
        lyr.setRenderer(QgsSingleSymbolRenderer(symbol))
    project.addMapLayer(lyr,False)
    group.addLayer(lyr).setItemVisibilityChecked(show)
    return lyr

def setup(root,shown,extent):
    p=QgsProject.instance()
    p.clear()
    p.setCrs(CRS)
    p.setTitle("НИР-3 · Казань · Л2.2 · Карты Л1–Л3")
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    gis=root/"01_QGIS"
    out=gis/"local_l22.gpkg"
    ctx=gis/"context_l21.gpkg"
    contents=p.layerTreeRoot()
    panel_groups={q:contents.addGroup(label) for q,label in
                  [("L1","Л1 · Повседневное использование"),("AX","Л2 · Первый визит"),
                   ("AY","Л2 · Знаком с городом"),("BB","Л3 · Туристская многолюдность")]}
    support=contents.addGroup("Исходная сетка")
    add(p,support,out,"hex_reference","Сетка 250 м · исходные hex_id",
        symbol=fill("transparent","#b8bdb9",.07))
    support.setExpanded(False)
    base=contents.addGroup("Картографическая подложка · OpenStreetMap")
    admin=add(p,base,out,"kazan_boundary","Граница Казани",symbol=fill("transparent","#989e9a",.22,"dash"),show=True)
    arterial=add(p,base,ctx,"streets","Основные дороги",'"kind" = \'arterial\'',stroke("#b8bab9",.14),True)
    streets=add(p,base,ctx,"streets","Местные улицы",'"kind" = \'street\'',stroke("#d0d2d1",.09),True)
    path=add(p,base,ctx,"streets","Пешеходные дорожки",'"kind" = \'walk\'',stroke("#dedfdf",.066))
    channels=add(p,base,ctx,"waterways","Реки и каналы",'"kind" IN (\'river\',\'canal\',\'stream\')',stroke("#c6cac9",.13),True)
    water=add(p,base,ctx,"water","Водные поверхности",symbol=fill("#dadddc"),show=True)
    buildings=add(p,base,ctx,"buildings","Застройка",symbol=fill("#e9e9e8"))
    settlement=add(p,base,ctx,"settlement","Городские кварталы",symbol=fill("#f0f0ef"),show=True)
    green=add(p,base,ctx,"green","Парки и леса",symbol=fill("#efefee"),show=True)
    base.setExpanded(False)
    base_main=[admin,arterial,streets,channels,water,settlement,green]
    base_detail=[admin,arterial,streets,path,channels,water,buildings,settlement,green]
    intervals={"L1":continuous([(1,1),(2,3),(4,6),(8,9),(11,14)]),
               "L2":continuous([(1,2),(3,5),(6,9),(15,15),(35,35)]),
               "L3":continuous(breaks([r["n"] for r in shown if r["panel"]=="BB"],len(WARM)))}
    panel_layers={}
    for panel,group in panel_groups.items():
        key={"L1":"L1","AX":"L2","AY":"L2","BB":"L3"}[panel]
        palette={"L1":GREEN,"L2":PINK,"L3":WARM}[key]
        ranges=intervals[key]
        assert all(sum(lo<=r['n']<=hi for lo,hi in ranges)==1 for r in shown if r['panel']==panel)
        thematics=[]
        panel_filter=f'"panel" = \'{panel}\''
        for i,(suffix,wkb,typ) in SHAPES.items():
            subset=panel_filter+f' AND NOT ({DISTRICT_FILTER})' if i==2 and panel!='BB' else panel_filter
            lyr=add(p,group,out,"local_"+suffix,typ,subset,show=panel=="L1")
            rules=QgsRuleBasedRenderer.Rule(None)
            for index,((lo,hi),color) in enumerate(zip(ranges,palette)):
                if i==0:
                    sym=marker(color,palette[-1],2.0+index*.43)
                elif i==1:
                    sym=stroke("#ffffff",.85+index*.21)
                    foreground=stroke(color,.47+index*.21)
                    sym.appendSymbolLayer(foreground.symbolLayer(0).clone())
                else:
                    sym=fill(rgba(color,88+index*18),color,.33+index*.072)
                rule=QgsRuleBasedRenderer.Rule(sym)
                expr=f'"n" >= {lo} AND "n" <= {hi}'
                rule.setFilterExpression(expr)
                rule.setLabel(label_range(lo,hi))
                rules.appendChild(rule)
            lyr.setRenderer(QgsRuleBasedRenderer(rules))
            thematics.append(lyr)
        if panel!='BB':
            lyr=add(p,group,out,'local_area','Контуры районов',panel_filter+f' AND ({DISTRICT_FILTER})',show=panel=='L1')
            rules=QgsRuleBasedRenderer.Rule(None)
            for (lo,hi),color in zip(ranges,palette):
                rule=QgsRuleBasedRenderer.Rule(fill('transparent',QColor(color).darker(117).name(),.32,'dash'))
                rule.setFilterExpression(f'"n" >= {lo} AND "n" <= {hi}')
                rule.setLabel(label_range(lo,hi))
                rules.appendChild(rule)
            lyr.setRenderer(QgsRuleBasedRenderer(rules))
            thematics.append(lyr)
        group.setExpanded(panel=="L1")
        panel_layers[panel]=thematics
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,CRS))
    return p,panel_layers,base_main,base_detail,intervals

def fitted(extent,w,h):
    e=QgsRectangle(extent)
    ratio=w/h
    if e.width()/e.height()<ratio:
        dx=(e.height()*ratio-e.width())/2
        e.setXMinimum(e.xMinimum()-dx)
        e.setXMaximum(e.xMaximum()+dx)
    else:
        dy=(e.width()/ratio-e.height())/2
        e.setYMinimum(e.yMinimum()-dy)
        e.setYMaximum(e.yMaximum()+dy)
    return e

def map_item(a,frame,extent,layers):
    x,y,w,h=frame
    item=QgsLayoutItemMap(a)
    a.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    item.setCrs(CRS)
    item.setKeepLayerSet(True)
    item.setLayers(layers)
    item.setBackgroundEnabled(True)
    item.setBackgroundColor(QColor("#fafaf9"))
    item.setFrameEnabled(True)
    item.setFrameStrokeColor(QColor(FRAME))
    item.setFrameStrokeWidth(QgsLayoutMeasurement(.2))
    item.zoomToExtent(fitted(extent,w,h))
    return item

def screen(item,frame,p):
    x,y,w,h=frame
    e=item.extent()
    return x+w*(p.x()-e.xMinimum())/e.width(),y+h*(e.yMaximum()-p.y())/e.height()

def overlap(a,b,margin=.8):
    return a[0]<b[0]+b[2]+margin and a[0]+a[2]+margin>b[0] and a[1]<b[1]+b[3]+margin and a[1]+a[3]+margin>b[1]

def anchor(row,extent):
    g=row["geometry"]
    if row["place_id"] in DISTRICTS:
        visible=g.intersection(QgsGeometry.fromRect(extent))
        if visible.isEmpty() or visible.area()<=0:
            return None
        return QgsPointXY(visible.pointOnSurface().asPoint())
    if g.type()==0:
        return QgsPointXY(g.asMultiPoint()[0] if g.isMultipart() else g.asPoint())
    if g.type()==1:
        clipped=g.intersection(QgsGeometry.fromRect(extent))
        if clipped.isEmpty():
            return None
        parts=clipped.asGeometryCollection()
        part=max(parts,key=lambda v:v.length()) if parts else clipped
        return QgsPointXY(part.interpolate(part.length()*.50).asPoint())
    if row["place_id"]=="blue_lakes":
        parts=g.asGeometryCollection()
        return QgsPointXY(max(parts,key=lambda v:v.area()).pointOnSurface().asPoint())
    return QgsPointXY(g.pointOnSurface().asPoint())

def annotations(a,item,frame,rows,ids,size=8.5,max_labels=12,occupied=None):
    x,y,w,h=frame
    ext=item.extent()
    if occupied is None:
        occupied=[(x+1,y+h-12,29,11),(x+w-13,y+1,12,11)]
    placed=0
    source={r["place_id"]:r for r in rows}
    measurement_font=font(size,True)
    measurement_font.setPixelSize(100)
    metrics=QFontMetricsF(measurement_font)
    for pid in ids:
        r=source.get(pid)
        if r is None or placed>=max_labels:
            continue
        p=anchor(r,ext)
        if p is None or not ext.contains(p):
            continue
        ax,ay=screen(item,frame,p)
        label=f'{r["label"]} · {r["n"]}'
        tw=max(20.0,metrics.horizontalAdvance(label)*size*25.4/(100*72)+3.5)
        th=5.0
        moves=[(4,-6),(-tw-4,-6),(4,1.0),(-tw-4,1.0),
               (-tw/2,-10),(-tw/2,5),(6,-12),(-tw-6,7),(8,8),(-tw-8,-13),
               (-tw/2,-16),(-tw/2,11),(10,-16),(-tw-10,12)]
        for dx,dy in moves:
            lx,ly=ax+dx,ay+dy
            pos=(lx,ly,tw,th)
            if lx<x+2 or lx+tw>x+w-2 or ly<y+2 or ly+th>y+h-2:
                continue
            if any(overlap(pos,other) for other in occupied):
                continue
            occupied.append(pos)
            px=max(lx,min(lx+tw,ax))
            py=max(ly,min(ly+th,ay))
            line(a,[(ax,ay),(px,py)],"#68776d",.18)
            box(a,lx,ly,tw,th,"#ffffff","#e0e5e1",.11)
            text(a,lx+1.1,ly+.02,tw-1.5,th,label,size,True)
            placed+=1
            break
    return occupied

def north_scale(a,item,frame,km):
    x,y,w,h=frame
    length=km*1000*w/item.extent().width()
    box(a,x+1.8,y+h-11.1,length+5.0,9.0,"#ffffff")
    bx=x+4
    by=y+h-4.5
    line(a,[(bx,by-1.2),(bx,by),(bx+length,by),(bx+length,by-1.2)],INK,.20)
    text(a,bx,y+h-10.9,length+2.0,4.9,f"{km} км",7.8,False)
    box(a,x+w-10.6,y+2.0,8.2,9.1,"#ffffff")
    text(a,x+w-10.2,y+2.2,7.6,3.3,"С",7.7,True,align=Qt.AlignHCenter)
    cx=x+w-6.5
    line(a,[(cx-1.2,y+8.1),(cx,y+5.8),(cx+1.2,y+8.1)],INK,.19)
    line(a,[(cx,y+5.9),(cx,y+9.6)],INK,.19)

def zoom_frame(a,overview,overview_frame,detail):
    e=detail.extent()
    x1,y1=screen(overview,overview_frame,QgsPointXY(e.xMinimum(),e.yMaximum()))
    x2,y2=screen(overview,overview_frame,QgsPointXY(e.xMaximum(),e.yMinimum()))
    box(a,x1,y1,x2-x1,y2-y1,"transparent","#53645a",.31)

def header(p,key,subtitle):
    a=QgsPrintLayout(p)
    a.initializeDefaults()
    a.setName(LAYOUT_NAMES[key])
    a.pageCollection().pages()[0].setPageSize("A3",QgsLayoutItemPage.Landscape)
    a.renderContext().setDpi(300)
    text(a,13,6,390,14,TITLES[key],23.6,True)
    text(a,13,23,391,8,subtitle,10.5,False,MUTED)
    line(a,[(13,34),(407,34)])
    assert p.layoutManager().addLayout(a)
    return a

def footer(a,tag,method):
    line(a,[(13,280.5),(407,280.5)])
    text(a,13,282,380,5.2,"НИР-3   /   Опрос о восприятии Казани, сентябрь — октябрь 2026   /   Основная группа n = 63   /   Подложка © OpenStreetMap contributors",8.0,False,MUTED)
    text(a,13,287,380,4.5,"Карта отражает ответы участников исследования. Выборка не репрезентирует население Казани.",8.0,False,MUTED)
    text(a,13,291.5,380,4.3,method,7.7,False,MUTED)
    text(a,393,284,14,6,tag,9.1,True,align=Qt.AlignRight)

def colors(a,x,y,ranges,palette,spacing):
    for i,((lo,hi),color) in enumerate(zip(ranges,palette)):
        box(a,x+i*spacing,y,spacing-3.0,3.6,color,"#9da9a2",.10)
        text(a,x+i*spacing,y+4.0,spacing-3.0,4.7,label_range(lo,hi),8.4,False,align=Qt.AlignHCenter)

def geometry_legend(a,x,y,palette,width=123):
    example=palette[len(palette)-2]
    box(a,x,y+1.8,3.05,3.05,example,palette[-1],.17,True)
    text(a,x+4.2,y,22,6.2,"Точка",8.4)
    line(a,[(x+24,y+3.35),(x+32,y+3.35)],example,.78)
    text(a,x+34,y,36,6.2,"Ось линии",8.4)
    box(a,x+62.0,y+1.65,5.2,3.35,rgba(example,103),example,.29)
    text(a,x+69,y,width-69,6.2,"Контур территории",8.4)

def leaders(a,x,y,w,rows,count=5):
    y0=y
    for row in sorted(rows,key=lambda r:(-r["n"],r["label"]))[:count]:
        label=row["label"]
        if len(label)>37:
            label=label[:34]+"…"
        text(a,x,y0,w-14,5.4,label,8.5)
        text(a,x+w-12,y0,12,5.4,str(row["n"]),9.2,True,align=Qt.AlignRight)
        line(a,[(x,y0+5.7),(x+w,y0+5.7)],"#e7ebe8",.12)
        y0+=6.45
    return y0

def l1(project,layers,bases,overview,rows,stats,ranges):
    a=header(project,"L1","Места, названные в ответах о повседневной жизни   ·   Ответили 63 из 63 нынешних жителей")
    main_frame=(13,41,260,231)
    inset_frame=(282,50,125,112)
    main=map_item(a,main_frame,overview,layers+bases[0])
    text(a,282,41,125,7,"Центр Казани · увеличение",10.4,True)
    detail=map_item(a,inset_frame,CENTRE,layers[:len(SHAPES)]+bases[1])
    zoom_frame(a,main,main_frame,detail)
    north_scale(a,main,main_frame,5)
    north_scale(a,detail,inset_frame,1)
    occupied=annotations(a,main,main_frame,rows,["blue_lakes","uritsky","victorypark","gorkomet",
                                      "allreligions","kazan_mall","L1_518cafeb552f"],9.1,8)
    annotations(a,main,main_frame,rows,sorted(DISTRICTS),8.0,7,occupied)
    annotations(a,detail,inset_frame,rows,["blacklake","baumana","L1_dd47752dfe56","gorky",
                 "profsoyuznaya","kremlin","chasha","kazan_mall","L1_b7332cc7a450",
                 "kremlin_bank","L1_868484cf08b8"],8.3,11)
    text(a,282,166,125,7,"Число участников, назвавших место",10.4,True)
    colors(a,282,175,ranges,GREEN,25)
    geometry_legend(a,282,186,GREEN)
    text(a,282,194,125,5.6,"Частота относится к объекту целиком. Районы — пунктиром.",8.3,False,MUTED)
    line(a,[(282,203),(407,203)])
    text(a,282,205,125,7,"Чаще всего названы на карте",10.2,True)
    leaders(a,282,214,125,rows,5)
    text(a,282,251,125,5.7,f'Показано {stats["shown_places"]} мест · в таблице ещё {stats["unshown_places"]}',8.7,True)
    text(a,282,257,125,11,"Неопределённые места учтены в анализе\nи сохранены в таблице.",8.2,False,MUTED)
    footer(a,"Л1","Методика: объединение ответов H + AE + AH, один участник на место.")
    return a

def l2(project,panels,bases,overview,rows,stats,ranges):
    a=header(project,"L2","Число участников, назвавших место в каждом вопросе   ·   Одинаковые масштаб и шкала в обеих панелях")
    for panel,x,title in (("AX",13,"Гость впервые в Казани"),("AY",214,"Гость уже знаком с Казанью")):
        current=[r for r in rows if r["panel"]==panel]
        text(a,x,37,130,8,title,13,True)
        text(a,x+112,38,81,7,"Ответили 63 из 63",9.0,False,MUTED,Qt.AlignRight)
        frame=(x,47,193,127)
        item=map_item(a,frame,overview,panels[panel]+bases[0])
        inset_frame=(x,186,119,76)
        detail=map_item(a,inset_frame,DETAIL2,panels[panel][:len(SHAPES)]+bases[1])
        zoom_frame(a,item,frame,detail)
        north_scale(a,item,frame,5)
        north_scale(a,detail,inset_frame,1)
        ids=["allreligions","blue_lakes","german_switzerland","gorkomet","uritsky","victorypark","chasha"]
        if panel=="AX":
            ids=["allreligions","gorkomet","victorypark","chasha"]
        ids.append("L1_6e18812fba47")
        annotations(a,item,frame,current,ids,8.6,6)
        text(a,x,176,119,8,"Центр · рамка на обзоре",9.6,True)
        detail_ids=["kremlin","baumana","kremlin_bank","L1_dd47752dfe56","blacklake","gorky",
                    "L1_b7332cc7a450","chasha","L1_868484cf08b8"] if panel=="AX" else [
                    "lyadsky","blacklake","hermitage_garden","gorky","kremlin","L1_3d70b1ca0880",
                    "L1_dd47752dfe56","chasha"]
        annotations(a,detail,inset_frame,current,detail_ids,8.1,8)
        tx=x+125
        text(a,tx,185,68,7.2,"Чаще всего на карте",9.6,True)
        leaders(a,tx,194,68,current,4)
        line(a,[(tx,224),(tx+68,224)])
        s=stats[panel]
        text(a,tx,227,68,6.0,f'Показано мест — {s["shown_places"]}',9.0,True)
        text(a,tx,235,68,6.0,f'В таблице ещё {s["unshown_places"]}',8.6,False,MUTED)
    line(a,[(13,266),(407,266)])
    text(a,13,268,117,8,"Число участников, назвавших место",9.3,True)
    colors(a,119,268,ranges,PINK,25)
    geometry_legend(a,271,270,PINK)
    footer(a,"Л2","Методика: AX — первый визит, AY — знакомство с городом. Неопределённые места учтены в анализе и сохранены в таблице. Районы показаны пунктиром.")
    return a

def impact_chart(a,survey):
    text(a,259,43,148,8,"Что может мешать жителям",13,True)
    answered=survey['statuses']['Q_BC']['answered']
    text(a,259,52,148,6.5,f"Ответил {answered} из 63 · Можно было выбрать несколько вариантов",8.5,False,MUTED)
    options=sorted(survey['bc'],key=lambda r:(-r['n'],r['code']))
    x=340
    w=55
    tick_max=((max(r['n'] for r in options)+9)//10)*10
    for n in range(0,tick_max+1,10):
        mark=x+w*n/tick_max
        text(a,mark-4,62,8,4.8,str(n),7.6,False,MUTED,Qt.AlignHCenter)
        line(a,[(mark,68),(mark,181)],"#e7e3dd",.13)
    for index,option in enumerate(options):
        y=69+index*10.05
        n=option['n']
        label=option['label'].replace('менее уютными','менее уютным')
        text(a,259,y,79,6.2,label,8.5)
        if n:
            color="#8b9691" if option['code']=='BL' else '#ca743f'
            box(a,x,y+1.1,w*n/tick_max,4.05,color)
        text(a,x+w+2,y,10,6.2,str(n),8.8,True,align=Qt.AlignRight)
    text(a,259,184,148,6.1,"Число участников · Свободных вариантов не было",8.3,False,MUTED)

def l3(project,layers,bases,overview,rows,stats,ranges,survey):
    a=header(project,"L3","Число участников, отметивших место в контексте чрезмерной туристской многолюдности")
    overview_frame=(13,45,123,78)
    detail_frame=(13,138,234,135)
    main=map_item(a,overview_frame,overview,layers+bases[0])
    detail=map_item(a,detail_frame,DETAIL2,layers+bases[1])
    zoom_frame(a,main,overview_frame,detail)
    north_scale(a,main,overview_frame,5)
    north_scale(a,detail,detail_frame,1)
    annotations(a,main,overview_frame,rows,['allreligions'],7.8,1)
    detail_ids=['baumana','kremlin','kremlin_bank','farmers','profsoyuznaya','blacklake','L1_dd47752dfe56','kaban']
    annotations(a,detail,detail_frame,rows,detail_ids,9.5,8)
    ba_yes=sum(r['n'] for r in survey['ba'][:2])
    bo_yes=sum(r['n'] for r in survey['bo'][:2])
    text(a,144,45,103,7,"Есть ли места, где туристов слишком много?",9.7,True)
    text(a,144,53,103,13,f"{ba_yes} из 63",20,True,"#9b302e")
    text(a,144,68,103,5.9,"Ответили «да» или «скорее да»",9.0,False,MUTED)
    line(a,[(144,78),(247,78)])
    answered=survey['statuses']['Q_BB']['answered']
    text(a,144,80,103,6.0,f"Ответили на уточняющий вопрос — {answered}",8.7,True)
    text(a,144,87,103,6.0,f"Нанесено мест — {stats['shown_places']} · В таблице ещё {stats['unshown_places']}",8.5,False,MUTED)
    text(a,144,98,103,6.8,"Число участников на объект",9.4,True)
    colors(a,144,107,ranges,WARM,26)
    text(a,13,126,97,7.5,"Центр Казани · рамка на обзоре",10.5,True)
    geometry_legend(a,119,126,WARM)
    line(a,[(252,44),(252,273)],"#d3d1cd",.20)
    impact_chart(a,survey)
    line(a,[(259,196),(407,196)])
    text(a,259,199,148,8,"Пожелания о популяризации",13,True)
    text(a,259,208,148,13,f"{bo_yes} из 63",20,True,"#9b302e")
    text(a,259,222,148,6.4,"Ответили «да» или «скорее да» на вопрос о местах,",9.1)
    text(a,259,228,148,6.4,"которые лучше не делать популярнее.",9.1)
    text(a,259,239,148,6.2,f"Содержательных уточнений — {len(survey['bp'])}",9.6,True)
    text(a,259,248,148,6.2,"Среди причин — сохранение Голубых озёр",9.0,False,MUTED)
    text(a,259,254,148,6.2,"и неурбанизированного урочища у Казанки.",9.0,False,MUTED)
    text(a,259,264,148,6.2,"Места и пояснения приведены в отчёте.",8.5,False,MUTED)
    footer(a,"Л3","Оценка основана на восприятии участников. Для измерения загруженности нужны наблюдения. Неопределённые места учтены в анализе и сохранены в таблице.")
    return a

def make(root,rows,overview,stats,survey):
    shown=[r for r in rows if r["status"]=="Показано"]
    p,thematics,base1,base2,intervals=setup(root,shown,overview)
    layouts=[
        l1(p,thematics["L1"],(base1,base2),overview,[r for r in shown if r["panel"]=="L1"],stats["L1"],intervals["L1"]),
        l2(p,thematics,(base1,base2),overview,[r for r in shown if r["panel"] in {"AX","AY"}],stats,intervals["L2"]),
        l3(p,thematics['BB'],(base1,base2),overview,[r for r in shown if r["panel"]=="BB"],stats['BB'],intervals['L3'],survey),
    ]
    target=root/"01_QGIS/Казань_НИР3_Л1–Л3.qgz"
    p.setFileName(str(target))
    assert p.write()
    for key,a in zip(OUTPUT,layouts):
        exporter=QgsLayoutExporter(a)
        image=QgsLayoutExporter.ImageExportSettings()
        image.dpi=300
        image.exportMetadata=False
        pdf=QgsLayoutExporter.PdfExportSettings()
        pdf.dpi=300
        pdf.rasterizeWholeImage=True
        pdf.flags|=QgsLayoutRenderContext.FlagLosslessImageRendering
        stem=root/"02_Карты"/OUTPUT[key]
        assert exporter.exportToImage(str(stem.with_suffix(".png")),image)==QgsLayoutExporter.Success, key
        assert exporter.exportToPdf(str(stem.with_suffix(".pdf")),pdf)==QgsLayoutExporter.Success, key
    return intervals
