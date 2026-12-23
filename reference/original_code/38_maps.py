"""Make editable QGIS layouts and paired PNG/PDF exports for comparison maps."""
from pathlib import Path
import json
import os
import sys

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase
from qgis.core import (
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem,
    QgsFillSymbol, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemShape,
    QgsLayoutPoint, QgsLayoutSize, QgsLineSymbol, QgsMarkerSymbol, QgsPalLayerSettings,
    QgsPrintLayout, QgsRectangle, QgsRendererCategory, QgsSingleSymbolRenderer,
    QgsTextBufferSettings, QgsTextFormat, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
import compare as c

INK='#1d2b28'
GRAY='#52635d'
EDGE='#bfc9c1'
AMBER='#c97728'
GREEN='#35735f'
PINK='#a62659'
TEAL='#225c62'
YELLOW='#dfac39'
BASE='#fafaf9'
FONTS='Arial'

def make_symbol(geom,color,width=1.0,style='solid',fill=None, marker='circle'):
    if geom=='point':
        return QgsMarkerSymbol.createSimple({'name':marker,'color':color,'outline_color':'#ffffff',
                                              'outline_width':'0.18','size':str(width)})
    if geom=='line':
        return QgsLineSymbol.createSimple({'line_color':color,'line_width':str(width),
                                            'line_style':style,'capstyle':'round','joinstyle':'round'})
    return QgsFillSymbol.createSimple({'color':fill or color,'outline_color':color,
                                        'outline_style':style,'outline_width':str(width),'style':'solid' if fill else 'no'})

def layer_labels(layer, geom, names):
    if not names:
        return
    s=QgsPalLayerSettings()
    values=' '.join(f"WHEN '{key}' THEN '{name}'" for key,name in names.items())
    s.fieldName=f'CASE "id" {values} ELSE NULL END'
    s.isExpression=True
    s.dist=1.1
    fmt=QgsTextFormat()
    fmt.setFont(QFont(FONTS))
    fmt.setSize(7)
    fmt.setColor(QColor(INK))
    buffer=QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(0.7)
    buffer.setColor(QColor('white'))
    fmt.setBuffer(buffer)
    s.setFormat(fmt)
    if geom=='line':
        s.placement=Qgis.LabelPlacement.Horizontal
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)

def label(layout,x,y,w,h,text,size=9,color=INK,bold=False,halign=None):
    item=QgsLayoutItemLabel(layout)
    item.setText(text)
    item.setMargin(0)
    font=QFont(FONTS)
    font.setPointSizeF(size)
    font.setBold(bold)
    item.setFont(font)
    item.setFontColor(QColor(color))
    if halign is not None:
        item.setHAlign(halign)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def rect(layout,x,y,w,h,stroke=EDGE,fill=None,width=0.23,ellipse=False):
    item=QgsLayoutItemShape(layout)
    item.setShapeType(QgsLayoutItemShape.Ellipse if ellipse else QgsLayoutItemShape.Rectangle)
    item.setSymbol(make_symbol('area',stroke,width,fill=fill))
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    return item

def frame(layout,x,y,w,h,layers,extent,overview=None,scale=1):
    item=QgsLayoutItemMap(layout)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(w,h))
    item.setCrs(c.CRS)
    item.setBackgroundColor(QColor(BASE))
    item.setLayers(layers)
    item.setKeepLayerSet(True)
    item.setKeepLayerStyles(True)
    item.zoomToExtent(extent)
    item.setFrameEnabled(True)
    item.setFrameStrokeColor(QColor(EDGE))
    if overview is not None:
        ex=item.extent()
        rx=x+(overview.xMinimum()-ex.xMinimum())*w/ex.width()
        ry=y+(ex.yMaximum()-overview.yMaximum())*h/ex.height()
        rect(layout,rx,ry,overview.width()*w/ex.width(),overview.height()*h/ex.height(),TEAL,width=0.5)
    ex=item.extent()
    scale_width=scale*1000*w/ex.width()
    rect(layout,x+2,y+h-10,scale_width+6,8,'#ffffff',fill='#ffffff',width=0.1)
    label(layout,x+4,y+h-9,scale_width+3,4.5,f'{scale} км',6.8)
    rect(layout,x+4,y+h-4.2,scale_width,0.25,INK,fill=INK,width=0.1)
    rect(layout,x+w-10,y+2,8,12,'#ffffff',fill='#ffffff',width=0.1)
    label(layout,x+w-10,y+3,8,9,'С\n↑',7.5,INK,True,Qt.AlignHCenter)
    return item

