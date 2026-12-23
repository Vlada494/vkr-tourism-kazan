"""Style the K1 GeoPackage and produce portable QGIS layouts and static maps."""
from pathlib import Path
import os
import sys
from osgeo import gdal

from qgis.core import (
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem,
    QgsFillSymbol, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap,
    QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize, QgsLineSymbol, QgsMarkerSymbol,
    QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsRectangle, QgsRendererCategory,
    QgsSingleSymbolRenderer, QgsTextBufferSettings, QgsTextFormat, QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase

OUT=Path(sys.argv[1]).resolve()
DB=OUT/'Казань_К1.gpkg'
CRS=QgsCoordinateReferenceSystem('EPSG:32639')
COLORS={'A':'#06786e','B':'#bc6607','C':'#6240a2','D':'#21679a','E':'#9aa3a4'}
KEYS={'A':'Пересечение туристских и локальных практик',
      'B':'Локальная значимость, слабая туристская представленность',
      'C':'Выраженная туристская представленность, мало локальных свидетельств',
      'D':'Локальное использование, записей в Т1 и Т2 нет',
      'E':'Данных для типа недостаточно'}
INK='#1b2832'
SUB='#4d5c66'
BORDER='#c0c9cb'
FONT='Arial'


def symbol(geom,color,width=0.22,fill=None,dashed=False,marker='circle'):
    if geom=='point':
        return QgsMarkerSymbol.createSimple({'name':marker,'color':color,'outline_color':'white',
                                             'outline_width':'0.16','size':str(width)})
    if geom=='line':
        return QgsLineSymbol.createSimple({'line_color':color,'line_width':str(width),'capstyle':'round',
                                           'joinstyle':'round','line_style':'dash' if dashed else 'solid'})
    return QgsFillSymbol.createSimple({'color':fill or 'transparent','outline_color':color,
                                       'outline_style':'dash' if dashed else 'solid','outline_width':str(width),
                                       'style':'solid' if fill else 'no'})


def label(layout,x,y,w,h,content,size=10,color=INK,bold=False,align=None):
    i=QgsLayoutItemLabel(layout)
    i.setText(content)
    i.setMargin(0)
    f=QFont(FONT)
    f.setPointSizeF(size)
    f.setBold(bold)
    i.setFont(f)
    i.setFontColor(QColor(color))
    if align is not None:
        i.setHAlign(align)
    layout.addLayoutItem(i)
    i.attemptMove(QgsLayoutPoint(x,y))
    i.attemptResize(QgsLayoutSize(w,h))


def shape(layout,x,y,w,h,color,fill=None,ellipse=False):
    i=QgsLayoutItemShape(layout)
    i.setShapeType(QgsLayoutItemShape.Ellipse if ellipse else QgsLayoutItemShape.Rectangle)
    i.setSymbol(symbol('area',color,0.24,fill))
    layout.addLayoutItem(i)
    i.attemptMove(QgsLayoutPoint(x,y))
    i.attemptResize(QgsLayoutSize(w,h))


def labels(layer, places):
    settings=QgsPalLayerSettings()
    settings.fieldName='CASE '+ ' '.join(f'WHEN "id" = \'{k}\' THEN \'{v}\'' for k,v in places.items())+' END'
    settings.isExpression=True
    settings.dist=1.0
    if layer.geometryType()==Qgis.GeometryType.Line:
        settings.placement=Qgis.LabelPlacement.Horizontal
    font=QgsTextFormat()
    font.setFont(QFont(FONT))
    font.setSize(7.5)
    font.setColor(QColor(INK))
    buffer=QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(0.8)
    buffer.setColor(QColor('white'))
    font.setBuffer(buffer)
    settings.setFormat(font)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def centered(box,minimum,ratio,pad):
    width=max(minimum,box.width()+pad,(box.height()+pad)*ratio)
    c=box.center()
    return QgsRectangle(c.x()-width/2,c.y()-width/ratio/2,c.x()+width/2,c.y()+width/ratio/2)


def panel(layout,x,y,w,h,extent,layers,km,locator=None):
    m=QgsLayoutItemMap(layout)
    layout.addLayoutItem(m)
    m.attemptMove(QgsLayoutPoint(x,y))
    m.attemptResize(QgsLayoutSize(w,h))
    m.setCrs(CRS)
    m.setBackgroundColor(QColor('#fafbf9'))
    m.setFrameEnabled(True)
    m.setFrameStrokeColor(QColor(BORDER))
    m.setLayers(layers)
    m.setKeepLayerSet(True)
    m.setKeepLayerStyles(True)
    m.zoomToExtent(extent)
    ex=m.extent()
    if locator:
        lx=x+w*(locator.xMinimum()-ex.xMinimum())/ex.width()
        ly=y+h*(ex.yMaximum()-locator.yMaximum())/ex.height()
        shape(layout,lx,ly,w*locator.width()/ex.width(),h*locator.height()/ex.height(),INK)
    length=km*1000*w/ex.width()
    shape(layout,x+3,y+h-11,length+6,8,'#ffffff','#ffffff')
    label(layout,x+5,y+h-10,length+2,4.5,f'{km} км',7.5)
    shape(layout,x+5,y+h-5,length,0.2,INK,INK)
    shape(layout,x+w-10,y+2,8,11,'#ffffff','#ffffff')
    label(layout,x+w-10,y+2,8,10,'С\n↑',8.5,INK,True,Qt.AlignHCenter)


def sheet(project,code,title,subtitle,object_map):
    layout=QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(f'{code} · {title}')
    layout.pageCollection().page(0).setPageSize('A3',layout.pageCollection().page(0).Landscape)
    label(layout,12,9,360,8,'НИР-3   /   ЭТАП К1   /   КАЗАНЬ',10,'#06786e',True)
    label(layout,365,9,43,8,code,12,'#06786e',True,Qt.AlignRight)
    label(layout,12,19,396,14,title,22,INK,True)
    label(layout,12,36,396,7,subtitle,10,SUB)
    shape(layout,12,47,396,0.18,BORDER,BORDER)
    label(layout,12,51,227,7,'Казань',11,INK,True)
    label(layout,248,51,160,7,'Центральная часть',11,INK,True)
    label(layout,248,166,160,8,'Тип территории',11,INK,True)
    for n,(key,title) in enumerate(KEYS.items()):
        y=178+n*11
        shape(layout,249,y,4.2,4.2,COLORS[key],COLORS[key],ellipse=object_map)
        label(layout,256,y-1,151,7,f'{key}  {title}',9.1,INK)
    note=('Цвет относится к именованному объекту. Точки, оси и контуры читаются на уровне объекта.\n'
          'Районы целиком и водоёмы сохранены в проекте в отдельном слое контекста.' if object_map else
          'Цвет ячейки определяют только привязанные точки. Белый фон показывает ячейки\n'
          'без точечных свидетельств. Для линий и территорий см. К1.1.')
    label(layout,248,234,160,20,note,8.8,SUB)
    shape(layout,12,263,396,0.18,BORDER,BORDER)
    label(layout,12,268,396,6,'Сетка 250 м   /   EPSG:32639   /   Подложка © OpenStreetMap contributors',8.8,SUB)
    label(layout,12,279,396,6,'Источники Т1–Т4, Л1–Л4 и П1–П4. Правила классификации и проверка чувствительности приведены в отчёте К1.',8.8,SUB)
    return layout


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name in ('arial.ttf','arialbd.ttf'):
        assert QFontDatabase.addApplicationFont(str(fonts/name))>=0, name
    project=QgsProject.instance()
    project.setCrs(CRS)
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    tree=project.layerTreeRoot()
    out_maps=OUT/'Карты'
    out_maps.mkdir(exist_ok=True)

    def add(table,name,group,styling=None,query=None,visible=True):
        l=QgsVectorLayer(f'{DB}|layername={table}',name,'ogr')
        assert l.isValid(), name
        if query:
            assert l.setSubsetString(query)
        if styling:
            l.setRenderer(QgsSingleSymbolRenderer(styling))
        project.addMapLayer(l,False)
        node=group.addLayer(l)
        node.setItemVisibilityChecked(visible)
        node.setExpanded(False)
        return l

    types=tree.addGroup('К1.1 · Объектные типы')
    cells=tree.addGroup('К1.2 · Типы гексагонов')
    supplement=tree.addGroup('Пространственные условия и материалы Т3')
    tables=tree.addGroup('Матрица и связи по ID')
    background=tree.addGroup('Подложка')
    active=[]
    for suffix,caption in [('point','Точки'),('line','Улицы и набережные'),('area','Парки, комплексы и другие территории')]:
        l=add('k1_'+suffix,caption,types,query='"scope" IS NULL OR "scope" = \'\'')
        categories=[]
        for k,color in COLORS.items():
            fill=None
            if suffix=='area':
                tint=QColor(color)
                fill=f'{tint.red()},{tint.green()},{tint.blue()},{16 if k=="E" else 57}'
            width={'point':1.7 if k=='E' else 2.5,'line':0.17 if k=='E' else 0.66,'area':0.16 if k=='E' else 0.44}[suffix]
            categories.append(QgsRendererCategory(k,symbol(suffix,color,width,fill,marker='diamond' if k=='D' else 'circle'),k+' · '+KEYS[k]))
        l.setRenderer(QgsCategorizedSymbolRenderer('type',categories))
        labels(l,{'gorkomet':'Горкинско-Ометьевский лес','german_switzerland':'Русско-Немецкая Швейцария',
                  'uritsky':'Парк им. Урицкого','moscow_market':'Московский рынок','metro_dubrav':'«Дубравная»',
                  'blacklake':'Чёрное озеро','kremlin':'Кремль','lyadsky':'Лядской сад','baumana':'ул. Баумана',
                  'kaban_bank':'Набережная Кабана','chasha':'Чаша','L1_c0e770de78f0':'ул. Муштари'})
        active.append(l)
    add('k1_area','Районы и водоёмы целиком',types,symbol('area','#657586',0.36,dashed=True),
        query='"scope" IS NOT NULL AND "scope" <> \'\'',visible=False)
    c=add('k1_hex','Ячейки с точечными свидетельствами',cells,query='"point_n" > 0',visible=False)
    c.setRenderer(QgsCategorizedSymbolRenderer('type',[
        QgsRendererCategory(k,symbol('area','white',0.16,color),k+' · '+KEYS[k]) for k,color in COLORS.items()]))
    add('k1_hex','Полная сетка и показатели П1–П4',cells,symbol('area','#a7b1b6',0.14),visible=False)
    for table,name,kind,color in [
        ('heritage_okn','Объекты культурного наследия','point','#a34557'),
        ('heritage_forming','Градоформирующие объекты','point','#517284'),
        ('heritage_cultural_sites','Культурные учреждения','point','#8a4b8a'),
        ('heritage_historic_settlement','Историческое поселение','area','#b56646'),
        ('heritage_okn_territories','Территории ОКН','area','#b56646'),
        ('heritage_protection_zones','Известные зоны охраны','area','#83535e'),
        ('barrier_lines','Линейные барьеры и переходы П4','line','#556b83'),
        ('barrier_points','Точки прохода и препятствий П4','point','#556b83'),
        ('t3_clusters','Т3 · ядро и концентрации, исходный снимок','area','#9f427d'),
        ('t3_nodes','Т3 · показанные узлы, исходный снимок','point','#9f427d'),
        ('t3_routes','Т3 · участки пути из отзывов','line','#9f427d'),
    ]:
        add(table,name,supplement,symbol(kind,color,2.1 if kind=='point' else 0.40),visible=False)
    for table,name in [('k1_registry','Реестр объектов'),('k1_object_hex','Объекты и ячейки'),
                       ('k1_resources','Именованные ресурсы и охранные контуры')]:
        add(table,name,tables,visible=False)
    streets=add('streets','Улицы',background,symbol('line','#d9deda',0.19))
    rails=add('railways','Железные дороги',background,symbol('line','#afb9be',0.18,dashed=True))
    city=add('city','Граница Казани',background,symbol('area','#8c9a9c',0.24,dashed=True))
    water=add('water','Водоёмы',background,symbol('area','#c7dae2',0.1,'#dce9ee'))
    base=[city,rails,streets,water]
    main_box=centered(city.extent(),0,227/193,2200)
    g=QgsRectangle()
    g.setMinimal()
    for l in active:
        for f in l.getFeatures():
            if f['id'] in {'baumana','kremlin','kremlin_bank','chasha','kaban_bank','lyadsky'}:
                g.combineExtentWith(f.geometry().boundingBox())
    center_box=centered(g,5750,160/102,1000)
    for code,title,subtitle,layers,is_obj in [
        ('К1.1','Типы объектов и территорий','Классификация по официальным маршрутам, коммерческим экскурсиям, отзывам и ответам жителей.',active,True),
        ('К1.2','Типы ячеек по точечным свидетельствам','Один отзыв, маршрут, экскурсия или участник учитывается в пределах ячейки один раз по показателю.',[c],False),
    ]:
        layout=sheet(project,code,title,subtitle,is_obj)
        panel(layout,12,62,227,192,main_box,layers+base,5,center_box)
        panel(layout,248,62,160,102,center_box,layers+base,1)
        project.layoutManager().addLayout(layout)
        settings=QgsLayoutExporter.ImageExportSettings()
        settings.dpi=180
        assert QgsLayoutExporter(layout).exportToImage(str(out_maps/f'{code}.png'),settings)==QgsLayoutExporter.Success
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(center_box,CRS))
    project.setFileName(str(OUT/'Казань_НИР-3_К1.qgz'))
    assert project.write()
    project.clear()


if __name__=='__main__':
    from qgis.core import QgsReferencedRectangle
    main()
