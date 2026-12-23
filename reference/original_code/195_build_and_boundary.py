from pathlib import Path
import json,shutil
from collections import Counter
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
ROOT=Path(__file__).resolve().parents[1]/'outputs/Границы_К_И_У_2026-12-07'
ROOT.mkdir(parents=True,exist_ok=True);(ROOT/'gis').mkdir(exist_ok=True);(ROOT/'code').mkdir(exist_ok=True)
out=ROOT/'gis/Kazan_Tourism_Boundary.gpkg';assert not out.exists()
app=QgsApplication([],False);app.initQgis();p=QgsProject.instance();p.setCrs(QgsCoordinateReferenceSystem('EPSG:32639'))
src='C:/Users/Vlada/Desktop/вкр/Исходные данные/Транспортный слой/gis/Kazan_Transport.gpkg'
grid=QgsVectorLayer(src+'|layername=tourism_hex250_reference','grid','ogr');assert grid.isValid()
print('FIELDS',grid.fields().names(),flush=True)
assert all(k in grid.fields().names() for k in ['hex_id','K','U','O'])
tour=[];official=[];allrows=[];strict=[]
for f in grid.getFeatures():
 a={k:int(f[k] or 0) for k in ['K','U','O']};a['hex_id']=f['hex_id'];a['selected']=int(a['K']>0 and a['U']>0);a['strict_ku']=int(a['K']>0 and a['U']>0);a['status']='tourism' if a['selected'] else 'single_source' if a['K']>0 or a['U']>0 else 'official_only' if a['O']>0 else 'no_evidence';a['sources']=int(a['K']>0)+int(a['U']>0)+int(a['O']>0)
 row={'geom':QgsGeometry(f.geometry()),'a':a};allrows.append(row)
 if a['selected']:tour.append(row)
 elif a['status']=='official_only':official.append(row)
 if a['strict_ku']:strict.append(row)
index=QgsSpatialIndex();features={}
for i,row in enumerate(tour):
 f=QgsFeature();f.setId(i);f.setGeometry(row['geom']);index.addFeature(f);features[i]=f
neighbors={i:set() for i in features}
for i,f in features.items():
 for j in index.intersects(f.geometry().boundingBox()):
  if j<=i:continue
  a=f.geometry();b=features[j].geometry()
  if a.intersects(b) and a.intersection(b).length()>0.01:neighbors[i].add(j);neighbors[j].add(i)
components=[];remaining=set(features)
while remaining:
 start=min(remaining);remaining.remove(start);seen={start};todo=[start]
 while todo:
  for j in neighbors[todo.pop()]:
   if j in remaining:remaining.remove(j);seen.add(j);todo.append(j)
 components.append(sorted(seen))
components.sort(key=lambda c:(-len(c),min(tour[i]['a']['hex_id'] for i in c)))
comprows=[]
for n,ids in enumerate(components,1):
 geom=QgsGeometry.unaryUnion([tour[i]['geom'] for i in ids]);assert geom.isGeosValid()
 for i in ids:tour[i]['a']['component_id']=n
 comprows.append({'geom':geom,'a':dict(component_id=n,hex_count=len(ids),area_km2=geom.area()/1e6,k_cells=sum(tour[i]['a']['K']>0 for i in ids),u_cells=sum(tour[i]['a']['U']>0 for i in ids),ku_cells=sum(tour[i]['a']['strict_ku'] for i in ids))})
extent=QgsGeometry.unaryUnion([r['geom'] for r in tour]);assert extent.isGeosValid()
created={};stats={}
def save(key,title,rows,fields,typ='MultiPolygon'):
 l=QgsVectorLayer(typ+'?crs=EPSG:32639',title,'memory');pr=l.dataProvider();pr.addAttributes([QgsField(k,t) for k,t in fields]);l.updateFields()
 fs=[]
 for row in rows:
  f=QgsFeature(l.fields());g=QgsGeometry(row['geom']);g.convertToMultiType();f.setGeometry(g);f.setAttributes([row['a'].get(k) for k,t in fields]);fs.append(f)
 assert pr.addFeatures(fs)[0];l.updateExtents()
 op=QgsVectorFileWriter.SaveVectorOptions();op.driverName='GPKG';op.layerName=key;op.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if out.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 r=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(out),p.transformContext(),op);assert r[0]==QgsVectorFileWriter.NoError,r
 target=QgsVectorLayer(str(out)+'|layername='+key,title,'ogr');assert target.isValid();created[key]=target;stats[key]=target.featureCount();return target
