import json,sqlite3
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
import t1_layout as style
from t2_build import GIS, MAPS, PROJECT, PACKAGE, WORK, EXACT, WIDE

TITLE='Пространственное распределение посещённых мест Казани по туристским отзывам'
SUBTITLE='Количество туристских отзывов с подтверждённым посещением городских объектов'
LEGEND='Количество отзывов с подтверждённым\nпосещением в гексагоне'
GREEN=['#F2F4BC','#D5EBA7','#8DCE88','#35A568','#086B43']
INK='#222924'
GREEN_INK='#27513b'
SOFT='#5e675f'
WIDE_COLOR='#527361'
RULE='#c8ceca'
OVERVIEW=(13,43,252,98)
DETAIL=(13,151,252,126)
EXTRA=(278,222,129,55)


def extent(x,y,h,frame):
    w=h*frame[2]/frame[3]
    return QgsRectangle(x-w/2,y-h/2,x+w/2,y+h/2)


def natural_breaks(distribution):
    size=len(distribution)
    groups=5
    cost={}
    for lo in range(size):
        for hi in range(lo+1,size+1):
            group=distribution[lo:hi]
            weights=sum(count for n,count in group)
            total=sum(n*count for n,count in group)
            cost[lo,hi]=sum(n*n*count for n,count in group)-total*total/weights
    best={(0,0):(0,[])}
    for k in range(1,groups+1):
        for hi in range(k,size+1):
            candidates=[(value+cost[lo,hi],stops+[hi]) for lo in range(k-1,hi)
                        if (k-1,lo) in best for value,stops in [best[k-1,lo]]]
            best[k,hi]=min(candidates)
    breaks=[distribution[idx-1][0] for idx in best[groups,size][1]]
    return list(zip([1]+[x+1 for x in breaks[:-1]],breaks))


def position(item,frame,e,n):
    return style.point_to_layout(item,QgsPointXY(e,n),*frame)


def guide(layout,item,frame,anchors,key,x,y,width,label,bold=False):
    a=anchors[key]
    px,py=position(item,frame,a.x(),a.y())
    if not item.extent().contains(a):
        return
    height=8.2 if '\n' in label else 5.1
    near=min(max(px,x+.6),x+width-.6)
    h=y+height/2
    style.line(layout,[(px,py),(near,h)],'#606762',.145)
    style.box(layout,px-.52,py-.52,1.04,1.04,'#ffffff','#465d4f',.17,ellipse=True)
    style.box(layout,x,y,width,height,'#ffffff')
    style.text(layout,x+1,y,width-1.5,height,label,8.5 if bold else 8.1,INK,bold)


def water_label(layout,item,frame,e,n,label,w):
    x,y=position(item,frame,e,n)
    style.text(layout,x-w/2,y-2.2,w,4.4,label,8,'#696d6a',False,Qt.AlignHCenter)


def choose_zoom(cells,isolated,required):
    candidates=[]
    active=[(count,bounds) for hex_id,count,bounds in cells if hex_id!=isolated]
    focus=QgsRectangle(next(bounds for hex_id,_,bounds in cells if hex_id==required))
    focus.grow(140)
    # Compare counts and coverage only in frames that show each intersecting hexagon in full.
    for y in range(6184100,6185451,50):
        for x in range(381800,383901,100):
            view=extent(x,y,6250,DETAIL)
            if not view.contains(focus) or any(view.intersects(bounds) and not view.contains(bounds) for _,bounds in active):
                continue
            inside=[count for count,bounds in active if view.contains(bounds)]
            candidates.append(((sum(inside),len(inside),-abs(y-6184850),-abs(x-382500)),view))
    return max(candidates,key=lambda p:p[0])[1]


