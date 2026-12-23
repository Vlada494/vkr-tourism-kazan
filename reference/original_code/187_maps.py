"""Publish the combined map with distinct, non-overlapping color parts."""
import json
import os
from pathlib import Path
import sys

from osgeo import gdal
from qgis.core import (
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsLayoutExporter, QgsLayoutItemPolygon,
    QgsPrintLayout, QgsProject, QgsReferencedRectangle, QgsRendererCategory,
    QgsSingleSymbolRenderer, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QPointF,Qt
from qgis.PyQt.QtGui import QColor,QFontDatabase,QPolygonF
from shapely.geometry import Polygon,box

OUT,ORIGINAL,WORK=(Path(p).resolve() for p in sys.argv[1:4])
sys.dont_write_bytecode=True
sys.path.insert(0,str(ORIGINAL/'Код'))
from maps_k1 import CRS, INK, SUB, BORDER, centered, label, labels, panel, shape, symbol

DB=OUT/'Казань_К1_Пункт6.gpkg'
COLORS={'6.1':'#6240a2','6.2':'#bf7209','6.3':'#08786b','6.4':'#a62659','6.5':'#246c9b'}
NAMES={
    '6.1':'Зоны туристского влияния','6.2':'Зоны потенциала','6.3':'Зоны локальной ценности',
    '6.4':'Зоны конфликтов','6.5':'Зоны ограничений',
}


def rgba(color,opacity):
    c=QColor(color)
    return f'{c.red()},{c.green()},{c.blue()},{opacity}'


def glyph(layout,x,y,codes,small=False):
    width=7 if small else 11
    height=4.8 if small else 6.4
    poly=Polygon([(width*.25,0),(width*.75,0),(width,height*.5),(width*.75,height),
                  (width*.25,height),(0,height*.5)])
    xs=[0]
    for i in range(1,len(codes)):
        lo,hi=0,width
        for _ in range(24):
            mid=(lo+hi)/2
            if poly.intersection(box(0,-1,mid,height+1)).area<poly.area*i/len(codes):
                lo=mid
            else:
                hi=mid
        xs.append((lo+hi)/2)
    xs.append(width)
    for k,a,b in zip(codes,xs,xs[1:]):
        part=poly.intersection(box(a,-1,b,height+1))
        item=QgsLayoutItemPolygon(QPolygonF([QPointF(px,py) for px,py in list(part.exterior.coords)[:-1]]),layout)
        color=COLORS.get(k,'#a5adaa')
        item.setSymbol(symbol('area',rgba(color,190),0.21,rgba(color,91 if k else 44)))
        layout.addLayoutItem(item)
        from qgis.core import QgsLayoutPoint
        item.attemptMove(QgsLayoutPoint(x+a,y))


def number(x,decimals=0):
    return f'{float(x):,.{decimals}f}'.replace(',',' ').replace('.',',')


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for fn in ('arial.ttf','arialbd.ttf'):
        assert QFontDatabase.addApplicationFont(str(fonts/fn))>=0
    project=QgsProject.instance()
    project.setCrs(CRS)
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    root=project.layerTreeRoot()
    types=root.addGroup('К1.5 · Пять типов пункта 6')
    supports=root.addGroup('Проверяемые исходные геометрии')
    t3=root.addGroup('Т3 · после согласования с исправленным Т2')
    reports=root.addGroup('Таблицы оснований')
    bg=root.addGroup('Локальная картографическая подложка')
    maps=OUT/'Карты'
    styles=OUT/'Стили'
    maps.mkdir(exist_ok=True)
    styles.mkdir(exist_ok=True)
    meta=json.loads((WORK/'analysis.json').read_text(encoding='utf-8'))
    summary={r['code']:r for r in meta['counts']}

    def add(table,name,group,style=None,query=None,visible=True):
        l=QgsVectorLayer(f'{DB}|layername={table}',name,'ogr')
        assert l.isValid(),(table,name)
        if query:
            assert l.setSubsetString(query)
        if style:
            l.setRenderer(QgsSingleSymbolRenderer(style))
        project.addMapLayer(l,False)
        node=group.addLayer(l)
        node.setItemVisibilityChecked(visible)
        node.setExpanded(False)
        return l

    graphics=add('type_graphics','Цветные части гексагонов · 35% заливки',types)
    graphics.setRenderer(QgsCategorizedSymbolRenderer('code',[
        QgsRendererCategory(code,symbol('area',rgba(color,205),.15,rgba(color,89)),f'{code}. {NAMES[code]}')
        for code,color in COLORS.items()]))
    neutral=add('hex_250_types','Ячейки без подтверждённого типа',types,
                symbol('area','#c0c9c5',.055,rgba('#e5e9e5',33)),query='"combination" = \'\' OR "combination" IS NULL')
    analytical=add('hex_250_types','Исходная сетка · признаки z1–z5, достаточность и П1–П4',types,
                   symbol('area','#a9b8b8',.12),visible=False)
    for l,name in [(graphics,'Пять_типов'),(neutral,'Ячейки_без_типа'),(analytical,'Аналитическая_сетка')]:
        _,ok=l.saveNamedStyle(str(styles/f'{name}.qml'))
        assert ok,name

    for table,name,kind,color in [
        ('k1_point','Именованные точки К1','point','#35735f'),
        ('k1_line','Оси объектов К1','line','#35735f'),
        ('k1_area','Контуры объектов К1','area','#35735f'),
        ('heritage_okn','Объекты культурного наследия П1','point','#a62659'),
        ('heritage_cultural_sites','Культурные площадки П1','point','#6240a2'),
        ('heritage_okn_territories','Территории ОКН с документами','area','#a62659'),
        ('heritage_protection_zones','Контуры зон охраны с документами','area','#a62659'),
        ('heritage_historic_settlement','Граница исторического поселения','area','#bc6607'),
        ('barrier_lines','Линии барьеров П4','line','#246c9b'),
        ('barrier_points','Точки барьеров П4','point','#246c9b'),
        ('barrier_water','Водные поверхности П4','area','#246c9b'),
    ]:
        add(table,name,supports,symbol(kind,color,2 if kind=='point' else .27),visible=False)
    add('t3_current_groups','Ядро и дополнительные концентрации',t3,symbol('area','#6240a2',.48),visible=False)
    add('t3_current_nodes','Опорные узлы Т3',t3,symbol('point','#6240a2',2.3),visible=False)
    add('t3_routes','Документированные коридоры V01–V03',t3,symbol('line','#6240a2',.48),visible=False)
    for name,title in [('classification_evidence','Основания присвоений по hex_id'),
                       ('legal_regimes','Документированные правовые режимы'),
                       ('potential_cases','Проверенные случаи потенциала'),
                       ('conflict_cases','Конфликт и пространственно неопределённые эпизоды')]:
        add(name,title,reports,visible=False)
    boundary=add('city','Административная граница',bg,symbol('area','#5a6b6d',.2,dashed=True))
    streets=add('streets','Улицы',bg,symbol('line','#aeb8b5',.18))
    rail=add('railways','Железные дороги',bg,symbol('line','#9ca7ac',.20,dashed=True))
    buildings=add('buildings','Здания OSM',bg,symbol('area',rgba('#a7aca4',50),.045,rgba('#c2c9bd',162)))
    water=add('water','Водоёмы',bg,symbol('area','#c3d7e0',.13,'#dceaf0'))
    landmarks=add('k1_point','Ориентиры центра',supports,symbol('point','#536560',1.5),visible=False,
                 query='"id" IN (\'kulsharif\',\'museum_rt\',\'metro_tukay\',\'smena\',\'mardzhani\')')
    labels(landmarks,{'kulsharif':'Кул-Шариф','museum_rt':'Национальный музей','metro_tukay':'пл. Тукая',
                      'smena':'ЦСК «Смена»','mardzhani':'Аль-Марджани'})
    area_labels=add('k1_area','Подписи выбранных территорий',supports,symbol('area','transparent',0),visible=False,
                    query='"id" IN (\'chasha\',\'lyadsky\')')
    labels(area_labels,{'chasha':'Чаша','lyadsky':'Лядской сад'})

    layout=QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName('К1.5 · Пять типов зон по пункту 6')
    layout.pageCollection().page(0).setPageSize('A3',layout.pageCollection().page(0).Landscape)
    label(layout,12,9,354,8,'НИР-3   /   ЭТАП К1   /   КАЗАНЬ',10,'#087c70',True)
    label(layout,365,9,43,8,'К1.5',12,'#087c70',True,Qt.AlignRight)
    label(layout,12,19,396,14,'Пять типов зон по пункту 6',22,INK,True)
    label(layout,12,37,396,7,'Пять независимых проверок для каждой ячейки. В одной ячейке могут сочетаться несколько типов.',10,SUB)
    shape(layout,12,47,396,.18,BORDER,BORDER)
    label(layout,12,51,229,7,'Казань',11,INK,True)
    label(layout,251,51,157,7,'Центральная часть',11,INK,True)
    city_box=centered(boundary.extent(),0,229/192,2100)
    from qgis.core import QgsRectangle
    detail_box=QgsRectangle()
    detail_box.setMinimal()
    for v in (landmarks,area_labels):
        detail_box.combineExtentWith(v.extent())
    detail_box=centered(detail_box,5900,157/105,850)
    base=[boundary,graphics,neutral,rail,streets,buildings,water]
    panel(layout,12,61,229,192,city_box,base,5,detail_box)
    panel(layout,251,61,157,105,detail_box,[landmarks,area_labels]+base,1)
    label(layout,251,169,157,7,'Типы и количество ячеек',11,INK,True)
    for i,(k,title) in enumerate(NAMES.items()):
        y=179+i*8.3
        glyph(layout,251,y,[k],True)
        label(layout,261,y-.65,123,6,f'{k}. {title}',9,INK)
        label(layout,383,y-.65,24,6,number(summary[k]['count']),9,INK,True,Qt.AlignRight)
    glyph(layout,251,220.8,[''],True)
    label(layout,261,220.1,146,6,'Нет подтверждённого типа',8.8,SUB)
    glyph(layout,251,230,['6.1','6.3','6.5'])
    label(layout,265,229.8,49,6,'6.1 + 6.3 + 6.5',8.5,INK,True)
    glyph(layout,318,230,['6.1','6.3','6.4','6.5'])
    label(layout,332,229.8,76,6,'6.1 + 6.3 + 6.4 + 6.5',8.5,INK,True)
    label(layout,251,240,157,16,'Цветные части показывают сочетание типов. Их положение\nи размер внутри ячейки условны.',8.7,SUB)
    shape(layout,12,263,396,.18,BORDER,BORDER)
    label(layout,12,268,396,6,'Сетка 250 м   /   EPSG:32639   /   Подложка © OpenStreetMap contributors',8.8,SUB)
    label(layout,12,279,396,6,'Источники Т1–Т4, Л1–Л4, интервью, ментальные карты и П1–П4. Площадь измерена в принятой границе Казани.',8.8,SUB)
    project.layoutManager().addLayout(layout)
    exporter=QgsLayoutExporter(layout)
    img=QgsLayoutExporter.ImageExportSettings()
    img.dpi=200
    assert exporter.exportToImage(str(maps/'К1.5_Пять_типов.png'),img)==QgsLayoutExporter.Success
    pdf=QgsLayoutExporter.PdfExportSettings()
    pdf.dpi=220
    pdf.forceVectorOutput=True
    assert exporter.exportToPdf(str(maps/'К1.5_Пять_типов.pdf'),pdf)==QgsLayoutExporter.Success
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(detail_box,CRS))
    project.setFileName(str(OUT/'Казань_НИР-3_К1_Пункт6.qgz'))
    assert project.write()
    project.clear()


if __name__=='__main__':
    main()