fields=[('hex_id',QVariant.String)]+[(k,QVariant.Int) for k in ['K','U','O','selected','strict_ku','sources','component_id']]+[('status',QVariant.String)]
save('hex_all','Все гексагоны · К, У, О и статус',allrows,fields)
save('tourism_hex','Туристские ячейки · К > 0 И У > 0',tour,fields)
save('official_only_hex','Только официальное предложение · вне отбора',official,fields)
save('strict_ku_hex','Проверочный отбор · К > 0 И У > 0',strict,fields)
cf=[('component_id',QVariant.Int),('hex_count',QVariant.Int),('area_km2',QVariant.Double),('k_cells',QVariant.Int),('u_cells',QVariant.Int),('ku_cells',QVariant.Int)]
save('tourism_components','Связные группы туристских ячеек · общая сторона',comprows,cf)
save('tourism_extent','Граница туристского поля · объединение выбранных ячеек',[{'geom':extent,'a':dict(rule='K > 0 AND U > 0',hex_count=len(tour),area_km2=extent.area()/1e6)}],[('rule',QVariant.String),('hex_count',QVariant.Int),('area_km2',QVariant.Double)])
boundary=extent.convertToType(QgsWkbTypes.LineGeometry,True)
save('tourism_boundary_lines','Линии границы · включая внутренние кольца',[{'geom':boundary,'a':{'rule':'boundary of selected hex union'}}],[('rule',QVariant.String)],'MultiLineString')
city=QgsVectorLayer(src+'|layername=kazan_boundary','city','ogr')
save('kazan_boundary','Граница Казани',[{'geom':f.geometry(),'a':{'name':'Казань'}} for f in city.getFeatures()],[('name',QVariant.String)])
colors={'tourism_hex':'#4b886a','official_only_hex':'#d3ad6b','strict_ku_hex':'#3b6fa0','tourism_components':'#73998e'}
for key in ['tourism_boundary_lines','tourism_hex','official_only_hex','strict_ku_hex','tourism_components','tourism_extent','hex_all','kazan_boundary']:
 l=created[key]
 if key=='tourism_boundary_lines':l.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'#274f40','line_width':'0.45'}))
 else:l.renderer().setSymbol(QgsFillSymbol.createSimple({'color':colors.get(key,'transparent'),'outline_color':'#666666' if key=='kazan_boundary' else '#ffffff','outline_width':'0.25' if key=='kazan_boundary' else '0.1'}))
 l.setAbstract('Предварительный отбор по наличию свидетельств в коммерческих программах и отзывах. Не фактическая посещаемость. Связующие пути пока не включены.')
 p.addMapLayer(l);p.layerTreeRoot().findLayer(l.id()).setItemVisibilityChecked(key in {'tourism_hex','official_only_hex','tourism_boundary_lines','kazan_boundary'})
p.setFilePathStorage(Qgis.FilePathType.Relative);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(created['tourism_hex'].extent(),p.crs()));p.setTitle('Предварительная граница туристского поля · гексагоны · 07.12.2026');assert p.write(str(ROOT/'gis/Kazan_Tourism_Boundary.qgz'))
report={'date':'2026-12-07','rule':'K > 0 AND U > 0','unit':'existing 250 m hex grid; source release 2026-12-05','layers':stats,'selected_area_km2':extent.area()/1e6,'components':len(components),'component_sizes':[len(c) for c in components],'adjacency':'shared edge longer than 0.01 m; no corner-only connections','connecting_paths_included':False,'strict_ku_is_sensitivity_check':True,'official_only_excluded':True,'interpretation':'Evidence footprint at grid resolution, not observed tourist movement, not final transport-connected framework. No hull, buffer or filling gaps.'}
(ROOT/'Результат_расчёта.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'00_ПРОЧИТАТЬ.txt').write_text('ПРЕДВАРИТЕЛЬНЫЕ ГРАНИЦЫ ПО ГЕКСАГОНАМ. 07.12.2026\nОткрыть gis/Kazan_Tourism_Boundary.qgz. Данные: gis/Kazan_Tourism_Boundary.gpkg.\nПравило: К > 0 И У > 0. Официальное предложение само по себе не включает ячейку в отбор. Проверочный слой strict_ku_hex показывает более строгий отбор К > 0 И У > 0.\nЗелёные ячейки — выбранные; охристые — только официальное предложение. Линия показывает границу объединения выбранных ячеек с сохранением разрывов и отверстий. Слой components разделяет ячейки на группы по общей стороне.\nЭто граница выявленного туристского поля по имеющимся источникам, а не доказанное использование всей площади и не окончательная граница каркаса. Нулевые значения означают отсутствие свидетельств в выборках. Связующие пути и ячейки пока не добавлены. Прямые линии между ячейками не строились.\nИсходные частоты сохранены; ячейки не объединяются по близости, промежутки не заполняются. Число отзывов в нескольких ячейках нельзя складывать как число разных отзывов города.\nПлощадь относится к площади выбранных ячеек, а не к площади туристских объектов. Геометрии и исходная сетка не менялись. Поле component_id заполнено только для выбранных ячеек.\nВнешняя транспортная база: OSM на 03.11.2026. В этом расчёте транспорт не использован.\n',encoding='utf-8')
shutil.copy2(__file__,ROOT/'code'/Path(__file__).name)
print(json.dumps(report,ensure_ascii=False),flush=True)