def start_project():
    p=QgsProject.instance()
    assert p.read(str(PROJECT.resolve()))
    assert all(l.isValid() for l in p.mapLayers().values())
    for layout in list(p.layoutManager().layouts()):
        if layout.name().startswith(('02 · ','08 · ')):
            p.layoutManager().removeLayout(layout)
    root=p.layerTreeRoot()
    if prior:=root.findGroup('Т2 · Туристские отзывы, полный корпус'):
        ids=[node.layerId() for node in prior.findLayers()]
        p.removeMapLayers(ids)
        if prior.parent():
            root.removeChildNode(prior)
    group=root.insertGroup(0,'Т2 · Туристские отзывы, полный корпус')
    group.setExpanded(False)
    context=GIS/'osm_t1_context.gpkg'
    gp=PACKAGE.resolve()
    context=context.resolve()
    top=[]
    bottom=[]
    for target,kind,widths in [(top,'обзор',(.15,.058)),(bottom,'деталь',(.21,.10))]:
        target.extend([
            style.add_layer(p,group,context,'streets',f'Основные дороги · {kind}',"kind='arterial'",style.stroke('#bcbcbc',widths[0])),
            style.add_layer(p,group,context,'streets',f'Улицы · {kind}',"kind='street'",style.stroke('#dddddd',widths[1]))])
    streams=style.add_layer(p,group,context,'waterways','Реки и каналы',symbol=style.stroke('#cacaca',.14))
    water=style.add_layer(p,group,context,'water','Водоёмы',symbol=style.fill('#dddddd','#d5d5d5',.1))
    open_land=style.add_layer(p,group,context,'green','Парки и открытые участки',symbol=style.fill('#f1f1f1'))
    town=style.add_layer(p,group,gp,'kazan_boundary','Городская граница исследования',symbol=style.fill('#fdfdfd','#9d9d9d',.22))
    for target in [top,bottom]:
        target.extend([streams,water,open_land,town])
    line=style.add_layer(p,group,gp,'t2_wide_lines','Подтверждённые посещения · протяжённые места',symbol=style.stroke(WIDE_COLOR,.27,'dash'))
    outline=style.fill('transparent',WIDE_COLOR,.26)
    outline.symbolLayer(0).setStrokeStyle(Qt.DashLine)
    area=style.add_layer(p,group,gp,'t2_wide_areas','Подтверждённые посещения · территории',f"spatial_status='{WIDE}'",outline)
    summary=json.loads((WORK/'results.json').read_text(encoding='utf-8'))
    ranges=natural_breaks(summary['hist'])
    themes=[]
    for name,width in [('обзор',.028),('деталь',.10)]:
        layer=style.add_layer(p,group,gp,'t2_hex',f'Число уникальных отзывов · {name}','"reviews_n">0')
        rr=QgsRuleBasedRenderer.Rule(None)
        for (a,b),color in zip(ranges,GREEN):
            item=QgsRuleBasedRenderer.Rule(style.fill(color,'#f9faf9',width))
            item.setFilterExpression(f'"reviews_n" BETWEEN {a} AND {b}')
            item.setLabel(str(a) if a==b else f'{a}–{b}')
            rr.appendChild(item)
        layer.setRenderer(QgsRuleBasedRenderer(rr))
        themes.append(layer)
    style.add_layer(p,group,gp,'t2_hex','Аналитическая сетка · все 11 572 ячейки',symbol=style.fill('transparent','#dedfde',.07))
    style.add_layer(p,group,gp,'t2_points','Проверенные опорные точки объектов')
    style.add_layer(p,group,gp,'t2_compact_areas','Контуры объектов в одной ячейке')
    for table,label in [('t2_hex_members','Отзывы в ячейках'),('t2_publications','Аудит 570 отзывов'),('t2_confirmed_visits','Подтверждённые посещения'),
                        ('t2_places','Справочник мест'),('t2_unmapped','Свидетельства без точной ячейки'),('t2_audit','Журнал классификации')]:
        style.add_layer(p,group,gp,table,label)
    return p,summary,ranges,[themes[0],line,area]+top,[themes[1],line,area]+bottom


def layers_data(theme):
    cells=[(f['hex_id'],f['reviews_n'],f.geometry().boundingBox()) for f in theme.getFeatures()]
    c=sqlite3.connect(PACKAGE)
    places={k:(n,h) for k,n,h in c.execute('select place_id,reviews_n,hex_id from t2_places')}
    c.close()
    style.GPKG=PACKAGE.resolve()
    anchors=style.label_anchors()
    for table in ('t2_wide_areas','t2_wide_lines','t2_compact_areas'):
        for f in style.read_layer(PACKAGE.resolve(),table).getFeatures():
            g=f.geometry()
            if g.type()==Qgis.GeometryType.Polygon:
                v=g.pointOnSurface()
            else:
                v=g.interpolate(g.length()*.50)
            if not v.isEmpty():
                anchors[f['place_id']]=QgsPointXY(v.asPoint())
    return cells,places,anchors


