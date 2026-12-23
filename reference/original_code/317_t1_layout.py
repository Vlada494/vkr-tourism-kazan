from pathlib import Path
import json,os,shutil,sqlite3
os.environ['OGR_SQLITE_JOURNAL']='DELETE'
from qgis.core import *
from qgis.PyQt.QtGui import QColor,QFont,QPolygonF
from qgis.PyQt.QtCore import QPointF,Qt

ROOT=Path('outputs/NIR-3-revised')
OLD_PROJECT=next((ROOT/'01_QGIS').glob('*.qgz'))
SOURCE_CONTEXT=Path.home()/'Documents/Codex/2026-10-28/x20/work/nir3_city_basemap/osm_city_context.gpkg'
STAGE=Path('work/t1_stage').resolve()
GIS=STAGE/'01_QGIS'
PROJECT=GIS/OLD_PROJECT.name
GPKG=GIS/'tourism_series.gpkg'
CONTEXT=GIS/'osm_t1_context.gpkg'
CRS=QgsCoordinateReferenceSystem('EPSG:32639')
CITY=QgsRectangle(362000,6162150,399950,6201300)
PANEL_W=192
DETAIL_H=106
DETAIL_Y=149
ZOOM_H=6400
ZOOM=QgsRectangle(378150,6181850,378150+ZOOM_H*PANEL_W/DETAIL_H,6181850+ZOOM_H)
TITLE='Официальное и коммерческое предложение'
SUBTITLE='Пространственное распределение объектов, включённых в официальные и коммерческие туристские программы'
LEGEND='Количество программ, включающих объекты в ячейке'
INK='#262626'
GRAY='#5a5a5a'
PAPER='#ffffff'
BACKGROUND='#f5f5f5'
OFF_ACCENT='#873f57'
COM_ACCENT='#4f6d45'
OFF=['#e7c9d1','#d9a0ad','#c78194','#a65b73','#75384f']
COM=['#cedfc3','#abc39e','#6f8d60']
BREAKS=[('=1','1'),('=2','2'),('=3','3'),(' BETWEEN 4 AND 6','4–6'),(' BETWEEN 7 AND 9','7–9')]

def read_layer(path,table):
    l=QgsVectorLayer(str(path)+'|layername='+table,table,'ogr')
    assert l.isValid(),(path,table)
    return l

def fill(color,outline='transparent',width=.14):
    return QgsFillSymbol.createSimple({'color':color,'outline_color':outline,'outline_width':str(width),'joinstyle':'round'})

def stroke(color,width=.18,style='solid'):
    return QgsLineSymbol.createSimple({'line_color':color,'line_width':str(width),'line_style':style,
        'capstyle':'round','joinstyle':'round'})

def add_layer(project,group,path,table,name,subset=None,symbol=None):
    layer=read_layer(path,table)
    layer.setName(name)
    if subset:
        assert layer.setSubsetString(subset)
    if symbol:
        layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    project.addMapLayer(layer,False)
    group.addLayer(layer).setItemVisibilityChecked(False)
    return layer

def colors(layer,field,palette,width):
    root=QgsRuleBasedRenderer.Rule(None)
    for (op,label),color in zip(BREAKS,palette):
        rule=QgsRuleBasedRenderer.Rule(fill(color,'#ffffff',width))
        rule.setFilterExpression(f'"{field}"'+op)
        rule.setLabel(label)
        root.appendChild(rule)
    layer.setRenderer(QgsRuleBasedRenderer(root))

def text(layout,x,y,w,h,value,size,color=INK,bold=False,align=Qt.AlignLeft):
    item=QgsLayoutItemLabel(layout)
    item.setMargin(0)
    item.setText(value)
    font=QFont('Segoe UI')
    font.setPointSizeF(size)
    font.setWeight(QFont.DemiBold if bold else QFont.Normal)
    item.setFont(font)
    item.setFontColor(QColor(color))
    item.setHAlign(align)
    item.setVAlign(Qt.AlignVCenter)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def box(layout,x,y,w,h,color,outline='transparent',width=.14,ellipse=False):
    item=QgsLayoutItemShape(layout)
    item.setShapeType(QgsLayoutItemShape.Ellipse if ellipse else QgsLayoutItemShape.Rectangle)
    item.setSymbol(fill(color,outline,width))
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def line(layout,points,color,width=.18,style='solid'):
    item=QgsLayoutItemPolyline(QPolygonF([QPointF(x,y) for x,y in points]),layout)
    item.setSymbol(stroke(color,width,style))
    layout.addLayoutItem(item)
    return item

