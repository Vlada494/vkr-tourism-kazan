from pathlib import Path
import zipfile, xml.etree.ElementTree as ET, sqlite3, collections, re
h=Path.home()
x=h/'Documents/Codex/2026-10-28/x20'
g=x/'work/nir3_review_maps'
b=h/'Documents/Codex/2026-11-11'
d=b/'qgis-1-qgis-250-2-3/outputs/NIR-3/01_QGIS/tourism_series.gpkg'
w=b/'3-barrena-herr-n-modrego-monforte/outputs/НИР-3_рабочие_файлы/02_QGIS/Основа.gpkg'
def connect(p):
    return sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)
def geom(b):
    return b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:]
def grid(db,t):
    return {h:geom(g) for h,g in db.execute(f'select hex_id,geom from "{t}"')}
with connect(g/'services/kazan_service_250m.gpkg') as db:
    base=grid(db,'service_hex_250')
for f,t in [(d,'hex_reference'),(d,'hex_metrics'),(w,'hex_reference')]:
    with connect(f) as db:
        new=grid(db,t)
        print(f.name,t,'same ids',base.keys()==new.keys(),'same wkb',sum(base[i]==new[i] for i in base.keys()&new.keys()))
        print(db.execute('select s.srs_id,s.srs_name,s.organization,s.organization_coordsys_id,substr(s.definition,1,220) from gpkg_contents c join gpkg_spatial_ref_sys s on c.srs_id=s.srs_id where c.table_name=?',(t,)).fetchone())
for p in [g/'heritage/registry.xlsx',g/'heritage/forming.xlsx']:
    with zipfile.ZipFile(p) as ar:
        root=ET.fromstring(ar.read('docProps/core.xml'))
        print(p.name,[(i.tag.split('}')[-1],i.text) for i in root if 'created' in i.tag or 'modified' in i.tag])
    import datetime
    print(datetime.datetime.fromtimestamp(p.stat().st_mtime))
doc=h/'Desktop/вкр/НИР3.docx'
with zipfile.ZipFile(doc) as ar:
    root=ET.fromstring(ar.read('word/document.xml'))
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
paras=[''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in root.findall('.//w:p',ns)]
for j in range(97,118):
    print(j,paras[j][:1100])
