"""Build the portable QGIS project and the revised K1.5 print layout."""
import json
from pathlib import Path
import sys

from osgeo import gdal
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor,QFontDatabase
from qgis.core import (Qgis,QgsApplication,QgsCategorizedSymbolRenderer,QgsFillSymbol,QgsLayoutExporter,
                       QgsLayoutItemShape,QgsLayoutPoint,QgsLayoutSize,QgsPrintLayout,QgsProject,QgsRectangle,QgsReferencedRectangle,QgsRendererCategory,
                       QgsSingleSymbolRenderer)

from geo import CRS,layer
from model import NAMES,OLD
from recalculate import DB,OUT,WORK

sys.path.insert(0,str(OLD/'НИР-3_К1/Код'))
from maps_k1 import BORDER,INK,SUB,centered,label,labels,panel,shape,symbol

COLORS={'z1':'#6240a2','z2':'#bf7209','z3':'#08786b','z4':'#a62659','z5':'#246c9b'}


def rgba(color,alpha):
    c=QColor(color)
    return f'{c.red()},{c.green()},{c.blue()},{alpha}'


def fmt(n):
    return f'{n:,}'.replace(',',' ')


def outline_key(layout,x,y,width,color,style):
    item=QgsLayoutItemShape(layout)
    item.setShapeType(QgsLayoutItemShape.Rectangle)
    item.setSymbol(QgsFillSymbol.createSimple({'style':'no','outline_color':color,'outline_width':'0.32',
                                             'outline_style':style}))
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x,y))
    item.attemptResize(QgsLayoutSize(width,3.5))


