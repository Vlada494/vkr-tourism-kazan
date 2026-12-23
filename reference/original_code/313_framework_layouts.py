import json,shutil
from pathlib import Path
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor

import t1_layout as s
import t2_layout as t2
from framework_compute import ROOT,GIS,MAPS,WORK,INPUT,DATA,BASE,PROJECT,common

INK='#23302A'
MUTED='#58635E'
RULE='#CAD2CE'
PAPER='#FFFFFF'
CORE='#0B5D43'
SECOND='#75B993'
NODE='#153E38'
ROUTE='#AD6038'
WARM=['#FFF0AD','#F9C56A','#EC9257','#CE5360','#8F365A']
TITLE='Туристский каркас Казани: ядро, опорные узлы и связи'
SUBTITLE='Пространственная структура по данным туристских отзывов, официального и коммерческого предложения'
MAIN=(13,43,282,232)
CITY=(305,43,102,75)
EXPORTS=('Т1_Туристское_предложение','Т2_Посещённые_места_Казани','Т3_Туристский_каркас_Казани','Т3_Методика_и_устойчивость')


def txt(a,x,y,w,h,value,size=9.1,bold=False,color=INK,align=Qt.AlignLeft):
    return s.text(a,x,y,w,h,value,size,color,bold,align)


def line(a,points,color=RULE,width=.18,style='solid'):
    return s.line(a,points,color,width,style)


def box(a,x,y,w,h,color,outline='transparent',width=.12,ellipse=False):
    return s.box(a,x,y,w,h,color,outline,width,ellipse)


def add(p,group,name,label,symbol=None,subset=None,path=DATA):
    return s.add_layer(p,group,path.resolve(),name,label,subset,symbol)


def shared_base(p):
    root=p.layerTreeRoot()
    group=root.insertGroup(0,'Подложка Т1–Т3 · OpenStreetMap')
    group.setExpanded(False)
    roads_top=add(p,group,'streets','Основные дороги · обзор',s.stroke('#BFC5C3',.125),"kind='arterial'",BASE)
    roads=add(p,group,'streets','Основные дороги · фрагменты',s.stroke('#BFC5C3',.185),"kind='arterial'",BASE)
    street_top=add(p,group,'streets','Второстепенные улицы · обзор',s.stroke('#DADDDC',.051),"kind='street'",BASE)
    street=add(p,group,'streets','Второстепенные улицы · фрагменты',s.stroke('#DADDDC',.105),"kind='street'",BASE)
    foot=add(p,group,'streets','Пешеходные дорожки',s.stroke('#E1E4E2',.077),"kind='walk'",BASE)
    hydro=add(p,group,'waterways','Реки и каналы · оси',s.stroke('#CED9DB',.12),"kind IN ('river','canal')",BASE)
    water=add(p,group,'water','Вода · полные полигоны',s.fill('#DCE5E8'),path=BASE)
    land=add(p,group,'settlement','Жилые и промышленные кварталы',s.fill('#F0F1EF'),path=BASE)
    bld=add(p,group,'buildings','Застройка',s.fill('#E9EBE9'),path=BASE)
    nature=add(p,group,'green','Природные территории',s.fill('#F1F3F0'),path=BASE)
    border=add(p,group,'kazan_boundary','Граница Казани · только контур',s.fill('transparent','#A7ADAA',.22))
    return [border,roads_top,street_top,hydro,water,land,nature],[border,roads,street,foot,bld,hydro,water,land,nature]


def t1_layout(p,overview,detail):
    s.STAGE=WORK
    s.GPKG=DATA.resolve()
    s.OFF=WARM
    s.COM=WARM[:3]
    s.OFF_ACCENT=WARM[-1]
    s.COM_ACCENT='#A66B3C'
    group=p.layerTreeRoot().insertGroup(1,'Т1 · Проверенный снимок предложения')
    group.setExpanded(False)
    themes={}
    for name,field,palette in [('Официальное','official_n',WARM),('Коммерческое','commercial_n',WARM[:3])]:
        for tag,width in [('обзор',.022),('увеличение',.105)]:
            l=add(p,group,'hex_metrics',f'{name} предложение · {tag}',subset=f'"{field}">0')
            s.colors(l,field,palette,width)
            themes[name,tag]=l
    return s.make_layout(p,themes,overview,detail)