def key(layout,x,y,color,text,w=61):
    rect(layout,x,y+1.0,3.0,3.0,color,fill=color,width=0.1,ellipse=True)
    label(layout,x+5,y,w,5,text,8.2)

def header(project, code, title, subtitle):
    layout=QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(code+' · '+title)
    layout.pageCollection().page(0).setPageSize('A3',layout.pageCollection().page(0).Landscape)
    label(layout,12,10,280,6,'НИР-3   /   ЭТАП 5   /   КАЗАНЬ',10,TEAL,True)
    label(layout,372,10,36,7,code,13,TEAL,True,Qt.AlignRight)
    label(layout,12,19,397,13,title,20 if len(title)>58 else 22,INK,True)
    label(layout,12,35,396,7,subtitle,10,GRAY)
    rect(layout,12,45,396,0.25,EDGE,fill=EDGE,width=0.08)
    return layout

def footer(layout):
    rect(layout,12,278,396,0.25,EDGE,fill=EDGE,width=0.08)
    label(layout,12,281,396,6,'Ремоделирование туристского каркаса Казани с учётом интересов горожан  /  Подложка © OpenStreetMap contributors',8,GRAY)
    label(layout,12,287,396,5,'Единицы учёта и основания сопоставления приведены в сводной таблице.  •  Сетка 250 м  /  EPSG:32639',7.5,GRAY)

def extent_for(box, width, ratio):
    center=box.center()
    return QgsRectangle(center.x()-width/2,center.y()-width/ratio/2,center.x()+width/2,center.y()+width/ratio/2)

def safe_bbox(layers, ids):
    bounds=QgsRectangle()
    bounds.setNull()
    for l in layers:
        for f in l.getFeatures():
            if f['id'] in ids:
                bounds.combineExtentWith(f.geometry().boundingBox())
    return bounds