def map_item(layout,x,y,w,h,extent,layers):
    item=QgsLayoutItemMap(layout)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    item.setCrs(CRS)
    item.setKeepLayerSet(True)
    item.setLayers(layers)
    item.setBackgroundEnabled(True)
    item.setBackgroundColor(QColor(BACKGROUND))
    item.setFrameEnabled(True)
    item.setFrameStrokeColor(QColor('#bdbdbd'))
    item.setFrameStrokeWidth(QgsLayoutMeasurement(.2))
    item.zoomToExtent(extent)
    return item

def point_to_layout(item,point,x,y,w,h):
    ext=item.extent()
    return x+w*(point.x()-ext.xMinimum())/ext.width(),y+h*(ext.yMaximum()-point.y())/ext.height()

def coordinates():
    with sqlite3.connect(GPKG) as db:
        return db.execute("""SELECT h.hex_id,r.center_e,r.center_n,h.official_n,h.commercial_n
            FROM hex_metrics h JOIN hex_reference r USING(hex_id)
            WHERE official_n>0 OR commercial_n>0""").fetchall()

def prepare():
    GIS.mkdir(exist_ok=True,parents=True)
    for source,target in [(OLD_PROJECT,PROJECT),(ROOT/'01_QGIS/tourism_series.gpkg',GPKG),(SOURCE_CONTEXT,CONTEXT)]:
        shutil.copyfile(source,target)

def setup_project():
    p=QgsProject.instance()
    assert p.read(str(PROJECT))
    assert len(p.layoutManager().layouts())==8
    old=[l for l in p.layoutManager().layouts() if l.name().startswith('01 · ')]
    assert len(old)==1
    p.layoutManager().removeLayout(old[0])
    group=p.layerTreeRoot().insertGroup(0,'Т1 · Официальное и коммерческое предложение')
    group.setExpanded(False)
    outline=add_layer(p,group,GPKG,'kazan_boundary','Т1 · граница исследования',symbol=fill('#fcfcfc','#a5a5a5',.24))
    water=add_layer(p,group,CONTEXT,'water','Т1 · водоёмы',symbol=fill('#dddddd','#d5d5d5',.10))
    streams=add_layer(p,group,CONTEXT,'waterways','Т1 · реки и каналы',symbol=stroke('#cecece',.14))
    avenue_top=add_layer(p,group,CONTEXT,'streets','Т1 · основные дороги, обзор',"""kind='arterial'""",stroke('#c3c3c3',.13))
    avenue=add_layer(p,group,CONTEXT,'streets','Т1 · основные дороги, увеличение',"""kind='arterial'""",stroke('#c3c3c3',.18))
    road=add_layer(p,group,CONTEXT,'streets','Т1 · уличная сеть, увеличение',"""kind='street'""",stroke('#dfdfdf',.11))
    local_top=add_layer(p,group,CONTEXT,'streets','Т1 · уличная сеть, обзор',"""kind='street'""",stroke('#e1e1e1',.07))
    themes={}
    for key,field,palette in [('Официальное','official_n',OFF),('Коммерческое','commercial_n',COM)]:
        for part,weight in [('обзор',.020),('увеличение',.12)]:
            lay=add_layer(p,group,GPKG,'hex_metrics',f'{key} предложение · {part}',f'"{field}">0')
            colors(lay,field,palette,weight)
            themes[key,part]=lay
    return p, themes, [avenue_top,local_top,streams,water,outline],[avenue,road,streams,water,outline]

def label_anchors():
    anchors={}
    for table in ('places_points','places_areas'):
        l=read_layer(GPKG,table)
        for f in l.getFeatures():
            g=f.geometry()
            if g.isEmpty():
                continue
            if g.type()==Qgis.GeometryType.Polygon:
                g=g.pointOnSurface()
            anchors[f['place_id']]=QgsPointXY(g.asMultiPoint()[0] if g.isMultipart() else g.asPoint())
    return anchors

def scale(a,item,x,y,w,h,meters):
    length=w*meters/item.extent().width()
    left=x+4
    bottom=y+h-4
    box(a,left-1,bottom-6.8,length+9,8.1,'#ffffff')
    line(a,[(left,bottom-1.6),(left,bottom),(left+length,bottom),(left+length,bottom-1.6)],'#333333',.26)
    text(a,left,bottom-6.3,length+7,4.7,f'{meters//1000} км',7.6)
    text(a,x+w-10,y+1,8,7,'↑ С',8.4,INK,True)