def make_layout(p,summary,ranges,top,bottom,*,anchor_overrides=None,
                empty_note='Без заливки — 0 привязанных отзывов.',
                table_heading='Наиболее часто посещаемые по туристическим отзывам места',heading_size=11):
    a=QgsPrintLayout(p)
    a.initializeDefaults()
    a.setName('02 · '+TITLE)
    a.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
    style.box(a,0,0,420,297,'#ffffff')
    style.text(a,13,7,396,13,TITLE,23,INK,True)
    style.text(a,13,22,397,9,SUBTITLE,11.5,SOFT)
    style.line(a,[(13,36),(407,36)],RULE,.21)
    cells,places,anchors=layers_data(bottom[0])
    anchors.update(anchor_overrides or {})
    isolated=places['allreligions'][1]
    zoom=choose_zoom(cells,isolated,places['metro_amet'][1])
    city=style.map_item(a,*OVERVIEW,extent(380935,6181660,38900,OVERVIEW),top)
    detail=style.map_item(a,*DETAIL,zoom,bottom)
    west=style.map_item(a,*EXTRA,extent(373090,6185710,1440,EXTRA),bottom)
    fx,fy=position(city,OVERVIEW,zoom.xMinimum(),zoom.yMaximum())
    fr,fb=position(city,OVERVIEW,zoom.xMaximum(),zoom.yMinimum())
    style.line(a,[(fx,fy),(DETAIL[0],DETAIL[1])],'#858c86',.15)
    style.line(a,[(fr,fy),(DETAIL[0]+DETAIL[2],DETAIL[1])],'#858c86',.15)
    style.box(a,fx,fy,fr-fx,fb-fy,'transparent','#545e56',.23)
    guide(a,city,OVERVIEW,anchors,'allreligions',51,80,43,'Храм всех религий')
    style.scale(a,city,*OVERVIEW,5000)
    style.scale(a,detail,*DETAIL,1000)
    style.scale(a,west,*EXTRA,1000)
    # The urban plan uses the same grayscale base and thin leader lines as the first sheet.
    labels=[('kremlin',39,194,37,'Казанский кремль',True),('kulsharif',37,206,39,'Мечеть Кул-Шариф',True),
            ('chasha',65,173,37,'Центр семьи «Казан»',True),('farmers',138,190,45,'Дворец земледельцев',True),
            ('annunciation',47,187,42,'Благовещенский собор',False),('museum_rt',40,218,45,'Национальный музей РТ',False),
            ('bell_tower',133,217,53,'Богоявленская колокольня',True),('baumana',132,207,32,'Улица Баумана',False),
            ('kremlin_bank',155,180,47,'Кремлёвская набережная',False),('water_riviera',148,162,38,'Аквапарк «Ривьера»',False),
            ('gorky',158,203,43,'Парк им. Горького',False),('ekiyat',159,244,46,'Театр кукол «Экият»',False),
            ('ocean',44,260,42,'Казанский океанариум',False),('akbars',179,153,40,'«Ак Барс Арена»',False),
            ('kaban_bank',59,247,43,'Набережная Кабана',False),('metro_amet',199,262,39,'Метро «Аметьево»',False)]
    for key,x,y,w,label,strong in labels:
        guide(a,detail,DETAIL,anchors,key,x,y,w,label,strong)
    water_label(a,detail,DETAIL,382420,6186250,'Казанка',21)
    water_label(a,detail,DETAIL,382150,6182700,'Нижний Кабан',30)
    guide(a,west,EXTRA,anchors,'allreligions',348,244,49,'Храм всех религий',True)
    style.line(a,[(271.4,43),(271.4,277)],RULE,.15)
    style.text(a,278,42,125,6,'Публикации 2012–2026',10,SOFT,True)
    n=summary['spatial'][EXACT]
    style.text(a,278,50,123,12,f'{n} из {summary["corpus_n"]} отзывов',20,GREEN_INK,True)
    style.text(a,278,65,129,12,f'с посещениями, привязанными к {summary["active_hex_n"]} гексагонам.\nОдин отзыв учитывается в гексагоне один раз.',10,INK)
    style.line(a,[(278,84),(407,84)],RULE,.17)
    style.text(a,278,87,126,12,LEGEND,11,INK,True)
    for i,((lo,hi),color) in enumerate(zip(ranges,GREEN)):
        x=278+i*19
        style.box(a,x,105,9.8,4.5,color,'#a4b0a6',.12)
        style.text(a,x+1,111,17,5,str(lo) if lo==hi else f'{lo}–{hi}',9,INK)
    style.text(a,278,119,129,6,empty_note,9,SOFT)
    style.line(a,[(278,133),(289,133)],WIDE_COLOR,.30,'dash')
    style.text(a,292,127,114,12,'Ось или контур посещённого места.\nУчасток пребывания внутри места неизвестен.',9,INK)
    style.line(a,[(278,146),(407,146)],RULE,.17)
    style.text(a,278,150,129,8,table_heading,heading_size,INK,True)
    for i,(key,label) in enumerate([
        ('kremlin','Казанский кремль'),('baumana','Улица Баумана'),
        ('kulsharif','Мечеть Кул-Шариф'),('kremlin_bank','Кремлёвская набережная')]):
        y=162+i*8.6
        style.text(a,278,y,109,7,label,9.2,INK)
        style.text(a,389,y,18,7,str(places[key][0]),9.8,GREEN_INK,True,Qt.AlignRight)
    style.line(a,[(278,200),(407,200)],RULE,.17)
    style.text(a,278,204,129,6,f'Старое Аракчино · {places["allreligions"][0]} отзывов',11,INK,True)
    style.text(a,278,211,129,6,'Обособленная ячейка у Храма всех религий',9,SOFT)
    style.line(a,[(13,282),(407,282)],RULE,.20)
    style.text(a,13,284,394,5,'НИР-3   /   Сетка 250 м   /   Корпус iRecommend, Otzovik и Tourister   /   Подложка © OpenStreetMap contributors',8.55,SOFT)
    style.text(a,13,289,370,5,'Период указан по датам публикаций. Частота показывает число отзывов в корпусе.',8.55,SOFT)
    style.text(a,395,284.4,12,6,'Т2',9,INK,True,Qt.AlignRight)
    assert p.layoutManager().addLayout(a)
    in_view=[(hex_id,count) for hex_id,count,bounds in cells if zoom.contains(bounds)]
    info=dict(detail_bounds=[zoom.xMinimum(),zoom.yMinimum(),zoom.xMaximum(),zoom.yMaximum()],
        detail_positive_n=len(in_view),detail_pairs=sum(count for _,count in in_view),detail_hex_ids=[hex_id for hex_id,_ in in_view],
        class_intervals=ranges,city_extent=[city.extent().xMinimum(),city.extent().yMinimum(),city.extent().xMaximum(),city.extent().yMaximum()])
    (WORK/'layout_results.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    return a


def main():
    app=QgsApplication([],False)
    app.initQgis()
    p,summary,ranges,top,bottom=start_project()
    a=make_layout(p,summary,ranges,top,bottom)
    root=p.layerTreeRoot()
    canvas_order=bottom+[layer for layer in root.layerOrder() if layer not in bottom]
    root.setCustomLayerOrder(canvas_order)
    root.setHasCustomLayerOrder(True)
    for node in root.findLayers():
        node.setItemVisibilityChecked(node.layer() in bottom)
    view=next(item for item in a.items() if isinstance(item,QgsLayoutItemMap) and item.sizeWithUnits().height()==DETAIL[3])
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(view.extent(),style.CRS))
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    p.setFileName(str(PROJECT.resolve()))
    assert p.write()
    exporter=QgsLayoutExporter(a)
    pdf=QgsLayoutExporter.PdfExportSettings()
    pdf.dpi=300
    pdf.rasterizeWholeImage=True
    name='Т2_Посещённые_места_Казани'
    assert exporter.exportToPdf(str((MAPS/(name+'.pdf')).resolve()),pdf)==QgsLayoutExporter.Success,exporter.errorMessage()
    image=QgsLayoutExporter.ImageExportSettings()
    image.dpi=300
    image.generateWorldFile=False
    assert exporter.exportToImage(str((MAPS/(name+'.png')).resolve()),image)==QgsLayoutExporter.Success,exporter.errorMessage()
    print((WORK/'layout_results.json').read_text(encoding='utf-8'))


if __name__=='__main__':
    main()