def map_series():
    project=c.source_project()
    tree=project.layerTreeRoot()
    previous=set(project.mapLayers())
    for node in tree.children():
        node.setItemVisibilityChecked(False)
        node.setExpanded(False)
    top=tree.insertGroup(0,'Этап 5 · Комплексное сопоставление')
    bg_layers=project.mapLayers()
    base_names=['Улицы подложки','Железные дороги подложки','Реки и каналы подложки']
    basemap=[]
    for n in base_names:
        basemap += [l for l in bg_layers.values() if l.name()==n]
    water=[l for l in bg_layers.values() if l.source().split('|')[0].endswith('osm_city_context.gpkg') and '|layername=water' in l.source() and '|layername=waterways' not in l.source()]
    assert len(water)==1 and len(basemap)==3
    basemap+=water
    boundary=next(l for l in bg_layers.values() if '|layername=kazan_boundary' in l.source())
    base_project_boundary=boundary.clone()
    base_project_boundary.setName('Граница Казани · рабочий контур')
    base_project_boundary.setRenderer(QgsSingleSymbolRenderer(make_symbol('area','#adb9b1',0.18,'dash')))
    project.addMapLayer(base_project_boundary,False)
    top.addLayer(base_project_boundary)
    basemap=[base_project_boundary]+basemap
    bounds=boundary.extent()
    focus=['kremlin','baumana','kaban','kaban_bank','chasha','kremlin_bank','blacklake','tukay_square']
    source=[c.vec(c.GPKG,'objects_'+x) for x in ('point','line','area')]
    by_id={f['id']:f for layer in source for f in layer.getFeatures()}
    box=safe_bbox(source,focus)
    assert not box.isNull()
    detail=extent_for(box,max(7200,box.width()+3000,(box.height()+1700)*194/127),194/127)
    city=extent_for(bounds,max(bounds.width(),bounds.height()*121/78)*1.08,121/78)
    print('frame',detail.toString(),city.toString(),flush=True)

    groups={}
    def add(l, code, visible=False):
        if code not in groups:
            groups[code]=top.addGroup(code)
        project.addMapLayer(l,False)
        node=groups[code].addLayer(l)
        node.setItemVisibilityChecked(visible)
        node.setExpanded(False)
        return l

    def object_layers(code, name, query, classification, categories, count=None, breaks=(), names=None,
                      dash='solid', marker='circle', small=False, visible=False):
        result=[]
        for g,caption in [('point','точки'),('line','линии'),('area','территории')]:
            l=c.vec(c.GPKG,'objects_'+g)
            l.setName(f'{name} · {caption}')
            assert l.setSubsetString(query)
            field=classification or "'Все'"
            if count:
                cases=' '.join(f'WHEN "{count}" <= {b} THEN {i}' for i,b in enumerate(breaks))
                field=f"{field} || ':' || (CASE {cases} ELSE {len(breaks)} END)"
            symbols=[]
            for group,color in categories.items():
                for i in range(len(breaks)+1):
                    sizes=[1.45,2.2,3.15,4.4] if not small else [1.04,1.44,2.18,3.05]
                    widths=[0.30,0.48,0.72,0.98] if not small else [0.19,0.30,0.48,0.68]
                    fill=None
                    if g=='area':
                        q=QColor(color)
                        q.setAlpha(33 if not small else 21)
                        fill=f'{q.red()},{q.green()},{q.blue()},{q.alpha()}'
                    sym=make_symbol(g,color,sizes[i] if g=='point' else widths[i],dash,fill,marker)
                    value=f'{group}:{i}' if count else group
                    symbols.append(QgsRendererCategory(value,sym,str(value)))
            l.setRenderer(QgsCategorizedSymbolRenderer(field,symbols))
            layer_labels(l,g,names)
            result.append(add(l,code,visible))
        return result

    selected_labels={'baumana':'ул. Баумана','kremlin':'Кремль','chasha':'Чаша','kaban_bank':'наб. Кабана',
                     'blacklake':'Чёрное озеро','kremlin_bank':'Кремлёвская наб.','kaban':'Нижний Кабан'}
    pal1={'Оба блока':GREEN,'Туристский':AMBER,'Локальный':PINK}
    l1_t=object_layers('С1','Т1 и Т2','"tour"=1','"s1_class"',pal1,'t2',(0,9,49),selected_labels,small=True,visible=True)
    l1_l=object_layers('С1','Повседневное использование','"m_l1"=1','"s1_class"',pal1,'l1',(1,4,9),selected_labels)
    mini_t=object_layers('С1','Туристские места · обзор','"tour"=1','"s1_class"',pal1,'t2',(0,9,49),small=True)
    mini_l=object_layers('С1','Локальные места · обзор','"m_l1"=1','"s1_class"',pal1,'l1',(1,4,9),small=True)
    stats=json.loads((c.WORK/'summary.json').read_text(encoding='utf-8'))
    stats_by={r['Карта']:r for r in stats['checks']}
    def annotate(layout, map_item, x0, labels):
        ex=map_item.extent()
        for key,text,dx,dy in labels:
            g=by_id[key].geometry()
            point=g.pointOnSurface() if g.type()==2 else g.interpolate(g.length()*0.56) if g.type()==1 else g.centroid()
            if point.isEmpty():
                continue
            p=point.asPoint()
            x=x0+194*(p.x()-ex.xMinimum())/ex.width()
            y=60+127*(ex.yMaximum()-p.y())/ex.height()
            w=len(text)*1.70+3.5
            if not (x0+1<x+dx and x+dx+w<x0+193 and 61<y+dy<181):
                continue
            item=label(layout,x+dx,y+dy,w,4.8,text,7.8,INK)
            item.setMargin(0.75)
            item.setBackgroundColor(QColor(255,255,255,235))
            item.setBackgroundEnabled(True)

    annotations=[
        ('chasha','Чаша',2,2),('kremlin','Кремль',2,-4),
        ('kremlin_bank','Кремлёвская наб.',1,-6),('blacklake','Чёрное озеро',4,-2),
        ('baumana','ул. Баумана',-17,3),('kaban','Нижний Кабан',2,1),
    ]
    def pair_layout(code,title,subtitle,left,right,ll,rl,overview,left_notes=(),right_notes=()):
        l=header(project,code,title,subtitle)
        label(l,12,51,194,6,left,11,INK,True)
        label(l,214,51,194,6,right,11,INK,True)
        left_map=frame(l,12,60,194,127,ll+basemap,detail)
        right_map=frame(l,214,60,194,127,rl+basemap,detail)
        annotate(l,left_map,12,left_notes)
        annotate(l,right_map,214,right_notes)
        label(l,12,190,121,5,'Казань  /  рамка увеличения',8.7,INK,True)
        frame(l,12,197,121,77,overview+basemap,city,detail,scale=5)
        footer(l)
        return l

    s1=pair_layout('С1','Туристская представленность и повседневное использование',
                   'Где совпадают места, названные в туристских источниках и в ответах жителей',
                   'Т1 + Т2  /  туристские источники','Л1  /  повседневное использование',
                   l1_t,l1_l,mini_l+mini_t,annotations,annotations)
    n=stats_by['С1']['Совпадений двух блоков среди нанесённых']
    label(s1,141,192,267,7,f'{n} нанесённых мест представлены в обоих блоках',13,GREEN,True)
    key(s1,141,202,GREEN,'Оба блока',63)
    key(s1,226,202,AMBER,'Только туристский блок',74)
    key(s1,321,202,PINK,'Только локальный блок',82)
    label(s1,141,212,267,11,'Слева размер знака или толщина контура показывает число отзывов Т2.\nКлассы 0 (только Т1), 1–9, 10–49, 50 и более.',9.2)
    label(s1,141,226,267,11,'Справа размер знака или толщина контура показывает число участников Л1.\nКлассы 1, 2–4, 5–9, 10 и более.',9.2)
    label(s1,141,241,267,10,'Точка — малый объект, линия — ось протяжённого объекта, заливка — территория.\nЧастоты маршрутов и экскурсий Т1 по каждому месту приведены в таблице.',8.8,GRAY)
    label(s1,141,257,267,12,'Баумана — 366 отзывов и 14 участников Л1.\nПарк «Чёрное озеро» — 29 отзывов и 14 участников Л1.',9.5)

    pal2={'Оба':GREEN,'Официальные':AMBER,'Коммерческие':'#b3472d','Только отзывы':YELLOW,'Без записи Т1/Т2':PINK}
    ax=object_layers('С2','AX · первое знакомство','"m_ax"=1','"offer"',pal2,'ax',(1,4,9),selected_labels)
    ay=object_layers('С2','AY · повторное знакомство','"m_ay"=1','"offer"',pal2,'ay',(1,4,9),selected_labels)
    s2_over=object_layers('С2','Два сценария · обзор','"m_ax"=1 OR "m_ay"=1','"offer"',pal2,small=True)
    s2=pair_layout('С2','Рекомендации жителей и туристское предложение',
                   'Одинаковый масштаб и общие классы частот для двух сценариев знакомства с Казанью',
                   'AX  /  для первого знакомства','AY  /  для гостя, уже знакомого с Казанью',ax,ay,s2_over,
                   [a for a in annotations if by_id[a[0]]['m_ax']],
                   [a for a in annotations if by_id[a[0]]['m_ay']]+[('gorky','Парк Горького',3,4)])
    label(s2,141,192,267,7,'Как место представлено в изученных источниках',12,INK,True)
    key(s2,141,202,GREEN,'Оба вида программ',63)
    key(s2,227,202,AMBER,'Официальные маршруты',76)
    key(s2,322,202,'#b3472d','Коммерческие экскурсии',80)
    key(s2,141,211,YELLOW,'Есть отзывы, в Т1 нет',73)
    key(s2,227,211,PINK,'В выборках Т1 и Т2 записи нет',105)
    label(s2,141,223,267,10,'Число участников, рекомендовавших место, показано размером или толщиной знака.\nКлассы 1, 2–4, 5–9, 10 и более. Охват Т1 — 33 официальных и 11 коммерческих программ.',8.9)
    label(s2,141,238,267,10,'Точечные знаки, оси и контуры относятся к именованным местам целиком.\nАбсолютные числа по двум сценариям и программам приведены в таблице.',8.8,GRAY)
    label(s2,141,253,267,15,'Кремль рекомендовали 35 участников для первого знакомства.\nДля повторного знакомства Горкинско-Ометьевский лес назвали 4 участника.\nЛес упомянут в 2 отзывах и не встретился в изученных программах Т1.',9.0)

    bb=object_layers('С3',c.TERMINOLOGY,'"m_bb"=1','"s3_class"',{'Есть Т1/Т2':AMBER,'Без записи Т1/Т2':YELLOW},
                     'bb',(1,4,9),selected_labels)
    avoid=object_layers('С3','Прямое избегание','"m_l4a"=1',None,{'Все':PINK},'l4a',(1,4,9),dash='dash')
    negative=object_layers('С3','Неудобство или отрицательная оценка','"m_l4e"=1',None,{'Все':'#7b4d84'},'l4e',(1,4,9),selected_labels)
    problem=object_layers('С3','Проверенные свидетельства Т4','"t4">0',None,{'Все':TEAL},
                          't4',(1,4,9),dash='dot',marker='diamond')
    s3=pair_layout('С3',c.TERMINOLOGY,
                   'Локальные неудобства, прямое избегание и проверенные свидетельства туристов о проблемах',
                   'Л3  /  названные участниками места','Л4 и Т4  /  неудобства, избегание и проблемы',
                   bb,avoid+problem+negative,avoid+problem+negative+bb,
                   [a for a in annotations if by_id[a[0]]['m_bb']],
                   [a for a in annotations if by_id[a[0]]['t4'] or by_id[a[0]]['m_l4e']]+[('koltso','ТРК «Кольцо»',3,2)])
    label(s3,141,191,267,7,'Свидетельства об одном месте учитываются раздельно',12,INK,True)
    key(s3,141,201,AMBER,'Л3 · есть Т1 или Т2',67)
    key(s3,218,201,YELLOW,'Л3 · в Т1 и Т2 записи нет',95)
    key(s3,141,210,PINK,'Л4 · избегание (штрих)',68)
    key(s3,218,210,'#7b4d84','Л4 · неудобство (сплошная)',90)
    key(s3,323,210,TEAL,'Т4 · проблема (пунктир)',80)
    label(s3,141,222,267,12,'Л3 и Л4 — число участников, Т4 — число уникальных отзывов с проверенными фрагментами.\nРазмер знака или толщина линии: 1, 2–4, 5–9, 10 и более. Линия и контур относятся к месту целиком.',8.8)
    label(s3,141,238,267,11,'Баумана — 37 участников Л3 и 4 участника с прямым избеганием.\nОдно указание на навязчивые экскурсии сохранилось без адресата в таблице Л4.',9.3)
    label(s3,141,254,267,14,'Для связи неудобства с туристами требуется прямое указание в ответе участника.\nБаумана в Т1 и Т2: 5 официальных маршрутов, 1 коммерческая экскурсия, 366 отзывов.\nДанные Т1 и Т2 по остальным местам С3 приведены в таблице.',8.8,GRAY)

    def bins(name,field,limits,colors,unknown='#e3e3e0'):
        layer=c.vec(c.GPKG,'spatial_cells')
        layer.setName(name)
        conditions=' '.join(f'WHEN "{field}" <= {v} THEN {i}' for i,v in enumerate(limits))
        expression=f'CASE WHEN "{field}" IS NULL THEN -1 {conditions} ELSE {len(limits)} END'
        cats=[QgsRendererCategory(-1,make_symbol('area','#d6dbd6',0.12,fill=unknown),'Нет расчёта')]
        for i,color in enumerate(colors):
            cats.append(QgsRendererCategory(i,make_symbol('area','#ffffff',0.10,fill=color),str(i)))
        layer.setRenderer(QgsCategorizedSymbolRenderer(expression,cats))
        return add(layer,'С4')

    context=[
        ('Территории ОКН · контуры из НСПД','Территории ОКН','area','#9a5319','solid',0.32),
        ('Зоны охраны ОКН · контуры из НСПД','Зоны охраны ОКН','area','#946b47','dash',0.40),
        ('Магистральные дороги','Крупные дороги','line','#a77670','solid',0.42),
        ('Железные дороги','Железные дороги','line','#783c50','dash',0.48),
        ('Пешеходные переходы','Отмеченные переходы','point',TEAL,'solid',0.74),
        ('Переходы и переезды через пути','Переходы через пути','point',TEAL,'solid',0.74),
    ]
    extras=[]
    for source_name,n,g,color,style,w in context:
        ll=next(l for l in bg_layers.values() if l.name()==source_name).clone()
        ll.setName(n+' · С4')
        ll.setRenderer(QgsSingleSymbolRenderer(make_symbol(g,color,w,style,marker='square')))
        extras.append(add(ll,'С4'))
    p1=bins('П1 · учтённые ОКН','n_okn',[0,2,6],['#f5eede','#f2d59a','#dbac59','#b26f30'])
    p2a=bins('П2а · ячеек в 10 минутах','reach_10',[0,5,10,15],['#e5eee9','#cbe1d2','#9dc9b3','#6ea98e','#418366'])
    p2b=bins('П2б · минут до наземной остановки','walk_stop_min',[3,5,10],['#71a998','#a3cbbd','#c7ddd6','#e6eeeb'])
    p3=bins('П3 · число категорий сервисов','n_categories',[0,1,2],['#f4ecef','#edccd7','#d99eb5','#ae6489'])
    s4outline=object_layers('С4','Места сопоставления','"s4"=1',None,{'Все':'#425750'},small=True)
    s4=header(project,'С4','Пространственные условия в местах сопоставления',
              'П1–П4 в ячейках 250 м, пересекающих места с подтверждёнными сведениями туристского и локального блоков')
    sub=extent_for(detail,detail.width(),145/95)
    for x,y,text,layers in [(12,51,'П1  /  культурно-исторические ресурсы',extras[:2]+[p1]),
                           (164,51,'П2а  /  10 минут по пешеходной сети',[p2a]),
                           (12,165,'П2б  /  пеший подход к остановке',[p2b]),
                           (164,165,'П3 + П4  /  сервисы, барьеры и переходы',[extras[4],extras[5],extras[3],extras[2],p3])]:
        label(s4,x,y,145,5.5,text,9.7,INK,True)
        frame(s4,x,y+8,145,95,layers+basemap,sub)
    label(s4,317,51,91,6,'Казань  /  рамка увеличения',9,INK,True)
    frame(s4,317,59,91,55,s4outline+basemap,city,sub,scale=5)
    count=stats_by['С4']['Нанесено объектов']
    label(s4,317,118,91,6,f'Места {count}  /  Ячейки {stats["cells"]}',11,GREEN,True)
    label(s4,317,127,91,6,'П1  /  объектов ОКН в ячейке',8.9,INK,True)
    legend_rows=[
        (135,['#f5eede','#f2d59a','#dbac59','#b26f30'],['0','1–2','3–6','7+']),
        (166,['#e5eee9','#cbe1d2','#9dc9b3','#6ea98e','#418366'],['0','1–5','6–10','11–15','16+']),
        (190,['#71a998','#a3cbbd','#c7ddd6','#e6eeeb'],['до 3','>3–5','>5–10','>10']),
        (219,['#f4ecef','#edccd7','#d99eb5','#ae6489'],['0','1','2','3']),
    ]
    for yy,colors,values in legend_rows:
        for i,(color,value) in enumerate(zip(colors,values)):
            xx=317+17*i
            rect(s4,xx,yy,15,3,color,fill=color,width=0.12)
            label(s4,xx,yy+3.8,15,4.5,value,7.5,GRAY,False,Qt.AlignHCenter)
    label(s4,317,145,91,11,'Контуры: территории ОКН — сплошная,\nзоны охраны — штриховая линия.',8.0,GRAY)
    label(s4,317,158,91,6,'П2а  /  других ячеек в пределах 10 мин',8.9,INK,True)
    label(s4,317,182,91,6,'П2б  /  минут до наземной остановки',8.9,INK,True)
    label(s4,317,201,91,10,'П2а и П2б: серый — нет расчёта.\nП2б измеряет пеший подход к посадке.',7.9,GRAY)
    label(s4,317,212,91,6,'П3  /  категорий сервисов в ячейке',8.9,INK,True)
    label(s4,317,230,91,6,'П4  /  отмеченные объекты сети',8.9,INK,True)
    key(s4,317,237,'#a77670','Крупная дорога',37)
    key(s4,361,237,'#783c50','Железная дорога',42)
    key(s4,317,244,TEAL,'Отмеченный переход',60)
    label(s4,317,253,91,17,'Значения относятся к ячейкам.\nМетро, туалеты, отдых и другие\nпоказатели приведены в таблице.',8,GRAY)
    footer(s4)

    charts={'С1':s1,'С2':s2,'С3':s3,'С4':s4}
    for code,layout in charts.items():
        assert project.layoutManager().addLayout(layout)
        pdf=QgsLayoutExporter.PdfExportSettings()
        pdf.forceVectorOutput=True
        pdf.dpi=240
        img=QgsLayoutExporter.ImageExportSettings()
        img.dpi=240
        export=QgsLayoutExporter(layout)
        for fmt,status in [('PDF',export.exportToPdf(str(c.OUT/'Карты'/f'{code}.pdf'),pdf)),
                           ('PNG',export.exportToImage(str(c.OUT/'Карты'/f'{code}.png'),img))]:
            assert status==QgsLayoutExporter.Success,(code,fmt,export.errorMessage())
        print(code,'exported',flush=True)
    for n in tree.findLayers():
        if n.layerId() in previous and n.layer() in basemap:
            n.setItemVisibilityChecked(True)
            for p in [n.parent(),n.parent().parent()]:
                if p and p is not tree:
                    p.setItemVisibilityChecked(True)
    top.setExpanded(True)
    project.viewSettings().setDefaultViewExtent(
        __import__('qgis.core',fromlist=['QgsReferencedRectangle']).QgsReferencedRectangle(detail,c.CRS))
    project.setTitle('Казань · НИР-3 · Этап 5 · Сопоставление')
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    assert project.write(str(c.OUT/'Казань_НИР3_С1–С4.qgz'))

if __name__=='__main__':
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    app=QgsApplication([],False)
    app.initQgis()
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name in ('arial.ttf','arialbd.ttf','ariali.ttf','arialbi.ttf'):
        assert QFontDatabase.addApplicationFont(str(fonts/name))>=0, name
    (c.OUT/'Карты').mkdir(exist_ok=True)
    map_series()