def framed_cells(ext,field_idx):
    # Count fully enclosed cells by the original geometry bounding boxes.
    l=read_layer(GPKG,'hex_metrics')
    key='official_n' if field_idx==3 else 'commercial_n'
    g=QgsFeatureRequest().setFilterExpression(f'"{key}">0')
    return sum(ext.contains(f.geometry().boundingBox()) for f in l.getFeatures(g))

def place_label(a,item,frame,point,label,dx,dy,w,strong=False):
    x,y=point_to_layout(item,point,*frame)
    tx=x+dx
    ty=y+dy
    h=8.9 if '\n' in label else 5.2
    edge=min(max(x,tx),tx+w)
    target_y=min(max(y,ty+.6),ty+h-.6)
    assert frame[0]+.3<=tx and tx+w<=frame[0]+frame[2]-.3,(label,tx,frame)
    assert frame[1]+.3<=ty and ty+h<=frame[1]+frame[3]-.3,(label,ty,frame)
    if frame[3]==DETAIL_H:
        line(a,[(x,y),(edge,target_y)],'#686868',.165)
        box(a,x-.61,y-.61,1.22,1.22,PAPER,'#595959',.18,ellipse=True)
    else:
        d=((edge-x)**2+(target_y-y)**2)**.5
        start=(x+.9*(edge-x)/d,y+.9*(target_y-y)/d)
        line(a,[start,(edge,target_y)],'#686868',.145)
    box(a,tx,ty,w,h,PAPER)
    text(a,tx+1.0,ty,w-1.6,h,label,8.8 if strong else 8.4,INK,strong)

