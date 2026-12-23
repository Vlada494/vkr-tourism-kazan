"""Точечные правки сохранённых Л1–Л3 и макет Л4 в копии проекта."""
import argparse
import json
import os
from pathlib import Path
from shutil import copyfile

os.environ['OGR_SQLITE_JOURNAL']='DELETE'

from qgis.PyQt.QtCore import Qt
from qgis.core import (QgsApplication,QgsLayoutItemLabel,QgsLayoutItemMap,QgsLayoutPoint,
    QgsProject,QgsRectangle,QgsRuleBasedRenderer,QgsSingleSymbolRenderer)
from layouts import (DETAIL2,LAYOUT_NAMES,L3_GROUP,MUTED,OUTPUT,RULE,WARM,add,annotations,box,export_map,
    fill,footer,geometry_legend,header,line,map_item,marker,north_scale,rgba,stroke,text,zoom_frame,TITLES)
from spatial import SHAPES,layer
from spatial_l23 import compile_l4,kabans,lookup_prior,previous_bb,save_layers,save_tables

ROOT=Path(__file__).resolve().parents[1]
L4_TITLE='Локальные неудобства и избегание городских мест в Казани'
L4_LAYOUT='Л4 · Локальные неудобства и избегание'
L4_FILE='Л4_Локальные_неудобства_и_избегание'
NEUTRAL='#777777'
BLUE='#2d7583'
VIOLET='#70447c'
OUTPUT['L4']=L4_FILE
TITLES['L4']=L4_TITLE
LAYOUT_NAMES['L4']=L4_LAYOUT

def get_labels(layout):
    return {item.text():item for item in layout.items() if isinstance(item,QgsLayoutItemLabel)}

def district_legend(layout,x,y):
    item=line(layout,[(x,y+3.35),(x+8,y+3.35)],NEUTRAL,.32,'dash')
    item.setSymbol(district_line())
    text(layout,x+10,y,77,6.2,'Контур названного района',8.4)

def district_line():
    sym=stroke(NEUTRAL,.32)
    edge=sym.symbolLayer(0)
    edge.setUseCustomDashPattern(True)
    edge.setCustomDashVector([1.20,2.15])
    return sym

def adjust_districts(project,layouts):
    for vector in project.mapLayers().values():
        if vector.name()=='Контуры районов':
            for rule in vector.renderer().rootRule().children():
                area=fill('transparent')
                outline=district_line()
                assert area.appendSymbolLayer(outline.symbolLayer(0).clone())
                rule.setSymbol(area)
    district_legend(layouts['L1'],282,194)
    district_legend(layouts['L2'],156,270)
    labels=get_labels(layouts['L2'])
    method=next(s for s in labels if s.startswith('Методика: AX'))
    labels[method].setText(method.removesuffix(' Районы показаны пунктиром.'))

def adjust_bb(project,layout,bb,intervals):
    labels=get_labels(layout)
    old=next(s for s in labels if s.startswith('Ответили на уточняющий вопрос'))
    labels[old].setText(f'Уточняющий вопрос · {bb["answered"]} ответивших')
    old=next(s for s in labels if s.startswith('Нанесено мест'))
    labels[old].setText(f'На карте {bb["shown_places"]} мест · {bb["unshown_places"]} в таблице')
    text(layout,144,93,103,5.9,f'На карте представлены {bb["shown_people"]} участников',8.5,False,MUTED)
    legend=labels['Число участников на объект']
    legend.attemptMove(QgsLayoutPoint(144,100))
    for (lo,hi),n in zip(intervals,bb['values'],strict=True):
        value=str(lo) if lo==hi else f'{lo}–{hi}'
        labels[value].setText(str(n))
    group=project.layerTreeRoot().findGroup(L3_GROUP)
    for node in group.findLayers():
        vector=node.layer()
        rules=vector.renderer().rootRule()
        for rule,n in zip(rules.children(),bb['values'],strict=True):
            rule.setFilterExpression(f'"n" = {n}')
            rule.setLabel(str(n))
        table=vector.source().split('layername=')[-1].split('|',1)[0]
        if table in ('local_area','local_line'):
            area=table=='local_area'
            pid='kaban' if area else 'L1_dd47752dfe56'
            rules.children()[0].setFilterExpression(f'"n" = 1 AND "place_id" <> \'{pid}\'')
            if area:
                sym=fill(rgba(WARM[0],65),'#ad862c',.23,'dash')
            else:
                sym=stroke('#ffffff',1.15)
                foreground=stroke('#b47c18',.75)
                sym.appendSymbolLayer(foreground.symbolLayer(0).clone())
            rule=QgsRuleBasedRenderer.Rule(sym)
            rule.setFilterExpression(f'"n" = 1 AND "place_id" = \'{pid}\'')
            rule.setLabel('Нижний Кабан · 1' if area else 'Набережная Кабана · 1')
            rules.appendChild(rule)

