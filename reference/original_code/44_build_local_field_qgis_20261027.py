import hashlib,json,os,shutil,sqlite3,sys,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
from qgis.core import (QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFillSymbol,
 QgsGraduatedSymbolRenderer,QgsLayerTreeModel,QgsLayoutExporter,QgsLayoutItemLabel,QgsLayoutItemMap,QgsLayoutItemShape,
 QgsLayoutPoint,QgsLayoutSize,QgsLineSymbol,QgsMapThemeCollection,QgsMarkerSymbol,QgsPointXY,QgsPrintLayout,QgsProject,
 QgsRectangle,QgsReferencedRectangle,QgsRendererRange,QgsVectorFileWriter,QgsVectorLayer,QgsPalLayerSettings,QgsTextFormat,QgsTextBufferSettings,QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtGui import QColor,QFont,QFontDatabase
from package_tourism_index_portably_20261027 import make_portable
sys.stdout.reconfigure(encoding='utf-8');B=Path(__file__).resolve().parents[1];W=B/'work/local_field_20261027';O=W/'deliverables'
M=json.loads((O/'Методика_и_результаты_локального_поля.json').read_text(encoding='utf-8'));S=W/'source_before_local.qgz';DERIVED=O/'Локальное_поле_Казань.gpkg';Q=W/'Казань_НИР3_все_результаты.qgz'
a=QgsApplication([],False);a.initQgis()
for font in ('arial.ttf','arialbd.ttf'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
p=QgsProject.instance();assert p.read(str(S));old_ids=set(p.mapLayers());old_layouts={l.name() for l in p.layoutManager().layouts()}
root=p.layerTreeRoot();full=next(l for l in p.mapLayers().values() if isinstance(l,QgsVectorLayer) and '|layername=hex_tourism_counts' in l.source());oldG=Path(full.source().split('|')[0]);assert oldG.exists()
for n in root.children():n.setExpanded(False)
# Keep the new permanent GeoPackage as a second attachment inside the same QGZ.
# This preserves the original tourist database byte-for-byte.
G=Path(p.createAttachedFile('kazan_local_field_20261027.gpkg'));shutil.copy2(DERIVED,G)
with sqlite3.connect(G) as db:assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
local=root.insertGroup(0,'Локальное поле — три источника отдельно');groups={};layers={};main={}
for i,(s,label) in enumerate((('survey','Опрос — 73 человека'),('interview','Интервью — 6 случаев'),('mental_map','Ментальные карты — 3 участника'))):
 groups[s]=local.addGroup(label);groups[s].setExpanded(s=='survey')
audit=local.addGroup('Основания, геокодирование и состав выборок');audit.setExpanded(False)
aliases={'hex_id':'Идентификатор гексагона','sample_n':'Человек в исходной группе','respond_n':'Разных участников, назвавших привязанные места',
 'places_n':'Разных мест в привязке','pt_resp_n':'Участников — объекты с опорной точкой','ln_resp_n':'Участников — протяжённые места (участок не уточнён)',
 'everyday_n':'Повседневное использование — участников','familiar_n':'Знакомые места — участников','leisure_n':'Прогулки, отдых, встречи — участников',
 'comfort_n':'Явная положительная оценка — участников','discomf_n':'Неприятные эмоции — участников','avoid_n':'Избегают — участников',
 'guest_n':'Рекомендуют гостям — участников','crowding_n':'Переполненность туристами — участников','conflict_n':'Прямой туристический дискомфорт — участников',
 'sensitive_n':'Не хотят повышения популярности — участников','own_n':'Явно своё — участников','alien_n':'Явно отчуждение — участников',
 'place_name':'Нормализованное название','case_ids':'Анонимные коды участников','geo_source':'Источник координат / геометрии','geo_method':'Способ привязки',
 'geo_note':'Точность и ограничения привязки','place_names':'Названные места','quote':'Исходный фрагмент','locator':'Ячейка, абзац или подпись на карте','themes':'Коды тем','evidence_id':'Идентификатор основания'}
palettes={'green':['#E4F1EC','#B8DCCF','#7EBEA7','#438F77','#1F604E'],
 'red':['#FBE6E1','#F2BAAB','#DF8875','#BF594E','#8E302E'],
 'blue':['#E6EEF8','#BCD0ED','#87ADD8','#5286BD','#2F5E93']}
def graduated(layer,field,source,palette):
 vmax=max((float(f[field]) for f in layer.getFeatures() if f[field] is not None),default=1)
 if source=='survey':bounds=[(1,1),(2,3),(4,7),(8,15),(16,max(16,vmax))]
 else:bounds=[(n,n) for n in range(1,int(vmax)+1)]
 ranges=[]
 for j,(lo,hi) in enumerate(bounds):
  color=palettes[palette][min(4,round(j*4/max(1,len(bounds)-1)))];symbol=QgsFillSymbol.createSimple({'color':color,'outline_color':'#6F8B82','outline_width':'.08'});symbol.setOpacity(.83)
  ranges.append(QgsRendererRange(lo,hi,symbol,str(lo) if lo==hi else str(lo)+'–'+str(int(hi))))
 layer.setRenderer(QgsGraduatedSymbolRenderer(field,ranges))
def add(table,title,group,subset='',field=None,source=None,palette='green',visible=False):
 l=QgsVectorLayer(str(G)+'|layername='+table,title,'ogr');assert l.isValid(),table
 if subset:assert l.setSubsetString(subset)
 if field:graduated(l,field,source,palette)
 elif l.geometryType()==0:l.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#176C68','outline_color':'white','outline_width':'.2','size':'2'}))
 elif l.geometryType()==1:l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#4A7B98','line_width':'.65'}))
 elif l.geometryType()==2:l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'228,191,118,35','outline_color':'#B38E54','outline_width':'.4','outline_style':'dash'}))
 for name,alias in aliases.items():
  j=l.fields().indexFromName(name)
  if j>=0:l.setFieldAlias(j,alias)
 if field:l.setMapTipTemplate('<b>[% "hex_id" %]</b><br>'+aliases.get(field,field)+': [% "'+field+'" %]<br>Объекты с точкой: [% "pt_resp_n" %]; протяжённые места: [% "ln_resp_n" %]<br>[% "place_names" %]<br><i>Привязка упоминаний места, не подсчёт людей на местности.</i>')
 else:l.setMapTipTemplate('<b>[% "place_name" %]</b><br>Разных участников: [% "respond_n" %]<br>[% "geo_note" %]')
 p.addMapLayer(l,False);node=group.addLayer(l);node.setExpanded(False);node.setItemVisibilityChecked(visible);layers[l.id()]=l
 return l