def main():
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    for filename in ('arial.ttf','arialbd.ttf'):
        assert QFontDatabase.addApplicationFont(f'C:/Windows/Fonts/{filename}')>=0
    data=json.loads((WORK/'result.json').read_text(encoding='utf-8'))
    counts={r['code']:r['cells_1'] for r in data['summary']}
    project=QgsProject.instance()
    project.setCrs(CRS)
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.setTitle('Казань · НИР-3 · К1.5 · Пункт 6')
    root=project.layerTreeRoot()
    mapped=root.addGroup('К1.5 · Классификация по пункту 6')
    full=root.addGroup('Объекты и участки · расчёт')
    original=root.addGroup('Исходные слои и прежняя классификация')
    checks=root.addGroup('Таблицы проверки')
    basemap=root.addGroup('Локальная картографическая подложка')
    grid_name='hex_250_recalculated'

    def add(table,name,group,sty=None,query=None,on=True):
        v=layer(DB,table)
        v.setName(name)
        if query:
            assert v.setSubsetString(query),(table,query)
        if sty:
            v.setRenderer(QgsSingleSymbolRenderer(sty))
        project.addMapLayer(v,False)
        node=group.addLayer(v)
        node.setItemVisibilityChecked(on)
        node.setExpanded(False)
        return v

    precise=add(grid_name,'6.4 · Зафиксировано в ячейке',mapped,symbol('area',COLORS['z4'],.54),
                '"z4_observed_direct_n" > 0')
    risk_only=add(grid_name,'6.4 · Только сценарный риск в ячейке',mapped,
                  symbol('area',COLORS['z4'],.50,dashed=True),
                  '"z4_risk_direct_n" > 0 AND ("z4_observed" IS NULL OR "z4_observed" = 0)')
    inherited=[]
    for kind,geom in (('line','line'),('area','area')):
        inherited.append(add('classified_'+kind,'6.4 · Зафиксировано по объекту целиком · '+('ось' if kind=='line' else 'контур'),
                             mapped,symbol(geom,COLORS['z4'],.49),'"z4_observed" = 1 AND "unit_type" = \'named_place\''))
        inherited.append(add('classified_'+kind,'6.4 · Только риск по объекту целиком · '+('ось' if kind=='line' else 'контур'),
                             mapped,symbol(geom,COLORS['z4'],.45,dashed=True),
                             '"z4_risk" = 1 AND ("z4_observed" = 0 OR "z4_observed" IS NULL) AND "unit_type" = \'named_place\''))
    restricted=add(grid_name,'6.5 · Ограничения для действия, связи или пользователя',mapped,
                   QgsFillSymbol.createSimple({'style':'no','outline_color':COLORS['z5'],
                       'outline_width':'0.30','outline_style':'dot'}),'"z5" = 1')
    graphics=add('recalculated_graphics','6.1–6.3 · Цветные части гексагонов',mapped)
    categories=[]
    for k in ('z1','z2','z3'):
        c=COLORS[k]
        categories.append(QgsRendererCategory(k+'_0',symbol('area',rgba(c,196),.16,rgba(c,89)),NAMES[k]))
        categories.append(QgsRendererCategory(k+'_1',symbol('area',rgba(c,185),.16,rgba(c,77),dashed=True),
                                             NAMES[k]+' · по объекту целиком'))
    graphics.setRenderer(QgsCategorizedSymbolRenderer('"type" || \'_\' || to_string("inherited_only")',categories))
    missing=add(grid_name,'Данных недостаточно',mapped,symbol('area','#c7cfcb',.064,rgba('#dce4de',38)),
                '"classification_status" = \'данных недостаточно\'')
    absent=add(grid_name,'Типы по исследованным данным не выявлены',mapped,symbol('area','#d2d9d4',.06,rgba('#f1f4ef',17)),
               '"classification_status" = \'типы по исследованным данным не выявлены\'')
    add(grid_name,'Классификация всех 11 572 гексагонов',full,symbol('area','#94a5a1',.12),on=False)
    add(grid_name,'Туристское влияние только по архивной трассе O34',full,
        symbol('area',COLORS['z1'],.20,rgba(COLORS['z1'],65)),'"z1_archival_only" = 1',on=False)
    for kind,title in (('point','Точки'),('line','Линии'),('area','Территории')):
        add(f'classified_{kind}',title,full,symbol(kind,'#617d71',1.8 if kind=='point' else .24),on=False)

    for table,title,kind in (
        ('hex_250_types','Прежняя классификация 6.1–6.5','area'),
        ('k1_point','Точки К1','point'),('k1_line','Оси К1','line'),('k1_area','Территории К1','area'),
        ('t3_current_groups','Концентрации Т3','area'),('t3_current_nodes','Узлы Т3','point'),
        ('t3_routes','Документированные пути Т3','line'),('heritage_okn','Объекты культурного наследия','point'),
        ('heritage_forming_buildings','Градоформирующие здания','area'),('heritage_cultural_sites','Культурные площадки','point'),
        ('service_rest_areas','Парки и сады П3','area'),
        ('heritage_okn_territories','Территории ОКН','area'),('heritage_protection_zones','Зоны охраны','area'),
        ('heritage_historic_settlement','Историческое поселение','area'),('barrier_lines','Линии барьеров','line'),
        ('barrier_points','Точки барьеров','point'),('barrier_water','Водные поверхности','area'),
    ):
        add(table,title,original,symbol(kind,'#718b82',1.5 if kind=='point' else .22),on=False)

    for table,title in (
        ('object_values','Объекты и участки · включая строки без геометрии'),
        ('object_hex','Перенос по hex_id и точность свидетельства'),('variables','Переменные и поля'),
        ('thresholds','Пороги Q40, Q50, Q60'),('checks','Числа по каждому условию и формуле'),
        ('component_checks','Составные условия'),('comparison','Было и стало'),('transitions','Переходы значений'),
        ('sensitivity','Чувствительность'),('resource_exclusions','Ресурсы вне потенциала'),
        ('observed_conflicts','Фрагменты и кодировка конфликтов'),('conflict_risk','Проверка сценарного риска'),
        ('restriction_checks','Реестр проверок ограничений'),('restriction_causes','Ограничения по причинам'),
        ('resident_coding','Кодировка материалов жителей'),('evidence_register','Основания и ID'),
        ('zone_explanations','Объяснения решений'),('unknown_reasons','Причины NULL'),('identity_matches','Сверка объектов'),
        ('link_checks','Проверка связей Т3'),('focus_cases','Контрольные места и ячейки'),
    ):
        add(table,title,checks,on=False)

    boundary=add('city','Административная граница',basemap,symbol('area','#5a6b6d',.2,dashed=True))
    streets=add('streets','Улицы',basemap,symbol('line','#aeb8b5',.18))
    rail=add('railways','Железные дороги',basemap,symbol('line','#9ca7ac',.20,dashed=True))
    buildings=add('buildings','Здания OSM',basemap,symbol('area',rgba('#a7aca4',50),.045,rgba('#c2c9bd',162)))
    water=add('water','Водоёмы',basemap,symbol('area','#c3d7e0',.13,'#dceaf0'))
    places={'kulsharif':'Кул-Шариф','museum_rt':'Национальный музей','metro_tukay':'пл. Тукая',
            'smena':'ЦСК «Смена»','mardzhani':'Аль-Марджани'}
    landmarks=add('k1_point','Ориентиры центра',original,symbol('point','#536560',1.4),
                  '"id" IN ('+','.join(repr(k) for k in places)+')',on=False)
    labels(landmarks,places)
    display={'chasha':'Чаша','lyadsky':'Лядской сад','water_riviera':'Аквапарк «Ривьера»'}
    area_labels=add('k1_area','Подписи в центре',original,symbol('area','transparent',0),
                    '"id" IN ('+','.join(repr(k) for k in display)+')',on=False)
    labels(area_labels,display)
    streets_labels=add('k1_line','Улица Баумана',original,symbol('line','transparent',0),
                       '"id" = \'baumana\'',on=False)
    labels(streets_labels,{'baumana':'Баумана'})
    outside={'gorkomet':'Горкинско-Ометьевский лес','german_switzerland':'Русско-Немецкая Швейцария'}
    city_labels=add('k1_area','Подписи контрольных территорий',original,symbol('area','transparent',0),
                    '"id" IN ('+','.join(repr(k) for k in outside)+')',on=False)
    labels(city_labels,outside)

    layout=QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName('К1.5 · Пять типов зон по пункту 6')
    page=layout.pageCollection().page(0)
    page.setPageSize('A3',page.Landscape)
    label(layout,12,9,354,8,'НИР-3   /   ЭТАП К1   /   КАЗАНЬ',10,'#087c70',True)
    label(layout,365,9,43,8,'К1.5',12,'#087c70',True,Qt.AlignRight)
    label(layout,12,20,396,14,'Пять типов зон по пункту 6',23,INK,True)
    label(layout,12,37,396,7,'Принадлежность рассчитана для объектов и участков и перенесена на исходную сетку 250 м.',10,SUB)
    shape(layout,12,47,396,.18,BORDER,BORDER)
    label(layout,12,50,229,7,'Казань',11,INK,True)
    label(layout,251,50,157,7,'Центральная часть',11,INK,True)
    city_box=centered(boundary.extent(),0,229/194,2100)
    detail=QgsRectangle()
    detail.setMinimal()
    for v in (landmarks,area_labels):
        detail.combineExtentWith(v.extent())
    detail=centered(detail,5050,157/103,650)
    base=[precise,risk_only,*inherited,restricted,boundary,graphics,missing,absent,rail,streets,buildings,water]
    panel(layout,12,59,229,194,city_box,[city_labels]+base,5,detail)
    panel(layout,251,59,157,103,detail,[landmarks,area_labels,streets_labels]+base,1)

    label(layout,251,165,157,7,'Типы и количество ячеек',11,INK,True)
    for i,k in enumerate(('z1','z2','z3')):
        y=175+i*7.1
        shape(layout,251,y+1.3,8,3.5,COLORS[k],rgba(COLORS[k],100))
        label(layout,262,y,121,6,NAMES[k],9.2,INK)
        label(layout,382,y,25,6,fmt(counts[k]),9.2,INK,True,Qt.AlignRight)
    for y,k in ((196.3,'z4'),(218.3,'z5')):
        outline_key(layout,251,y+1.3,8,COLORS[k],'solid' if k=='z4' else 'dot')
        label(layout,262,y,121,6,NAMES[k],9.2,INK)
        label(layout,382,y,25,6,fmt(counts[k]),9.2,INK,True,Qt.AlignRight)
    label(layout,262,202.4,145,13,'Сплошной контур — зафиксировано. Пунктир — только риск.\nОсь улицы или граница объекта — участок не уточнён.',8.1,SUB)
    outline_key(layout,251,205.1,8,COLORS['z4'],'dash')
    label(layout,262,224.1,145,6,'Для указанного действия, связи или группы пользователей.',8.1,SUB)
    statuses=data['status_counts']
    for y,status,color in ((233.0,'данных недостаточно','#c7cfcb'),
                           (240.3,'типы по исследованным данным не выявлены','#e1e7e1')):
        shape(layout,251,y+1.1,8,3.5,color,rgba(color,65))
        label(layout,262,y,125,6,status[0].upper()+status[1:],8.7,SUB)
        label(layout,382,y,25,6,fmt(statuses.get(status,0)),8.7,SUB,False,Qt.AlignRight)
    shape(layout,12,261,396,.18,BORDER,BORDER)
    label(layout,12,266,396,6,'Сетка 250 м  /  EPSG:32639  /  Подложка © OpenStreetMap contributors',8.8,SUB)
    label(layout,12,275,396,6,'Цветные части показывают сочетания типов. Пунктир цветной части обозначает перенос от объекта целиком.',8.8,SUB)
    label(layout,12,283,396,6,'Источники Т1–Т4, материалы жителей и П1–П4. Архивные опубликованные участки O34 включены в 6.1.',8.6,SUB)

    project.layoutManager().addLayout(layout)
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(city_box,CRS))
    for group in (full,original,checks,basemap):
        group.setExpanded(False)
    qgz=OUT/'Казань_НИР-3_Пункт6.qgz'
    project.setFileName(str(qgz))
    assert project.write()
    exporter=QgsLayoutExporter(layout)
    maps=OUT/'Карты'
    maps.mkdir(exist_ok=True)
    img=QgsLayoutExporter.ImageExportSettings()
    img.dpi=210
    assert exporter.exportToImage(str(maps/'К1.5_Пять_типов.png'),img)==QgsLayoutExporter.Success
    pdf=QgsLayoutExporter.PdfExportSettings()
    pdf.dpi=220
    pdf.forceVectorOutput=True
    assert exporter.exportToPdf(str(maps/'К1.5_Пять_типов.pdf'),pdf)==QgsLayoutExporter.Success
    project.clear()
    assert project.read(str(qgz))
    assert all(v.isValid() for v in project.mapLayers().values())
    print('project',len(project.mapLayers()),'layers,',len(project.layoutManager().layouts()),'layout',flush=True)
    project.clear()


if __name__=='__main__':
    main()