def district_csv(root):
    import csv
    from spatial import DISTRICTS,write_csv
    path=root/'03_Таблицы'
    with (path/'01_Значения.csv').open(encoding='utf-8-sig',newline='') as file:
        rows=[r for r in csv.DictReader(file,delimiter=';') if r['ID места'] in DISTRICTS]
    write_csv(path/'19_Л1_Л2_Упоминания_районов.csv',['Панель','Район','Участников','ID места','ID анкет','Источник контура'],
        ([r['Панель'],r['Название'],r['Участники'],r['ID места'],r['ID анкет'],r['Источники геометрии']] for r in rows))

def l4_symbols(kind,role):
    color=VIOLET if role=='A' else BLUE
    if kind==0:
        return marker(color,'#ffffff',2.9)
    if kind==1:
        if role=='A':
            return stroke(color,1.12,'dash')
        sym=stroke('#ffffff',1.38)
        foreground=stroke(color,.86)
        sym.appendSymbolLayer(foreground.symbolLayer(0).clone())
        return sym
    return fill(rgba(color,82),color,.48,'dash' if role=='A' else 'solid')

def chart(layout,data):
    text(layout,275,41.5,132,8,'Ценимые качества мест',13.5,True)
    text(layout,275,51,132,6.7,'Ответили 63 из 63 · Можно было выбрать несколько вариантов',8.4,False,MUTED)
    x=352; width=46; maximum=50
    for n in range(0,maximum+1,10):
        m=x+width*n/maximum
        text(layout,m-3.5,60,7,5,str(n),7.2,False,MUTED,Qt.AlignHCenter)
        line(layout,[(m,66),(m,181)],'#e6ecea',.13)
    for i,r in enumerate(sorted(data['quality'],key=lambda r:(-r['n'],r['code']))):
        y=67+8.6*i
        name={'AM':'Есть водоём, набережная'}.get(r['code'],r['name'])
        text(layout,275,y,74,6,name,8.4)
        box(layout,x,y+1,width*r['n']/maximum,3.8,BLUE if r['code']!='AU' else '#8b9691')
        text(layout,400,y,7,6,str(r['n']),8.8,True,align=Qt.AlignRight)
    text(layout,275,182,132,6,'Число участников',8.2,False,MUTED)

def make_l4(project,root,bases,groups,data):
    support=project.layerTreeRoot().addGroup(L4_LAYOUT)
    mapped=[]
    for role in ('A','E'):
        for kind,(suffix,_,label) in SHAPES.items():
            if not any(g['role']==role and g['geometry'].type()==kind for g in groups):
                continue
            v=add(project,support,root/'01_QGIS/local_l23.gpkg','local_'+suffix,
                  f'{"Избегание" if role=="A" else "Оценка"} · {label}',f'"role" = \'{role}\'',
                  l4_symbols(kind,role))
            mapped.append(v)
    support.setExpanded(False)
    layout=header(project,'L4','Отрицательные оценки и прямое избегание по ответам жителей')
    overview_frame=(13,42,252,102)
    inset_frame=(13,153,252,119)
    overview=QgsRectangle(370700,6175600,397700,6192500)
    detail=QgsRectangle(378550,6181500,386150,6186800)
    main=map_item(layout,overview_frame,overview,mapped+bases[0])
    inset=map_item(layout,inset_frame,detail,mapped+bases[1])
    zoom_frame(layout,main,overview_frame,inset)
    north_scale(layout,main,overview_frame,5)
    north_scale(layout,inset,inset_frame,1)
    per_place={}
    for g in groups:
        item=per_place.setdefault(g['pid'],dict(place_id=g['pid'],geometry=g['geometry'],label=g['name'],counts={}))
        item['counts'][g['role']]=g['n']
    names={'baumana':'Ул. Баумана','koltso':'ТРК «Кольцо»','kazan_mall':'KazanMall','kamal_old':'Прежний театр Камала',
           'L1_42d45e39245a':'Ул. Столбова','L1_75a2e5ae9018':'Ул. Габдуллы Тукая','L1_f99df9184671':'Ул. Хлебозаводская',
           'profsoyuznaya':'Ул. Профсоюзная','L1_7bf5069d6e6a':'Чистопольская ул.','L1_eae2c3d40e60':'Проспект Победы'}
    for pid,r in per_place.items():
        r['label']=names.get(pid,r['label'])
        r['n']=' / '.join(str(r['counts'][k]) for k in ('A','E') if k in r['counts'])
    outside=['L1_f99df9184671','L1_2f690815aa21','L1_eae2c3d40e60','metro_prospect','yuzhny','tandem','L1_7bf5069d6e6a']
    annotations(layout,main,overview_frame,per_place.values(),outside,8.2,len(outside))
    central=[p for p in ('baumana','koltso','profsoyuznaya','hermitage_garden','L1_42d45e39245a','L1_75a2e5ae9018',
                          'lokomotiv','kamal_old','kazan_mall') if p in per_place]
    annotations(layout,inset,inset_frame,per_place.values(),central,8.6,len(central))
    line(layout,[(270,42),(270,272)],RULE,.2)
    chart(layout,data)
    line(layout,[(275,193),(407,193)])
    text(layout,275,196,132,7,'Условные обозначения',11.3,True)
    line(layout,[(275,209),(288,209)],VIOLET,1.12,'dash')
    text(layout,291,205.8,116,6.4,'Прямое избегание',9.0)
    line(layout,[(275,218),(288,218)],BLUE,.86)
    text(layout,291,213,116,10,'Отрицательная оценка или неудобство\nбез подтверждённого избегания',9.0)
    geometry_legend(layout,275,228,[BLUE,BLUE])
    text(layout,275,237,132,11,'В подписях — число участников. Два числа приведены\nв порядке условных обозначений.',8.5,False,MUTED)
    text(layout,275,253,132,12,'Отметка относится к названному месту.\nКоординаты отдельных препятствий уточняются отдельно.',8.3,False,MUTED)
    footer(layout,'Л4','Методика: ответы AG и AW. Один участник учитывается один раз на место. Качества из AI–AU относятся к ответу о местах досуга в целом.')
    return layout