thematic=[('leisure_n','Прогулки, отдых и встречи','green'),('everyday_n','Повседневное использование','green'),
 ('comfort_n','Явная положительная оценка','green'),('discomf_n','Неприятные эмоции','red'),('avoid_n','Избегаемые места','red'),
 ('guest_n','Рекомендуемые гостям места','blue'),('crowding_n','Переполненность туристами','red'),
 ('conflict_n','Прямой туристический дискомфорт','red'),('sensitive_n','Нежелательное усиление популярности','red'),
 ('own_n','Явная идентификация с местом — своё','green'),('alien_n','Явное отчуждение — чужое','red')]
for s in groups:
 g=groups[s];table='local_'+s+'_hex';main[s]=add(table,'Повторяемость упоминаний — разные участники',g,field='respond_n',source=s,visible=s=='survey')
 for field,title,palette in thematic:
  if M['sources'][s]['theme_positive_hexes'][field]:add(table+'__'+field,title+' — только ячейки со значением > 0',g,field=field,source=s,palette=palette)
 details=g.addGroup('Объекты, улицы и крупные территории');details.setExpanded(False)
 for suffix,title in [('places','Именованные объекты — опорные точки'),('lines','Улицы и набережные — протяжённые упоминания'),('areas','Районы целиком — вне расчёта по ячейкам')]:
  l=add('local_'+s+'_'+suffix,title,details);assert l.featureCount()>0
for table,title in [('local_coded_evidence','Реестр кодированных упоминаний — все основания'),('local_geocoding_review','Неоднозначные привязки, широкие территории и внешние направления'),
 ('local_unparsed_units','Ответы без выделенного названия — для содержательной проверки'),('local_reported_connections','Связи между местами — таблица, без вымышленных дорог'),
 ('local_survey_cases','Состав опроса — 73 включены, 1 исключена'),('local_method','Методика и ограничения локального поля')]:add(table,title,audit)