def t2_layout(p,overview,detail):
    group=p.layerTreeRoot().insertGroup(1,'Т2 · Проверенные частоты и география мест')
    group.setExpanded(False)
    t2.PACKAGE=DATA.resolve()
    t2.WORK=WORK
    summary=json.loads((INPUT/'Проверка_расчётов.json').read_text(encoding='utf-8'))
    ranges=t2.natural_breaks(summary['hist'])
    themes=[]
    for part,width in [('обзор',.028),('фрагмент',.10)]:
        theme=add(p,group,'t2_hex',f'Т2 · Подтверждённые отзывы, {part}',subset='"reviews_n">0')
        root=QgsRuleBasedRenderer.Rule(None)
        for (lo,hi),color in zip(ranges,t2.GREEN):
            rule=QgsRuleBasedRenderer.Rule(s.fill(color,'#FAFAF8',width))
            rule.setFilterExpression(f'"reviews_n" BETWEEN {lo} AND {hi}')
            rule.setLabel(str(lo) if lo==hi else f'{lo}–{hi}')
            root.appendChild(rule)
        theme.setRenderer(QgsRuleBasedRenderer(root))
        themes.append(theme)
    other_lines=add(p,group,'t2_wide_lines','Т2 · Протяжённые места',s.stroke(t2.WIDE_COLOR,.27,'dash'),"place_id<>'kremlin_bank'")
    promenade=add(p,group,'f3_t2_shore','Т2 · Охват Кремлёвской набережной',s.stroke(t2.WIDE_COLOR,.27,'dash'))
    sym=s.fill('transparent',t2.WIDE_COLOR,.26)
    sym.symbolLayer(0).setStrokeStyle(Qt.DashLine)
    polygons=add(p,group,'t2_wide_areas','Т2 · Посещённые территории',sym)
    common_layers=[other_lines,promenade,polygons]
    trail=next(promenade.getFeatures()).geometry()
    anchor=QgsPointXY(trail.interpolate(trail.length()*.42).asPoint())
    return t2.make_layout(p,summary,ranges,[themes[0]]+common_layers+overview,[themes[1]]+common_layers+detail,
        anchor_overrides={'kremlin_bank':anchor},empty_note='Нет точно локализованных свидетельств посещения в корпусе',
        table_heading='Места, посещение которых чаще всего описано в туристских отзывах',heading_size=10.05)


def sheet(p,name,title,subtitle):
    a=QgsPrintLayout(p)
    a.initializeDefaults()
    a.setName(name)
    a.pageCollection().pages()[0].setPageSize('A3',QgsLayoutItemPage.Landscape)
    box(a,0,0,420,297,PAPER)
    txt(a,13,7,394,15,title,25,True)
    txt(a,13,23,394,9,subtitle,11,False,MUTED)
    line(a,[(13,36),(407,36)])
    assert p.layoutManager().addLayout(a)
    return a


def footer(a,tag,line2):
    line(a,[(13,281),(407,281)])
    txt(a,13,282.7,385,6,'НИР-3  /  Сетка 250 м  /  Публикации 2012–2026  /  Предложение на 11.11.2026  /  Подложка © OpenStreetMap contributors',8.25,False,MUTED)
    txt(a,13,289,386,5,line2,8.2,False,MUTED)
    txt(a,393,284,14,7,tag,9.4,True,INK,Qt.AlignRight)


def caption(a,item,frame,point,x,y,w,value,*,emphasis=False,color=INK):
    anchor_x,anchor_y=s.point_to_layout(item,point,*frame)
    h=9 if '\n' in value else 5.9
    touch=min(max(anchor_x,x+.7),x+w-.7)
    line(a,[(anchor_x,anchor_y),(touch,y+h*.52)],color,.155)
    box(a,x,y,w,h,PAPER)
    txt(a,x+1.1,y,w-1.8,h,value,8.9 if emphasis else 8.45,emphasis,color)


