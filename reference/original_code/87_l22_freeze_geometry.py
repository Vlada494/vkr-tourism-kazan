"""Сохраняет геометрию проверенных объектов из снимков OSM API 0.6."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

DIR=Path('work/l22_osm')
DEST=Path('outputs/NIR3_LOCAL_STAGE2_2/04_Код/Источники/geometry_l22.geojson')
LAW='https://rais.tatarstan.ru/file/laws/laws/laws_470641.pdf'
SPECS=[
    ('L1_e8eed6b2e866','2133461','Авиастроительный район'),
    ('L1_757ef9d320b6','2133462','Вахитовский район'),
    ('L1_75a587a07fdf','2133463','Кировский район'),
    ('L1_6e18812fba47','2133464','Московский район'),
    ('L1_17e87ef3d4f4','2133465','Ново-Савиновский район'),
    ('L1_01aa165b78be','2133466','Приволжский район'),
    ('L1_60cf60300d22','2133467','Советский район'),
]

def tags(element):
    return {t.get('k'):t.get('v') for t in element.findall('tag')}

def node_refs(way):
    return [n.get('ref') for n in way.findall('nd')]

def assemble_rings(ways):
    pending=[node_refs(w) for w in ways]
    rings=[]
    while pending:
        ring=pending.pop(0)
        while ring[0]!=ring[-1]:
            possible=[i for i,refs in enumerate(pending) if ring[-1] in (refs[0],refs[-1])]
            assert len(possible)==1,(ring[-1],possible)
            refs=pending.pop(possible[0])
            ring+=(refs if ring[-1]==refs[0] else refs[::-1])[1:]
        rings.append(ring)
    return rings

def feature(pid,name,element,xml,rings,ways,official,reason):
    nodes={n.get('id'):[float(n.get('lon')),float(n.get('lat'))] for n in xml.findall('node')}
    polygons=[[[nodes[n] for n in ring]] for ring in rings]
    oid=f'{element.tag}/{element.get("id")}'
    return {'type':'Feature','properties':{'place_id':pid,'name':name,'osm_id':oid,
        'version':int(element.get('version')),'edited_utc':element.get('timestamp'),
        'source':f'https://www.openstreetmap.org/{oid}',
        'api':f'https://api.openstreetmap.org/api/0.6/{oid}/full',
        'reference':official,'note':reason,'members':','.join(f'{w.get("id")}@{w.get("version")}' for w in ways)},
        'geometry':{'type':'MultiPolygon','coordinates':polygons}}

features=[]
for pid,oid,name in SPECS:
    xml=ET.parse(DIR/f'{oid}.osm')
    rel=xml.find(f'relation[@id="{oid}"]')
    values=tags(rel)
    assert (values['name'],values['boundary'],values['admin_level'])==(name,'administrative','9')
    members=rel.findall('member')
    assert all(m.get('type')=='way' and m.get('role')=='outer' for m in members)
    ways=[xml.find(f'way[@id="{m.get("ref")}"]') for m in members]
    features.append(feature(pid,name,rel,xml,assemble_rings(ways),ways,LAW,
        'Контур одноимённого внутригородского района OSM. Названия и расположение сверены с картой-схемой в законе РТ.'))

for pid,xml_name,oid,name,tag,official,reason in [
    ('arsk_cemetery','arsk','944170929','Арское кладбище',('landuse','cemetery'),
     'https://cemetery.kzn.ru/cemeteries/8','Именованный контур кладбища OSM с прямой ссылкой на муниципальную карточку.'),
    ('tukay_square','tukay','572416599','Площадь Тукая',('place','square'),None,
     'Именованный контур площади OSM. В выгрузке площадь отдельно от станции метро, остановок и сквера.')]:
    xml=ET.parse(DIR/f'{xml_name}.osm')
    way=xml.find(f'way[@id="{oid}"]')
    assert tags(way)['name']==name and tags(way)[tag[0]]==tag[1]
    features.append(feature(pid,name,way,xml,assemble_rings([way]),[way],official,reason))

DEST.write_text(json.dumps({'type':'FeatureCollection','attribution':'© OpenStreetMap contributors',
    'features':features},ensure_ascii=False,indent=2),encoding='utf-8')
print([(f['properties']['name'],len(f['geometry']['coordinates'])) for f in features])
