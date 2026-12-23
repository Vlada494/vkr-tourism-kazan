from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import re, os, shutil, json
import xml.etree.ElementTree as ET

from osgeo import gdal
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase
from qgis.core import (
    QgsApplication, QgsProject, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsVectorLayer, QgsSingleSymbolRenderer, QgsLineSymbol, QgsFillSymbol,
    QgsLayoutItemMap, QgsLayoutItemLabel, QgsLayoutItemShape, QgsLayoutPoint,
    QgsLayoutSize, QgsLayoutExporter, QgsRectangle, QgsLayoutItemMapOverview
)

stage=Path('work/p1_atlas').resolve()
source=Path('D:/ИТМО/НИР-3/QGIS/Казань_НИР3_все_результаты.qgz')
archive=Path.home()/'Documents/Codex/2026-10-28/x20/work/nir3_city_basemap'
crs=QgsCoordinateReferenceSystem('EPSG:32639')
items=[
    ('П1','ОКН и культурный потенциал','Культурно-исторические ресурсы','П1_Культурно-исторические_ресурсы'),
    ('П2а','пешком — вся Казань','Пешеходная достижимость Казани','П2а_Пешеходная_достижимость'),
    ('П2б','транспорт — вся Казань','Пеший подход к общественному транспорту','П2б_Подход_к_общественному_транспорту'),
    ('П3','сервисы','Сервисная обеспеченность','П3_Сервисная_обеспеченность'),
    ('П4','барьеры и переходы','Физические барьеры и правовые контуры','П4_Барьеры_и_ограничения'),
    ('П2в','пешком — туристские ориентиры','Пешеходные зоны четырёх ориентиров',None),
    ('П2г','транспорт — центр','Подход к общественному транспорту в центре',None),
]
layout_meta={'Пространственная оценка · '+suffix:(code,title,png) for code,suffix,title,png in items}
data_pattern=re.compile(r'kazan_(heritage|walk|transport|service|barriers)_250m\.gpkg|kazan_city_boundary\.gpkg')

def filter_source():
    target=stage/'saved_spatial.qgz'
    with ZipFile(source) as original:
        xml_name=next(n for n in original.namelist() if n.endswith('.qgs'))
        root=ET.fromstring(original.read(xml_name))
        attached={n.rsplit('/',1)[-1]:n for n in original.namelist() if data_pattern.search(n)}
        walk=next(n for n in attached if n.endswith('kazan_walk_250m.gpkg'))
        layers=root.find('projectlayers')
        keep=set()
        for entry in list(layers):
            src=entry.findtext('datasource') or ''
            if data_pattern.search(src):
                main,sep,tail=src.partition('|')
                name=main.replace('\\','/').rsplit('/',1)[-1].removeprefix('attachment:')
                if name not in attached: raise ValueError(src)
                entry.find('datasource').text='attachment:'+name+sep+tail
            elif entry.findtext('layername')=='Справочная сетка 250 м':
                entry.find('datasource').text='attachment:'+walk+'|layername=walk_hex_250'
            else:
                layers.remove(entry)
                continue
            keep.add(entry.findtext('id'))
        for parent in root.iter():
            for node in list(parent):
                if node.tag in ('layer-tree-layer','layerid') and (node.get('id') or node.text) not in keep:
                    parent.remove(node)
                if parent.tag=='LayerSet' and node.text not in keep:
                    parent.remove(node)
        layouts=root.find('Layouts')
        for layout in list(layouts):
            if layout.get('name') not in layout_meta:
                layouts.remove(layout)
        with ZipFile(target,'w',ZIP_DEFLATED) as f:
            f.writestr('saved_spatial.qgs',b'<!DOCTYPE qgis>\n'+ET.tostring(root,encoding='utf-8'))
            for filename,original_name in attached.items():
                f.writestr(filename,original.read(original_name))
    return target

def line(color,width,style='solid'):
    return QgsLineSymbol.createSimple({'line_color':color,'line_width':str(width),'line_style':style,'capstyle':'round','joinstyle':'round'})

def fill(color,stroke,width,kind='solid',outline='solid'):
    return QgsFillSymbol.createSimple({'color':color,'outline_color':stroke,'outline_width':str(width),'style':kind,'outline_style':outline})

def label(layout,text,x,y,w,h,pt=9,bold=False,color='#344047'):
    l=QgsLayoutItemLabel(layout)
    l.setText(text)
    l.setFont(QFont('Arial',pt,QFont.Bold if bold else QFont.Normal))
    l.setFontColor(QColor(color))
    l.setMargin(0)
    layout.addLayoutItem(l)
    l.attemptMove(QgsLayoutPoint(x,y))
    l.attemptResize(QgsLayoutSize(w,h))
    return l

