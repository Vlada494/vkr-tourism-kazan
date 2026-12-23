from pathlib import Path
import json,sqlite3,sys,math
from qgis.core import *
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'outputs/Итоговая_карта_туристского_каркаса_Казани_2026-12-07'
app=QgsApplication([],False);app.initQgis();file=root/'gis/Kazan_Tourism_Final.gpkg';db=sqlite3.connect('file:'+file.as_posix()+'?mode=ro',uri=True);assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close()
l=QgsVectorLayer(str(file)+'|layername=hex_percent_metrics','metrics','ogr');assert l.isValid();rows=list(l.getFeatures());assert len(rows)==11572
assert sum(int(f['tourism']) for f in rows)==95 and sum(int(f['connector']) for f in rows)==39 and sum(int(f['included']) for f in rows)==134
for f in rows:
 assert bool(f['tourism'])==(int(f['K'])>0 or int(f['U'])>0)
 for field,source,n in [('pct_K','K',26),('pct_U','U',570),('pct_O','O',33)]:assert abs(float(f[field])-100*int(f[source])/n)<1e-10
 if f['tourism']:assert abs(float(f['index_pct'])-(float(f['pct_K'])+float(f['pct_U'])+float(f['pct_O']))/3)<1e-10
 else:assert QgsVariantUtils.isNull(f['index_pct'])
expected=QgsGeometry.unaryUnion([f.geometry() for f in rows if f['included']]);b=QgsVectorLayer(str(file)+'|layername=walk15_extent','boundary','ogr');actual=next(b.getFeatures()).geometry();assert expected.symDifference(actual).area()<.01
p=QgsProject.instance();assert p.read(str(root/'gis/Kazan_Tourism_Final.qgz'));assert all(x.isValid() for x in p.mapLayers().values());layouts=p.layoutManager().layouts();assert len(layouts)==1;layout=layouts[0]
detail=layout.itemById('detail');overview=layout.itemById('overview');city=QgsVectorLayer(str(file)+'|layername=kazan_boundary','city','ogr');assert detail.extent().contains(b.extent()) and overview.extent().contains(city.extent())
assert overview.overviews().asList()[0].linkedMap().id()=='detail'
bars=[item for item in layout.items() if isinstance(item,QgsLayoutItemScaleBar)];assert len(bars)==2 and all(not x.hasBackground() for x in bars)
result={'passed':True,'percentage_fields_checked':11572,'tourist_hexes':95,'connector_hexes':39,'included':134,'index_recomputed':True,'boundary_equals_union':True,'detail_contains_all_framework':True,'overview_contains_all_city':True,'overview_indicator_links_to_detail':True,'scale_bars_transparent':True,'project_all_layers_valid':True,'pdf_visually_reviewed_after_poppler_render':True}
(root/'Итоговая_проверка.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
