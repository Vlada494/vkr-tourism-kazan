"""Author K1.3 and K1.4 using the established cartographic helpers."""
import csv
import json
import os
from pathlib import Path
import sys

from osgeo import gdal
from qgis.core import (
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsLayoutExporter, QgsPalLayerSettings,
    QgsPrintLayout, QgsProject, QgsReferencedRectangle, QgsRendererCategory, QgsSingleSymbolRenderer,
    QgsTextBufferSettings, QgsTextFormat, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase

OUT, ORIGINAL, WORK=(Path(s).resolve() for s in sys.argv[1:4])
sys.path.insert(0,str(ORIGINAL/'Код'))
from maps_k1 import CRS, COLORS, FONT, INK, SUB, BORDER, centered, label, labels, panel, shape, symbol

DB=OUT/'Казань_К1_Территории.gpkg'
STATUS_COLORS={'S1':'#087c70','S2':'#d49537','S3':'#eeede5','S4':'#a9bacf'}
STATUS_NAMES={
    'S1':'Тип A–D установлен',
    'S2':'Свидетельств для типа недостаточно',
    'S3':'Локализованных записей нет',
    'S4':'Участок свидетельства не уточнён',
}
ZONE_NAME={
    'C-01':'Национальный музей — «Городская панорама»',
    'C-02':'Объекты Старо-Татарской слободы',
    'C-03':'Богоявленский собор — кварталы КФУ',
    'C-04':'Метро «Площадь Тукая» — Музей соцбыта',
}


def load_csv(name):
    with (OUT/'Таблицы'/f'{name}.csv').open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=';'))


def local_number(number,digits):
    return f'{float(number):,.{digits}f}'.replace(',',' ').replace('.',',')


def fill(value,alpha):
    c=QColor(value)
    return f'{c.red()},{c.green()},{c.blue()},{alpha}'


def make_layout(project, code, title, subtitle):
    layout=QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(f'{code} · {title}')
    layout.pageCollection().page(0).setPageSize('A3',layout.pageCollection().page(0).Landscape)
    label(layout,12,9,360,8,'НИР-3   /   ЭТАП К1   /   КАЗАНЬ',10,'#087c70',True)
    label(layout,365,9,43,8,code,12,'#087c70',True,Qt.AlignRight)
    label(layout,12,19,396,14,title,22,INK,True)
    label(layout,12,36,396,7,subtitle,10,SUB)
    shape(layout,12,47,396,0.18,BORDER,BORDER)
    shape(layout,12,263,396,0.18,BORDER,BORDER)
    label(layout,12,268,396,6,'Сетка 250 м   /   EPSG:32639   /   Подложка © OpenStreetMap contributors',8.8,SUB)
    label(layout,12,279,396,6,'Источники Т1–Т4, Л1–Л4 и П1–П4. Площади измерены в пределах принятой административной границы Казани.',8.8,SUB)
    return layout