def map_item(layout,layers,extent,x,y,w,h):
    m=QgsLayoutItemMap(layout)
    layout.addLayoutItem(m)
    m.attemptMove(QgsLayoutPoint(x,y))
    m.attemptResize(QgsLayoutSize(w,h))
    m.setCrs(crs)
    m.zoomToExtent(extent)
    m.setLayers(layers)
    m.setKeepLayerSet(True)
    m.setBackgroundColor(QColor('#fafafa'))
    m.setFrameEnabled(True)
    m.setFrameStrokeColor(QColor('#b7bcbd'))
    return m

def bar(layout,x,y,w,h,color):
    s=QgsLayoutItemShape(layout)
    s.setShapeType(QgsLayoutItemShape.Rectangle)
    s.setSymbol(fill(color,color,0,outline='no'))
    layout.addLayoutItem(s)
    s.attemptMove(QgsLayoutPoint(x,y))
    s.attemptResize(QgsLayoutSize(w,h))

def maps(layout):
    return sorted((v for v in layout.items() if isinstance(v,QgsLayoutItemMap)),
                  key=lambda m:(m.positionWithUnits().y(),m.positionWithUnits().x()))

def table(v):
    return v.source().partition('|layername=')[2].partition('|')[0]

stage.mkdir(exist_ok=True)
(stage/'Карты').mkdir(exist_ok=True)
gdal.SetConfigOption('OGR_SQLITE_JOURNAL','DELETE')
app=QgsApplication([],False,str(stage/'qgis-profile'))
app.initQgis()
for font_file in ('arial.ttf','arialbd.ttf','ariali.ttf','arialbi.ttf'):
    assert QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font_file) >= 0
p=QgsProject.instance()
source_digest=sha256(source.read_bytes()).hexdigest()
assert p.read(str(filter_source()))
assert all(v.isValid() for v in p.mapLayers().values())
p.setCrs(crs)
p.setTitle('НИР-3 · Пространственная оценка Казани · П1–П4')
border=p.mapLayersByName('Граница города Казани')[0]
border.setRenderer(QgsSingleSymbolRenderer(fill('#ffffff','#373b3c',.38,'no')))
border_extent=QgsCoordinateTransform(border.crs(),crs,p).transformBoundingBox(border.extent())
border_extent.scale(1.09)
grid=p.mapLayersByName('Справочная сетка 250 м')[0]
grid.setRenderer(QgsSingleSymbolRenderer(fill('#ffffff','#c0c0c0',.085,'no')))
bg_path=p.createAttachedFile('osm_city_context.gpkg')
shutil.copyfile(archive/'osm_city_context.gpkg',bg_path)
bg_group=p.layerTreeRoot().addGroup('Подложка OSM · снимок 03.11.2026')
back=[]
for table_name,subset,name,renderer in [
    ('streets',"kind = 'arterial'",'Магистрали подложки',line('#959595',.19)),
    ('streets',"kind = 'rail'",'Железные дороги подложки',line('#9b9b9b',.12,'dash')),
    ('streets',"kind = 'street'",'Улицы подложки',line('#b7b7b7',.085)),
    ('waterways',None,'Реки и каналы подложки',line('#acacac',.14)),
    ('water',None,'Водоёмы подложки',fill('#dedede','#c0c0c0',.09)),
    ('green',None,'Зелёные территории подложки',fill('#ececec','#d6d6d6',.065)),
]:
    v=QgsVectorLayer(bg_path+'|layername='+table_name,name,'ogr')
    assert v.isValid()
    if subset: assert v.setSubsetString(subset)
    v.setRenderer(QgsSingleSymbolRenderer(renderer))
    p.addMapLayer(v,False)
    bg_group.addLayer(v)
    back.append(v)