def t3_symbols(p):
    group=p.layerTreeRoot().insertGroup(1,'Т3 · Туристский каркас, проверенная модель')
    group.setExpanded(True)
    core=add(p,group,'f3_clusters','Ядро',s.fill(CORE,'#FFFFFF',.19),"status='ядро'")
    other=add(p,group,'f3_clusters','Дополнительная концентрация',s.fill(SECOND,'#FFFFFF',.19),"status='дополнительная концентрация'")
    marker=QgsMarkerSymbol.createSimple({'name':'circle','color':NODE,'outline_color':'#FFFFFF','outline_width':'.36','size':'2.8'})
    nodes=add(p,group,'f3_nodes','Опорные туристские узлы',marker)
    route_symbol=s.stroke('#FFFFFF',1.10)
    route_ink=s.stroke(ROUTE,.58)
    route_symbol.appendSymbolLayer(route_ink.symbolLayer(0).clone())
    routes=add(p,group,'f3_routes','Документированное прохождение · ось',route_symbol)
    overview_nodes=add(p,group,'f3_nodes','Опорные узлы · обзор',QgsMarkerSymbol.createSimple({'name':'circle','color':NODE,
                            'outline_color':'#FFFFFF','outline_width':'.16','size':'1.45'}))
    add(p,group,'f3_archive_routes','Архивные опубликованные трассы',s.stroke('#AD657F',.42,'dash'))
    add(p,group,'f3_hex','Сетка и раздельные значения R, O и C',s.fill('transparent','#C9D0CC',.055))
    for table,title in [('f3_examples','Примеры классификации ячеек'),('f3_tests','Устойчивость ядра'),
                       ('f3_walk_edges','Смежность и барьеры'),('f3_node_audit','Узлы и кандидаты'),
                       ('f3_links','Реестр связей'),('f3_link_sources','Основания связей'),('f3_offer_order','Последовательности без трасс')]:
        add(p,group,table,title)
    return nodes,routes,core,other,overview_nodes


def t3_layout(p,summ,overview,detail,syms):
    nodes,routes,core,other,overview_nodes=syms
    a=sheet(p,'03 · '+TITLE,TITLE,SUBTITLE)
    anchors={f['node_id']:QgsPointXY(f.geometry().asMultiPoint()[0]) for f in nodes.getFeatures()}
    detached='allreligions'
    spatial=QgsRectangle(routes.extent())
    for k,pt in anchors.items():
        if k!=detached:
            spatial.combineExtentWith(QgsRectangle(pt,pt))
    spatial.grow(490)
    detail_layers=[nodes,routes,core,other]+detail
    m=s.map_item(a,*MAIN,spatial,detail_layers)
    i=s.map_item(a,*CITY,t2.extent(380935,6181660,38900,CITY),[overview_nodes,core,other]+overview)
    e=m.extent()
    x1,y1=t2.position(i,CITY,e.xMinimum(),e.yMaximum())
    x2,y2=t2.position(i,CITY,e.xMaximum(),e.yMinimum())
    line(a,[(x1,y1),(300,51),(295,43)],'#888F8A',.16)
    line(a,[(x1,y2),(300,86),(295,93)],'#888F8A',.16)
    box(a,x1,y1,x2-x1,y2-y1,'transparent','#48554F',.23)
    caption(a,i,CITY,anchors[detached],307,58,36,'Храм всех религий',emphasis=True)
    s.scale(a,i,*CITY,5000)
    s.scale(a,m,*MAIN,1000)
    offsets={
      'kremlin':(42,125,48,'Казанский Кремль'),
      'museum_rt':(22,148,82,'Национальный музей\nРеспублики Татарстан'),
      'farmers':(146,111,52,'Дворец земледельцев'),
      'bogorod':(152,142,63,'Казанский Богородицкий\nмонастырь'),
      'peterpaul':(47,170,64,'Петропавловский собор'),
      'epiphany':(154,185,59,'Богоявленский собор\nи колокольня'),
      'chasha':(60,64,47,'Центр семьи «Казан»'),
      'rivera':(198,56,48,'Комплекс «Ривьера»'),
      'gorky':(233,160,52,'Парк имени Горького'),
      'tatderevnya':(119,238,65,'Комплекс «Туган Авылым»'),
      'ekiyat':(212,218,56,'Театр кукол «Экият»'),
      'riverport':(90,250,36,'Речной порт'),
    }
    assert set(offsets)==set(anchors)-{detached}
    for k,(x,y,w,label) in offsets.items():
        caption(a,m,MAIN,anchors[k],x,y,w,label,emphasis=True)
    t2.water_label(a,m,MAIN,382481,6186488,'Казанка',22)
    t2.water_label(a,m,MAIN,382391,6182505,'Нижний Кабан',31)
    t2.water_label(a,i,CITY,371400,6177250,'Волга',17)
    route_labels=[(QgsPointXY(383797,6185942),229,111,49,'Мост Миллениум'),
                  (QgsPointXY(381988,6185825),154,99,61,'Кремлёвская набережная'),
                  (QgsPointXY(381806,6184530),89,190,32,'Улица Баумана')]
    for point,x,y,w,label in route_labels:
        caption(a,m,MAIN,point,x,y,w,label,color=ROUTE)
    y=122
    txt(a,305,y,101,7,'Выявленная структура',11.5,True)
    for dy,col,label in [(10,CORE,'Основное ядро · 4 ячейки'),(18,SECOND,'Дополнительная концентрация · 2 ячейки')]:
        box(a,305,y+dy+1.3,6.8,4.2,col)
        txt(a,315,y+dy,92,7,label,8.9)
    box(a,307,y+28,3.2,3.2,NODE,ellipse=True)
    txt(a,315,y+26,92,7,f'Опорные туристские узлы · {len(summ["nodes"])}',8.9)
    line(a,[(305,y+38),(312,y+38)],ROUTE,.62)
    txt(a,315,y+34,92,8,'Оси участков, пройденных по отзывам',8.9)
    line(a,[(305,169),(407,169)])
    txt(a,305,172,102,8,'Как определён туристский каркас',11.6,True)
    txt(a,305,182,102,7,'Отзывы + официальное и коммерческое предложение',8.7)
    txt(a,305,189,102,12,'↓  R — отзывы, O — официальные программы,\n    C — коммерческие программы',8.7)
    txt(a,305,200,102,14,'↓  Ядро · R ≥ 6, O ≥ 1 или C ≥ 1, минимум две\n    ячейки, смежные по пешеходной сети',8.8)
    txt(a,305,213,102,14,'↓  Отдельная группа · R ≥ 4. Узлы · ≥ 5 отзывов,\n    ≥ 2 без ведущей платформы, есть программа',8.8)
    txt(a,305,227,102,13,'↓  Три описанных участка\n    с определяемой осью',8.8)
    line(a,[(305,244),(407,244)])
    txt(a,305,247,102,15,'Ядро у Кремля и Национального музея\n80 уникальных отзывов, 9 официальных\nи 3 коммерческие программы',9.0,True,CORE)
    txt(a,305,263,102,11,'Накопленная модель. Для датированных\nпосещений 2024–2026 связное ядро не выявлено.',8.45,False,MUTED)
    footer(a,'Т3','Границы выявлены по источникам и выбранным порогам. Оси отражают описанные участки без восстановления индивидуальных треков.')
    return a,detail_layers,m.extent()