add('local_survey_preferences','Причины симпатии к местам — ответы на уровне списка',audit)
context=QgsVectorLayer(str(oldG)+'|layername=official_objects','Ориентиры для макетов локального поля','ogr');assert context.isValid()
context.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'255,255,255,0','outline_style':'no','size':'.01'}))
fmt=QgsTextFormat();fmt.setFont(QFont('Arial',9));fmt.setSize(9);fmt.setColor(QColor('#263B41'));buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.8);buf.setColor(QColor('white'));fmt.setBuffer(buf)
lab=QgsPalLayerSettings();lab.setFormat(fmt);lab.isExpression=True;lab.fieldName='CASE WHEN "object_name" = \'Музей-заповедник «Казанский Кремль»\' THEN \'Кремль\' WHEN "object_name" = \'Парк им.Горького\' THEN \'Парк Горького\' WHEN "object_name" = \'Набережная озера Кабан\' THEN \'Нижний Кабан\' WHEN "object_name" = \'Центр семьи Казан\' THEN \'Чаша\' WHEN "object_name" = \'Национальная библиотека Республики Татарстан\' THEN \'Нац. библиотека\' ELSE NULL END'
context.setLabeling(QgsVectorLayerSimpleLabeling(lab));context.setLabelsEnabled(True);p.addMapLayer(context,False);audit.addLayer(context).setItemVisibilityChecked(False);layers[context.id()]=context
streets=next(l for l in p.mapLayers().values() if isinstance(l,QgsVectorLayer) and '|layername=osm_context_streets' in l.source())
basemap=next(l for l in p.mapLayers().values() if l.providerType()=='wms' and 'tile.openstreetmap.org' in l.source())
boundary=next(l for l in p.mapLayers().values() if isinstance(l,QgsVectorLayer) and '|layername=framework_working_boundary' in l.source())
# Save selectable source-specific map themes; old project themes and layouts are preserved.
model=QgsLayerTreeModel(root)
for l in p.mapLayers().values():
 n=root.findLayer(l.id())
 if n:n.setItemVisibilityChecked(l in (full,streets,boundary,basemap))
full.setOpacity(.20)
for s in groups:
 for x in main:root.findLayer(main[x].id()).setItemVisibilityChecked(x==s)
 p.mapThemeCollection().insert('Локальное поле — '+{'survey':'опрос','interview':'интервью','mental_map':'ментальные карты'}[s],QgsMapThemeCollection.createThemeFromCurrentState(root,model))
for s in groups:root.findLayer(main[s].id()).setItemVisibilityChecked(s=='survey')
crs=QgsCoordinateReferenceSystem(32639);tr=QgsCoordinateTransform(QgsCoordinateReferenceSystem(4326),crs,p)
extent=tr.transformBoundingBox(QgsRectangle(49.052,55.749,49.190,55.840));p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,crs))
maps=O/'Карты';maps.mkdir(exist_ok=True)
def label(layout,x,y,w,h,text,size=10,bold=False,color='#263B41'):
 l=QgsLayoutItemLabel(layout);l.setText(text);l.setFont(QFont('Arial',size,QFont.Bold if bold else QFont.Normal));l.setFontColor(QColor(color));layout.addLayoutItem(l);l.attemptMove(QgsLayoutPoint(x,y));l.attemptResize(QgsLayoutSize(w,h));return l