bg_group.setExpanded(False)
ref=p.layoutManager().layoutByName('Пространственная оценка · сервисы')
centre=QgsRectangle(maps(ref)[0].extent())
report={}
for old_name,(code,title,png) in layout_meta.items():
    lay=p.layoutManager().layoutByName(old_name)
    assert lay
    frames=maps(lay)
    assert frames
    ids_by_panel=[]
    for frame in frames:
        thematic=[v for v in frame.layers() if v!=border and v!=grid]
        ids_by_panel.append([table(v) for v in thematic])
        frame.setFollowVisibilityPreset(False)
        frame.setLayers([border,*thematic,grid,*back])
        frame.setKeepLayerSet(True)
        frame.setKeepLayerStyles(False)
        frame.setBackgroundEnabled(True)
        frame.setBackgroundColor(QColor('#fafafa'))
    page=lay.pageCollection().page(0)
    size=page.pageSize()
    x=size.width()+5
    page.setPageSize(QgsLayoutSize(size.width()+106,size.height()))
    bar(lay,x-4,11,.24,size.height()-22,'#cecece')
    if code in ('П2а','П2б'):
        label(lay,'ЦЕНТР КАЗАНИ',x,14,94,11,13,True)
        if code=='П2а':
            detail=next(frame for frame in frames if any(table(v)=='walk_hex_250' for v in frame.layers()))
        else:
            detail=next(frame for frame in frames if any(v.name()=='Наземный транспорт · время пешком до остановки' for v in frame.layers()))
        map_item(lay,detail.layers(),centre,x,30,94,68)
        detail_caption='Другие ячейки в 10 минутах пешком' if code=='П2а' else 'Время пешком до наземной остановки'
        label(lay,detail_caption,x,103,94,11,9)
    else:
        label(lay,'КАЗАНЬ ЦЕЛИКОМ',x,14,94,11,13,True)
        height=79 if code=='П4' else 100
        ov=map_item(lay,[border,*back],border_extent,x,30,94,height)
        seen=set()
        for frame in frames:
            box=frame.extent()
            key=tuple(round(c/100) for c in (box.xMinimum(),box.yMinimum(),box.xMaximum(),box.yMaximum()))
            if key in seen: continue
            seen.add(key)
            rect=QgsLayoutItemMapOverview('Рамка тематической карты',ov)
            rect.setLinkedMap(frame)
            rect.setFrameSymbol(fill('#ffffff','#53585b',.42,'no','dash'))
            ov.overviews().addOverview(rect)
        label(lay,'Пунктир — границы фрагментов',x,30+height+5,94,8,9)
    if code=='П4':
        legal_names=['heritage_historic_settlement','heritage_okn_territories','heritage_protection_zones']
        legal_layers=[next(v for v in p.mapLayers().values() if table(v)==n) for n in legal_names]
        label(lay,'ОХРАННЫЕ КОНТУРЫ',x,128,94,10,13,True)
        map_item(lay,[border,*legal_layers,*back],frames[0].extent(),x,143,94,69)
        for y,color,txt in [
            (219,'#69498d','Граница исторического поселения'),
            (228,'#ca919f','Территории ОКН'),
            (237,'#bab9de','Зоны охраны ОКН'),
        ]:
            if y==219:
                for i in range(3): bar(lay,x+i*2.1,y+1,1.35,.5,color)
            else: bar(lay,x,y,6.2,3.2,color)
            label(lay,txt,x+9,y-2,85,7,8)
        label(lay,'НСПД 04.11.2026 · 165 полигонов из 611 ссылок.\nГраница поселения · приказ № 749-П.\nОхват правовых контуров неполон.',x,246,94,22,8)
    else:
        label(lay,'Подложка OSM · 03.11.2026 · ODbL',x,147 if code not in ('П2а','П2б') else 125,94,10,8)
    for l in lay.items():
        if not isinstance(l,QgsLayoutItemLabel): continue
        text=l.text()
        pt=l.font().pointSize()
        y=l.positionWithUnits().y()
        if 'НИР-3' in text and y<15:
            l.setText('НИР-3    /    КАЗАНЬ    /    '+code)
        if pt>=21 and y<32 and l.positionWithUnits().x()<50:
            l.setText(title)
            if len(title)>38: l.setFont(QFont('Arial',22,QFont.Bold))
        if code=='П3' and text.startswith('Пунктир на карте набора'):
            l.setText('Показатель 0–3 отражает наличие трёх групп сервисов в пределах ячейки.')
    lay.setName(code+' · '+title)
    report[code]={'layout':lay.name(),'map_panels':ids_by_panel,'png':png}
    if png:
        config=QgsLayoutExporter.ImageExportSettings()
        config.dpi=180
        config.exportMetadata=False
        destination=stage/'Карты'/(png+'.png')
        assert QgsLayoutExporter(lay).exportToImage(str(destination),config)==QgsLayoutExporter.Success
        print(code,destination.stat().st_size,flush=True)

# Collapse archival layer groups. The print layouts retain their explicit layer sets.
for n in p.layerTreeRoot().findGroups():
    n.setExpanded(False)
out=stage/'Казань_НИР3_П1–П4.qgz'
p.setFileName(str(out))
assert p.write()
assert source_digest==sha256(source.read_bytes()).hexdigest()
(stage/'layout_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('project',out.stat().st_size,flush=True)
os._exit(0)