def zones_label(layer):
    settings=QgsPalLayerSettings()
    settings.fieldName='zone_id'
    fmt=QgsTextFormat()
    f=QFont(FONT)
    f.setBold(True)
    fmt.setFont(f)
    fmt.setSize(11)
    fmt.setColor(QColor('#44247d'))
    buffer=QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(0.8)
    buffer.setColor(QColor('#ffffff'))
    fmt.setBuffer(buffer)
    settings.setFormat(fmt)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def main():
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
    app=QgsApplication([],False)
    app.initQgis()
    font_path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for font in ('arial.ttf','arialbd.ttf'):
        assert QFontDatabase.addApplicationFont(str(font_path/font))>=0
    project=QgsProject.instance()
    project.setCrs(CRS)
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    root=project.layerTreeRoot()
    city_group=root.addGroup('К1.3 · Статусы по всей Казани')
    zone_group=root.addGroup('К1.4 · Пробные зоны')
    context=root.addGroup('Контекст · исходные типы объектов и П4')
    bg=root.addGroup('Подложка')
    output=OUT/'Карты'
    output.mkdir(exist_ok=True)
    summary={r['status']:r for r in load_csv('Статусы_и_площади')}
    meta=json.loads((WORK/'territory.json').read_text(encoding='utf-8'))

    def add(table,name,group,style=None,query=None,visible=True):
        l=QgsVectorLayer(f'{DB}|layername={table}',name,'ogr')
        assert l.isValid(), (name,DB)
        if query:
            assert l.setSubsetString(query),query
        if style:
            l.setRenderer(QgsSingleSymbolRenderer(style))
        project.addMapLayer(l,False)
        n=group.addLayer(l)
        n.setItemVisibilityChecked(visible)
        n.setExpanded(False)
        return l

    coverage=add('coverage_250m','11 572 ячейки · статусы S1–S4 и П1–П4',city_group)
    coverage.setRenderer(QgsCategorizedSymbolRenderer('status',[
        QgsRendererCategory(k,symbol('area','transparent',0,fill(c,255 if k in ('S1','S2') else 210 if k=='S4' else 156)),f'{k} · {STATUS_NAMES[k]}')
        for k,c in STATUS_COLORS.items()]))
    cov_outline=add('coverage_250m','Границы ячеек с привязанными точками',city_group,symbol('area','#ffffff',0.16),
                    query='"status" IN (\'S1\',\'S2\')')
    typ=add('coverage_250m','Типы A–D по отдельным ячейкам',city_group,
            query='"status" = \'S1\'',visible=False)
    typ.setRenderer(QgsCategorizedSymbolRenderer('territorial_type',[
        QgsRendererCategory(k,symbol('area','white',0.13,c),k) for k,c in COLORS.items() if k!='E']))
    paths=add('validated_links','Проверенные стыки ячеек · рёбра П2',zone_group,
              symbol('line','#26334c',0.46,dashed=True),visible=False)
    zones=add('zones','Четыре зоны с проверенными стыками',zone_group,visible=False)
    zones.setRenderer(QgsCategorizedSymbolRenderer('type',[
        QgsRendererCategory(k,symbol('area',c,0.55,fill(c,111)),k) for k,c in COLORS.items() if k!='E']))
    overview_zones=add('zones','Контуры зон на общегородском обзоре',zone_group,
                       symbol('area','#6240a2',0.48,fill('#6240a2',160)),visible=False)
    zones_label(zones)
    member=add('coverage_250m','Границы гексагонов внутри зон',zone_group,symbol('area','#ffffff',0.22),
               query='"zone_id" IS NOT NULL',visible=False)
    remaining=add('coverage_250m','Классифицированные ячейки вне зон',zone_group,symbol('area','#67818b',0.24,fill('#a9b7be',61),True),
                  query='"status" = \'S1\' AND "zone_id" IS NULL',visible=False)
    for table,g,desc in [('k1_area','area','Контуры объектов К1.1'),('k1_line','line','Оси объектов К1.1'),('k1_point','point','Точки объектов К1.1')]:
        l=add(table,desc,context,visible=False)
        l.setRenderer(QgsCategorizedSymbolRenderer('type',[
            QgsRendererCategory(k,symbol(g,c,2 if g=='point' else 0.33),k) for k,c in COLORS.items()]))
    add('barrier_lines','Физические барьеры П4',context,symbol('line','#925c4c',0.28),visible=False,
        query='"category" IN (\'rail\',\'major\',\'fence\')')
    landmarks=add('k1_point','Ориентиры',context,symbol('point','#3e5963',1.45),visible=False,
                  query='"id" IN (\'kulsharif\',\'mardzhani\',\'metro_tukay\',\'museum_rt\',\'bell_tower\')')
    labels(landmarks,{'kulsharif':'Кул-Шариф','mardzhani':'Аль-Марджани','metro_tukay':'пл. Тукая',
                      'museum_rt':'Национальный музей','bell_tower':'Богоявленская колокольня'})
    rails=add('railways','Железная дорога',bg,symbol('line','#939fa4',0.21,dashed=True))
    streets=add('streets','Улицы',bg,symbol('line','#d8ded9',0.19))
    boundary=add('city','Административная граница Казани',bg,symbol('area','#526a72',0.24,dashed=True))
    water=add('water','Водная поверхность',bg,symbol('area','#c7dbe3',0.13,'#dbe9ee'))
    streets.setOpacity(0.83)
    base=[rails,streets,water]

    city_box=centered(boundary.extent(),0,230/191,2100)
    detail=centered(zones.extent(),6100,157/99,1250)
    cover_layout=make_layout(project,'К1.3','Охват территориальной типологии',
                             'Все ячейки исходной сетки. Статус показывает состав пространственно привязанных свидетельств.')
    label(cover_layout,12,51,230,7,'Казань',11,INK,True)
    label(cover_layout,251,51,157,7,'Центральная часть',11,INK,True)
    cover_layers=[cov_outline,boundary,coverage]+base
    panel(cover_layout,12,61,230,192,city_box,cover_layers,5,detail)
    panel(cover_layout,251,61,157,99,detail,[landmarks]+cover_layers,1)
    label(cover_layout,251,165,157,8,'Статус и доля площади города',11,INK,True)
    for i,(k,color) in enumerate(STATUS_COLORS.items()):
        y=176+13*i
        shape(cover_layout,251,y,4.4,4.4,color,color)
        n=local_number(summary[k]['cell_count'],0)
        fraction=local_number(summary[k]['area_share_pct'],2)
        label(cover_layout,258,y-1,149,6,f'{k}  {STATUS_NAMES[k]}',9,INK,True)
        label(cover_layout,258,y+4,149,6,f'{n} из 11 572 ячеек   /   {fraction}% площади города',8.5,SUB)
    label(cover_layout,251,233,157,20,'S3 относится к изученным источникам.\nS4 показывает пересечение именованного объекта,\nгде конкретный участок свидетельства неизвестен.',8.5,SUB)

    zone_layout=make_layout(project,'К1.4','Зоны с проверенной смежностью',
                            f'{meta["zone_count"]} зоны типа C, {meta["zone_cells"]} ячеек, {local_number(meta["zone_area_ha"],2)} га. Основание — устойчивый тип и связность по доступным рёбрам П2.')
    label(zone_layout,12,51,260,7,'Территории зон',11,INK,True)
    label(zone_layout,282,51,126,7,'Положение в Казани',11,INK,True)
    zone_view=centered(zones.extent(),4000,260/192,950)
    city_inset=centered(boundary.extent(),0,126/92,2300)
    zone_layers=[paths,member,zones,landmarks,remaining,boundary]+base
    panel(zone_layout,12,61,260,192,zone_view,zone_layers,1)
    panel(zone_layout,282,61,126,92,city_inset,[overview_zones,boundary]+base,5,zone_view)
    label(zone_layout,282,158,126,8,'Зоны типа C',11,INK,True)
    for i,row in enumerate(load_csv('Зоны')):
        y=169+12*i
        label(zone_layout,282,y,15,6,row['zone_id'],9,'#6240a2',True)
        label(zone_layout,297,y,111,7,ZONE_NAME.get(row['zone_id'],row['zone_id']),8.5,INK)
        label(zone_layout,297,y+5,111,6,f'{row["cell_count"]} яч.   /   {local_number(row["area_ha"],2)} га',8.2,SUB)
    for y,color,caption in [(221,'#6240a2','Выделенная зона'),(231,'#67818b','Классифицированная ячейка вне зоны')]:
        shape(zone_layout,282,y,4.2,4.2,color,fill(color,100))
        label(zone_layout,289,y-1,119,6,caption,8.5,INK)
    shape(zone_layout,282,243,4.2,0.35,'#26334c','#26334c')
    label(zone_layout,289,240,119,7,'Проверенный стык по ребру сети П2',8.5,INK)
    for code,layout in [('К1.3',cover_layout),('К1.4',zone_layout)]:
        project.layoutManager().addLayout(layout)
        settings=QgsLayoutExporter.ImageExportSettings()
        settings.dpi=200
        assert QgsLayoutExporter(layout).exportToImage(str(output/f'{code}.png'),settings)==QgsLayoutExporter.Success
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(city_box,CRS))
    project.setFileName(str(OUT/'Казань_НИР-3_К1_Территории.qgz'))
    assert project.write()
    project.clear()


if __name__=='__main__':
    main()