def method_layout(p,summ):
    a=sheet(p,'05 · Т3. Методика и устойчивость','Как выделен туристский каркас Казани',
            'Правила классификации, примеры ячеек и чувствительность границы ядра')
    cards=[('Источники','570 отзывов · 33 официальные\nи 11 коммерческих программ.\nОтдельно — описания перемещений.'),
           ('Единицы счёта','R — уникальные отзывы по ячейке.\nO и C — разные программы.\nКрупные места учитываются отдельно.'),
           ('Концентрации','Есть программа. R ≥ 6 или R ≥ 4.\nМинимум 2 ячейки, проверенная\nсмежность по пешеходной сети.'),
           ('Ядро и узлы','Ядро — группа с максимумом\nуникальных отзывов. Узел — ≥ 5,\n≥ 2 без ведущей платформы,\nесть предложение.'),
           ('Связи','Участки с подтверждённой осью.\nПоследовательности остановок и\nпереходы без трассы хранятся в реестре.')]
    for i,(head,body) in enumerate(cards):
        x=13+i*79.5
        box(a,x,42,75.2,35,'#EEF5F0','#D8E4DB')
        txt(a,x+3,44,69,7,head,10.3,True,CORE)
        txt(a,x+3,53,69.8,19,body,8.2)
        if i<4:
            txt(a,x+75.5,54,4,7,'›',10,True,CORE,Qt.AlignHCenter)
    txt(a,13,80,393,8,'Примеры классификации на исходной сетке',12,True)
    columns=[(13,87,'Место'),(100,50,'hex_id'),(150,10,'R'),(160,10,'O'),(170,10,'C'),(180,48,'Статус'),(228,179,'Основание')]
    box(a,13,90,394,7.5,'#DAE9DF')
    for x,w,label in columns:
        txt(a,x+1,90,w-1,7.5,label,8.7,True)
    for n,r in enumerate(summ['examples']):
        y=97.5+n*8.2
        if n%2==0:
            box(a,13,y,394,8.2,'#F4F7F4')
        status=r['concentration'] if r['concentration']!='вне выделенных территориальных концентраций' else r['data_class']
        status={'дополнительная концентрация':'Доп. концентрация','ядро':'Ядро'}.get(status,status)
        for (x,w,_),value in zip(columns,(r['name'],r['hex_id'],r['R'],r['O'],r['C'],status,r['reason'])):
            txt(a,x+1,y,w-1.8,8.1,str(value),8.10 if w<60 else 8.35)
    y=209
    line(a,[(13,y),(407,y)])
    txt(a,13,y+2,191,8,'Чувствительность границы ядра',11.5,True)
    tests=[r for r in summ['sens'] if r['scenario']=='полный корпус' and r['offer_filter']=='любое' and r['r_min'] in (2,4,5,6,8,10,13)]
    for i,r in enumerate(tests):
        x=13+i*28
        selected=r['r_min'] in (6,8,10)
        box(a,x,y+13,25,14,'#E7F2E9' if selected else '#F2F3F2')
        txt(a,x,y+13,25,6,f'R ≥ {r["r_min"]}',8.4,True,INK,Qt.AlignHCenter)
        txt(a,x,y+19,25,7,f'{r["primary_hex"]} яч.',9.2,True,CORE,Qt.AlignHCenter)
    txt(a,13,y+30,195,12,'При минимальном R от 6 до 10 выделяются те же четыре ячейки.\nНа порогах 2–5 ядро шире, южная группа сохраняет две ячейки.',8.7)
    line(a,[(211,y+4),(211,y+62)])
    txt(a,217,y+2,190,8,'Источники и ограничения',11.5,True)
    txt(a,217,y+13,190,13,'При R ≥ 6 после исключения iRecommend остаются 2 ячейки ядра,\nбез Otzovik — 3, без Tourister — 4. При пороге 4 для первых двух — 4.',8.75)
    txt(a,217,y+28,190,13,'Официальный слой поддерживает все 4 ячейки, коммерческий — 3.\nБез учёта ближайших наружных подходов состав ядра сохраняется.',8.75)
    txt(a,217,y+43,190,13,'Датированы 12 отзывов с точной привязкой в 2024–2026.\nПри R ≥ 2 и наличии программы связной группы не выявлено.',8.75)
    txt(a,13,y+45,195,16,'Пешеходная проверка подтвердила переход по 26 из 28 общих сторон\nмежду ячейками с R > 0. Вода и закрытый доступ учитывались по OSM.',8.65,False,MUTED)
    footer(a,'Т3','Подтверждающие записи по объектам, ячейкам и связям доступны в GeoPackage и таблицах комплекта.')
    return a