def make_layout(p,themes,top_base,bottom_base):
    a=QgsPrintLayout(p)
    a.initializeDefaults()
    a.setName('01 · '+TITLE)
    a.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
    box(a,0,0,420,297,PAPER)
    text(a,13,8,336,16,TITLE,27,INK,True)
    text(a,13,24,394,10,SUBTITLE,12,GRAY)
    text(a,346,9,61,12,'Казань · данные на 11.11.2026',9,GRAY,False,Qt.AlignRight)
    line(a,[(13,36),(407,36)],'#aaaaaa',.2)
    anchors=label_anchors()
    data=coordinates()
    counts={}
    with sqlite3.connect(GPKG) as db:
        card_stats={name:(total,located) for name,total,located in db.execute("""SELECT kind,count(DISTINCT program_id),
            count(DISTINCT CASE WHEN hex_id IS NOT NULL THEN program_id END)
            FROM program_position WHERE period='актуальный снимок' GROUP BY kind""")}
    label_config={
        'Официальное':[
            ('kremlin','Казанский кремль',-37,-8,33,True),
            ('chasha','Чаша',-24,-8,20,True),
            ('library','Национальная библиотека РТ',10,-7,53,False),
            ('epiphany','Богоявленский собор',11,-10,43,False),
            ('KZN_OFF_641b987b9feb','Музей чак-чака',-43,-3,35,True),
            ('kamal_old','Старое здание\nтеатра Камала',12,-2,38,True),
            ('kamal_new','Новое здание\nтеатра Камала',18,-7,39,False),
        ],
        'Коммерческое':[
            ('kremlin','Казанский кремль',-37,-11,33,True),
            ('kulsharif','Мечеть Кул-Шариф',-38,4,34,True),
            ('farmers','Дворец земледельцев',13,-6,42,False),
            ('chasha','Чаша',-23,-8,20,False),
            ('wheel','Колесо «Вокруг света»',13,0,42,False),
            ('akbars','Ак Барс Арена',11,-3,31,False),
            ('kamal_old','Старое здание\nтеатра Камала',-39,-2,35,False),
            ('ekiyat','Театр кукол «Экият»',13,-8,39,True),
        ]
    }
    for idx,(left,kind,source,accent,palette) in enumerate([
        (13,'Официальное','Туристический портал Казани',OFF_ACCENT,OFF),
        (215,'Коммерческое','Выборка Tripster и Sputnik8',COM_ACCENT,COM)
    ],3):
        box(a,left,43,2.2,5.5,accent)
        text(a,left+4.2,40.6,PANEL_W-4.2,10,kind+' предложение',15,INK,True)
        top_frame=(left,54,PANEL_W,82)
        detail_frame=(left,DETAIL_Y,PANEL_W,DETAIL_H)
        top=map_item(a,*top_frame,CITY,[themes[kind,'обзор']]+top_base)
        bottom=map_item(a,*detail_frame,ZOOM,[themes[kind,'увеличение']]+bottom_base)
        actual=bottom.extent()
        assert abs(actual.width()-ZOOM.width())<.01 and abs(actual.height()-ZOOM.height())<.01
        n=sum(bool(r[idx]) for r in data)
        hit=framed_cells(actual,idx)
        counts[kind]=(hit,n)
        max_inside=max(r[idx] for r in data)
        assert all(actual.contains(QgsPointXY(r[1],r[2])) for r in data if r[idx]==max_inside)
        fx,fy=point_to_layout(top,QgsPointXY(actual.xMinimum(),actual.yMaximum()),*top_frame)
        fr,fb=point_to_layout(top,QgsPointXY(actual.xMaximum(),actual.yMinimum()),*top_frame)
        # The overview has enough blank space on the west to explain the source sample.
        total,located=card_stats[kind.casefold()]
        noun='программ' if idx==3 else 'карточек'
        box(a,left+4,59.3,48.5,20.7,'#ffffff','#e4e4e4',.13)
        text(a,left+6.1,60.2,45,6.0,source,8.8,accent,True)
        text(a,left+6.1,66.5,44.3,11.3,f'Объекты привязаны\nв {located} из {total} {noun}',8.5,GRAY)
        place_label(a,top,top_frame,anchors['allreligions'],'Храм всех религий',-40,-4,33)
        for place,label,dx,dy,w,important in label_config[kind]:
            place_label(a,bottom,detail_frame,anchors[place],label,dx,dy,w,important)
        for coords,name,w in [
            (QgsPointXY(382230,6186300),'Казанка',18),
            (QgsPointXY(382070,6182750),'Нижний Кабан',29),
        ]:
            px,py=point_to_layout(bottom,coords,*detail_frame)
            text(a,px-w/2,py-2.6,w,5.2,name,8,'#686868',False,Qt.AlignHCenter)
        scale(a,top,*top_frame,5000)
        scale(a,bottom,*detail_frame,1000)
        # The two diagonals connect corresponding corners of the two frames.
        line(a,[(fx,fy),(left,DETAIL_Y)],'#777777',.18)
        line(a,[(fr,fy),(left+PANEL_W,DETAIL_Y)],'#777777',.18)
        box(a,fx,fy,fr-fx,fb-fy,'transparent','#424242',.22)
    line(a,[(13,259),(407,259)],'#bdbdbd',.16)
    text(a,13,260,394,7,LEGEND,10.5,INK,True)
    for left,palette in [(13,OFF),(215,COM)]:
        for i,(color,(_,label)) in enumerate(zip(palette,BREAKS)):
            x=left+26*i
            box(a,x,269,9,3.7,color,'#aeaeae',.10)
            text(a,x+11,267.3,16,7,label,9.1)
    text(a,293,267.5,114,7,'Без заливки · нет привязанных объектов выборки',8.4,GRAY)
    line(a,[(13,277),(407,277)],'#bdbdbd',.16)
    text(a,13,278.3,393,6.5,'Программа учитывается в ячейке один раз, даже если в неё включено несколько объектов этой ячейки.',8.55,GRAY)
    text(a,13,285.6,393,6.3,'НИР-3  /  Сетка 250 м  /  Подложка © OpenStreetMap contributors',8.4,GRAY)
    text(a,394,285.6,13,6.3,'Т1',8.5,INK,True,Qt.AlignRight)
    assert p.layoutManager().addLayout(a)
    (STAGE/'t1_counts.json').write_text(json.dumps(counts,ensure_ascii=False),encoding='utf-8')
    return a

def main():
    prepare()
    p,themes,top,bottom=setup_project()
    a=make_layout(p,themes,top,bottom)
    p.setFileName(str(PROJECT))
    assert p.write()
    exporter=QgsLayoutExporter(a)
    opts=QgsLayoutExporter.PdfExportSettings()
    opts.dpi=300
    opts.rasterizeWholeImage=True
    result=exporter.exportToPdf(str(STAGE/'t1.pdf'),opts)
    assert result==QgsLayoutExporter.Success,exporter.errorMessage()
    print((STAGE/'t1_counts.json').read_text(encoding='utf-8'),flush=True)

if __name__=='__main__':
    app=QgsApplication([],False)
    app.initQgis()
    main()