def map_bases(layout):
    maps=sorted((m for m in layout.items() if isinstance(m,QgsLayoutItemMap)),key=lambda m:-m.rect().width())
    return [[l for l in m.layers() if 'context_l21.gpkg' in l.source() or l.name()=='Граница Казани'] for m in maps]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--data-only',action='store_true')
    args=parser.parse_args()
    app=QgsApplication([],False)
    app.initQgis()
    project=QgsProject.instance()
    src=ROOT/'01_QGIS/Казань_НИР3_Л1–Л3.qgz'
    temporary=not src.is_file()
    if temporary:
        copyfile(ROOT.parent/'NIR3_LOCAL_STAGE2_2/01_QGIS/Казань_НИР3_Л1–Л3.qgz',src)
    try:
        assert project.read(str(src))
    finally:
        if temporary:
            src.unlink()
    data=json.loads((ROOT/'04_Код/Источники/qa_l23.json').read_text('utf-8'))
    old=json.loads((ROOT/'03_Таблицы/06_Контроль_расчётов.json').read_text('utf-8'))
    prior=lookup_prior(ROOT/'01_QGIS')
    groups,coverage=compile_l4(ROOT,data,project,prior)
    save_layers(ROOT,project,groups)
    bb=previous_bb(ROOT,old['stats'])
    kab=kabans(prior,ROOT)
    categories=save_tables(ROOT,data,groups,coverage,kab,bb)
    district_csv(ROOT)
    (ROOT/'03_Таблицы/20_Контроль_Л2.3.json').write_text(json.dumps(
        dict(coverage_l4=coverage,bb=bb,quality=[(r['code'],r['n']) for r in data['quality']],qa_sha256=data['qa_hash'],
             source_s01_sha256=data['raw_hash']),ensure_ascii=False,indent=2),encoding='utf-8')
    print(coverage)
    if args.data_only:
        return
    layouts={key:project.layoutManager().layoutByName(LAYOUT_NAMES[key]) for key in ('L1','L2','L3')}
    assert all(layouts.values())
    adjust_districts(project,layouts)
    adjust_bb(project,layouts['L3'],bb,old['classes']['L3'])
    layouts['L4']=make_l4(project,ROOT,map_bases(layouts['L1']),groups,data)
    project.setTitle('НИР-3 · Казань · Л2.3 · Карты Л1–Л4')
    project.setFileName(str(ROOT/'01_QGIS/Казань_НИР3_Л1–Л4.qgz'))
    assert project.write()
    for key,layout in layouts.items():
        export_map(ROOT,key,layout)
    from report_l23 import create
    create(ROOT,data,groups,coverage,kab,bb,categories,old)

if __name__=='__main__':
    main()