def main():
    app=QgsApplication([],False)
    app.initQgis()
    p=QgsProject.instance()
    shutil.copyfile(next((INPUT/'01_QGIS').glob('*.qgz')),PROJECT)
    assert p.read(str(PROJECT.resolve()))
    assert all(layer.isValid() for layer in p.mapLayers().values())
    for layout in list(p.layoutManager().layouts()):
        if layout.name().startswith(('01 · ','02 · ','03 · ','05 · ','06 · ','08 · ')):
            p.layoutManager().removeLayout(layout)
    s.BACKGROUND='#FAFAF8'
    overview,detail=shared_base(p)
    syms=t3_symbols(p)
    summ=json.loads((WORK/'summary.json').read_text(encoding='utf-8'))
    first=t1_layout(p,overview,detail)
    second=t2_layout(p,overview,detail)
    third,canvas,extent=t3_layout(p,summ,overview,detail,syms)
    fourth=method_layout(p,summ)
    root=p.layerTreeRoot()
    root.setCustomLayerOrder(canvas+[l for l in root.layerOrder() if l not in canvas])
    root.setHasCustomLayerOrder(True)
    for node in root.findLayers():
        node.setItemVisibilityChecked(node.layer() in canvas)
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,s.CRS))
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    assert p.write()
    index={}
    for layout,name in zip((first,second,third,fourth),EXPORTS):
        exporter=QgsLayoutExporter(layout)
        options=QgsLayoutExporter.PdfExportSettings()
        options.dpi=300
        options.rasterizeWholeImage=True
        result=exporter.exportToPdf(str((MAPS/(name+'.pdf')).resolve()),options)
        assert result==QgsLayoutExporter.Success,exporter.errorMessage()
        index[name]={'layout':layout.name(),'map_extents':[[item.extent().xMinimum(),item.extent().yMinimum(),
            item.extent().xMaximum(),item.extent().yMaximum()] for item in layout.items() if isinstance(item,QgsLayoutItemMap)]}
        print(name,index[name]['map_extents'],flush=True)
    (WORK/'layout_index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