mapnames={'survey':'Опрос жителей','interview':'Глубинные интервью','mental_map':'Ментальные карты'}
for s in groups:
 layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Локальное поле — '+mapnames[s]);layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(420,297));layout.renderContext().setDpi(160)
 label(layout,10,6,400,13,'КАЗАНЬ | ЛОКАЛЬНОЕ ПОЛЕ',23,True,'#176C68')
 n=M['sources'][s]['sample_n'];word='участника' if n%10 in (2,3,4) and n%100 not in (12,13,14) else 'участников'
 label(layout,10,21,400,11,mapnames[s]+' · '+str(n)+' '+word+' · повторяемость упоминаний мест',13)
 mapitem=QgsLayoutItemMap(layout);layout.addLayoutItem(mapitem);mapitem.attemptMove(QgsLayoutPoint(10,37));mapitem.attemptResize(QgsLayoutSize(292,234));mapitem.setCrs(crs);mapitem.setLayers([context,boundary,main[s],streets,full]);mapitem.setKeepLayerSet(True);mapitem.setFrameEnabled(True);mapitem.zoomToExtent(extent)
 label(layout,309,38,100,14,'Назвали привязанные места',12,True)
 label(layout,309,51,100,12,'Разных участников в ячейке',10)
 ranges=main[s].renderer().ranges()
 for j,r in enumerate(ranges):
  box=QgsLayoutItemShape(layout);box.setShapeType(QgsLayoutItemShape.Rectangle);box.setSymbol(QgsFillSymbol.createSimple({'color':r.symbol().color().name(),'outline_color':'#6F8B82','outline_width':'.1'}));layout.addLayoutItem(box);box.attemptMove(QgsLayoutPoint(310,66+j*9));box.attemptResize(QgsLayoutSize(9,6));label(layout,322,64+j*9,75,9,r.label(),11)
 y=70+len(ranges)*9
 st=M['sources'][s]
 label(layout,309,y,101,48,'Точки объектов: '+str(st['point_places'])+'\nУлицы / берега: '+str(st['linear_places'])+'\nЯчейки с привязками: '+str(st['positive_hexes'])+'\nКонтур: туристский каркас',10)
 label(layout,309,163,100,11,'Весь город: обзор покрытия',10,True)
 inset=QgsLayoutItemMap(layout);layout.addLayoutItem(inset);inset.attemptMove(QgsLayoutPoint(309,177));inset.attemptResize(QgsLayoutSize(100,72));inset.setCrs(crs);inset.setLayers([boundary,main[s],full]);inset.setKeepLayerSet(True);inset.setFrameEnabled(True);inset.zoomToExtent(full.extent())
 label(layout,309,252,100,20,'Сетка 500 м · EPSG:32639\nСвязи мест — отдельная таблица',9)
 label(layout,10,275,400,17,'Центральная часть показана крупнее. Линейное упоминание относится к названной улице / берегу, а не доказывает посещение каждого участка.\nТочки — опоры объектов; крупные районы и неоднозначные ответы в расчёт ячеек не включены. Геометрии: © OpenStreetMap contributors · 27.10.2026',9)
 p.layoutManager().addLayout(layout);settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=160
 assert QgsLayoutExporter(layout).exportToImage(str(maps/('Локальное_поле_'+s+'.png')),settings)==QgsLayoutExporter.Success
assert old_ids<=set(p.mapLayers());assert old_layouts<={l.name() for l in p.layoutManager().layouts()}
with sqlite3.connect(G) as db:assert db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]==0
p.setFileName(str(Q));assert p.write()
with zipfile.ZipFile(Q) as z:files={n:z.read(n) for n in z.namelist()}
qname=next(n for n in files if n.endswith('.qgs'));names=[n for n in files if n.endswith('.gpkg')];assert len(names)==2
x=ET.fromstring(files[qname]);changed=0
for node in x.iter():
 for gname in names:
  if node.text and gname in node.text and '|layername=' in node.text:node.text='attachment:'+gname+node.text[node.text.index('|layername='):];changed+=1
  for key,value in list(node.attrib.items()):
   if gname in value and '|layername=' in value:node.set(key,'attachment:'+gname+value[value.index('|layername='):]);changed+=1
files[qname]=b'<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">\n'+ET.tostring(x,encoding='utf-8')
temp=Q.with_suffix('.portable.qgz')
with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
 for name,data in files.items():z.writestr(name,data)
os.replace(temp,Q)
info={'project':str(Q),'layers':len(p.mapLayers()),'layouts':len(p.layoutManager().layouts()),'old_layers_preserved':len(old_ids),'new_layers':len(layers),'portable_references_fixed':changed}
(O/'Сборка_QGIS.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(info,ensure_ascii=False))
p.clear();a.exitQgis()
