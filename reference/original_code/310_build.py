from pathlib import Path
import sqlite3,json,re,csv,hashlib,shutil
from collections import Counter,defaultdict
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
from osgeo import ogr
ROOT=Path.home()/'Documents/Codex'
STAGE=ROOT/'2026-11-11/3-barrena-herr-n-modrego-monforte/outputs/НИР-3_рабочие_файлы'
CORPUS=ROOT/'2026-11-11/file-d-d0-98-d0-a2/outputs/Туристский_корпус_НИР3.sqlite'
OLD=ROOT/'2026-10-28/x20/work'
LOCAL=Path('D:/ИТМО/НИР-3/QGIS/Данные/Локальное_поле/Локальное_поле_Казань.gpkg')
ORIGINAL=Path('D:/ИТМО/НИР-3/QGIS/Казань_НИР3_все_результаты.qgz')
BASE=STAGE/'02_QGIS/Основа.gpkg'
CONTEXT=OLD/'four_maps/Картографическая основа Казани.gpkg'
TARGET=Path('outputs/NIR-3')
GPKG=TARGET/'01_QGIS/tourism_series.gpkg'
DB=TARGET/'02_Источники/Туристский_корпус_НИР3.sqlite'
TABS=TARGET/'03_Таблицы'
MAPS=TARGET/'04_Атлас'
SNAP='2026-11-11'
VISITOR='временный посетитель'
UNKNOWN='не установлена'
LINK='привязано'
WIDE='широкая география'
AMB='неоднозначно'
OUT='вне территории'
NO='пространственных сведений недостаточно'
DIRECT='посещение'
OBSERVED={DIRECT,'наблюдение','прохождение / проезд'}
CRS=QgsCoordinateReferenceSystem('EPSG:32639')
WGS=QgsCoordinateReferenceSystem('EPSG:4326')

def norm(s): return ' '.join(re.findall(r'\w+', (s or '').casefold().replace('ё','е')))
def j(s): return json.dumps(s,ensure_ascii=False,sort_keys=True)
def ro(path):
    d=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    d.row_factory=sqlite3.Row
    return d
def read(d,table): return [dict(r) for r in d.execute('SELECT * FROM '+table)]
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def layer(path,name):
    v=QgsVectorLayer(str(path.resolve())+'|layername='+name,name,'ogr')
    assert v.isValid(),(path,name)
    return v
def qgeom(b):
    g=QgsGeometry()
    if b:
        offset=8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]
        g.fromWkb(b[offset:])
    return g
def from_json(value,transform):
    og=ogr.CreateGeometryFromJson(j(value))
    geom=QgsGeometry(); geom.fromWkb(bytes(og.ExportToWkb()))
    geom.transform(transform)
    return geom
def table(db,name,rows):
    if not rows: return
    fields=list(rows[0]); types={}
    for k in fields:
        s=[r[k] for r in rows if r[k] is not None]
        types[k]='INTEGER' if s and all(isinstance(v,int) for v in s) else 'REAL' if s and all(isinstance(v,(float,int)) for v in s) else 'TEXT'
    db.execute(f'CREATE TABLE {name}(fid INTEGER PRIMARY KEY, '+','.join(f'"{k}" {types[k]}' for k in fields)+')')
    db.executemany(f'INSERT INTO {name}('+','.join(f'"{k}"' for k in fields)+') VALUES ('+','.join('?' for k in fields)+')',[tuple(r[k] for k in fields) for r in rows])
    db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description) VALUES (?,'attributes',?,'')",(name,name))
def write_csv(path,rows):
    if not rows: return
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';'); w.writeheader(); w.writerows(rows)
def write_layer(v,name,project,trans=None):
    opt=QgsVectorFileWriter.SaveVectorOptions()
    opt.layerName=name;opt.driverName='GPKG';opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    if trans: opt.ct=trans
    code,msg,*_=QgsVectorFileWriter.writeAsVectorFormatV3(v,str(GPKG.resolve()),project.transformContext(),opt)
    assert code==QgsVectorFileWriter.NoError,(name,msg)
def save_layer(name,wkb,rows,project,example=None):
    sample=example or rows[0][1]; fields=list(sample)
    mem=QgsVectorLayer(wkb+'?crs=EPSG:32639',name,'memory')
    mem.dataProvider().addAttributes([QgsField(k,QVariant.Int if isinstance(sample[k],int) else QVariant.String) for k in fields])
    mem.updateFields(); features=[]
    for geom,row in rows:
        f=QgsFeature(mem.fields())
        if geom and not geom.isEmpty():
            geom=QgsGeometry(geom)
            if wkb.startswith('Multi'): geom.convertToMultiType()
            f.setGeometry(geom)
        f.setAttributes([row.get(k) for k in fields]);features.append(f)
    ok,_=mem.dataProvider().addFeatures(features);assert ok,name
    write_layer(mem,name,project)
    assert layer(GPKG,name).featureCount()==len(features)

AREA_IDS={'kremlin':'relation/14454789','blacklake':'way/40371211','victorypark':'way/40579472','hermitage_garden':'way/82176829','kazanmillennium':'relation/3873061','uram':'way/850489927','zoo':'relation/19456000','zambezi':'relation/20451615','water_riviera':'way/63205420','tatderevnya':'way/289023257','bogorod':'way/889405856','tinchurin_park':'way/81652828'}
AREA_NAMES={'парк черное озеро':'way/40371211','парк победы':'way/40579472','сад эрмитаж':'way/82176829','горкинско ометьевский лес':'way/450098289','парк тысячелетия':'relation/3873061','парк сосновая роща':'way/41459503','лядской сад':'way/81512367','лядский сад':'way/81512367','сад фукса':'way/82899027','парк им петрова':'way/71415149'}
SYNONYMS={
 'музей заповедник казанский кремль':'kremlin','кремль':'kremlin','казанско богородицкий монастырь':'bogorod','богородицкий монастырь':'bogorod',
 'старотатарская слобода':'st_slaboda','центр семьи казан':'chasha','загс чаша':'chasha','чаша':'chasha',
 'театр экият':'ekiyat','татарский государственный театр кукол экият':'ekiyat','вселенский храм':'allreligions',
 'туган авылым':'tatderevnya','молодежный экстрим парк урам':'uram','татарская деревня туган авылым':'tatderevnya',
 'улица кремлевская':'kreml_street','улица петербургская':'petersburg','протока булак':'bulak','булак':'bulak','ак барс арена':'akbars',
 'казанский федеральный университет':'kfu','губернаторский дворец':'pres_palace','спасская башня':'spass_tower',
 'парк им горького':'gorky','цпкио им горького':'gorky','парк горького':'gorky','парк имени горького':'gorky',
 'татарский государственный академический театр имени галиасгара камала старое здание':'kamal_old',
 'татарский государственный академический театр им галиасгара камала':'kamal_new',
 'театр камала старое здание':'kamal_old','театр камала новое здание':'kamal_new',
 'остров град свияжск':'island_springs','раифский богородицкий монастырь':'raifa_ext',
}
PARENTS={
 **dict.fromkeys('kulsharif syuyumbike annunciation spass_tower pres_palace natural islam_museum cannon hermitage_museum tainitskaya'.split(),'kremlin'),
 **dict.fromkeys('water_riviera hotel_riviera wheel'.split(),'rivera'),
 **dict.fromkeys('mardzhani nurulla tatar_estate chakchak'.split(),'st_slaboda'),
 **dict.fromkeys('carriage cat zero_km bell_tower epiphany'.split(),'baumana'),'bogorod_cathedral':'bogorod','islam_museum':'kulsharif','zoo':'zoo_generic','zambezi':'zoo_generic',
}
HISTORY={
 'kamal_old':('1987','2025','До переезда — театр Камала. С 2025 года площадка театра Тинчурина.','https://go.kzn.ru/places/tatarskii-gosudarstvennyi-teatr-dramy-i-komedii-im-karima-tincurina'),
 'zambezi':('2019-12-21',None,'Отдельная новая территория зооботсада; тестовое открытие.','https://go.kzn.ru/articles/eshhe-odin-povod-posetit-kazan-v-zoobotsad-privezli-dvux-aziatskix-slonov'),
 'KZN_OFF_526b981c5748':('2025',None,'Площадка театра Тинчурина в прежнем здании театра Камала, ул. Татарстан, 1.','https://go.kzn.ru/places/tatarskii-gosudarstvennyi-teatr-dramy-i-komedii-im-karima-tincurina'),
 'kamal_new':('2025',None,'Новое здание театра Камала, ул. Хади Такташа, 74.','https://go.kzn.ru/places/tatarskii-gosudarstvennyi-akademiceskii-teatr-imeni-galiasgara-kamala-novoe-zdanie'),
 'library':('2020',None,'Библиотека в бывшем НКЦ.','https://go.kzn.ru/places/nacionalnaia-biblioteka-respubliki-tatarstan'),
 'KZN_OFF_caa616caf72d':(None,'2020','Дом Ушковой, бывшее здание библиотеки. В 2020 году библиотека переехала.','https://go.kzn.ru/places/dom-uskovoi'),
 'ekiyat':('2012-03-01',None,'Новое здание театра кукол на Петербургской.','https://uslugi.tatarstan.ru/organization/news/144'),
 'ekiyat_old':(None,'2012-03-01','Прежняя площадка в здании церкви Сошествия Святого Духа.','https://kpfu.ru/portal/ias_utils.file_download?p_file=F524758706%2F_red._.IFTE2020ch.2..itog.7.06.pdf&p_table_id=4'),
}
FORCE_WIDE=set('kremlin st_slaboda zoo zambezi krylay bogorod rivera tatderevnya kfu blue_lakes sukon_area staro_arakchino admiral kaban kaban_bank kazanmillennium gorky victorypark blacklake hermitage_garden uram svobody tukay_square millennium_square lenin_garden water_riviera zoo_generic'.split())
def broad(name,key=''):
    n=norm(name)
    if key in FORCE_WIDE: return 'территория / комплекс'
    if n.startswith(('центр семьи','центр бокса','центр гребных','центр гимнастики','центр современн','центр эрмитаж','гостиница','ресторан','храм','кинотеатр','дом ','памятник','аквапарк','библиотека','остановка','клиника','станция метро','павильон')): return None
    if re.search(r'\b(улица|переулок|проспект|набережная|дамба|мост|бульвар|река|канал|протока|шоссе|тракт)\b',n): return 'протяжённое место'
    if n in {'казань','центр','центр казани','исторический центр','город','татарстан','республика татарстан','центр города'}: return 'город / неопределённый район'
    if re.search(r'\b(парк|сквер|район|слобода|озеро|озера|лес|роща|площадь|зооботсад|зоопарк|сад|территория|пойма|водохранилище|массив|лесопарк|урочище|ансамбль|комплекс|поселок|остров|акватория|меандры)\b',n): return 'территория / комплекс'
    return None
def kind_for(name,key,geokind):
    if broad(name,key): return broad(name,key)
    if geokind in ('линия','территория'): return geokind
    for kind,pat in [('религиозный объект','мечеть|храм|церковь|собор|часовня'),('музей / выставка','музей|галерея|выставочн'),('театр','театр'),('питание','кафе|столовая|ресторан|кондитер'),('размещение','отель|гостиница|хостел'),('транспорт','вокзал|станция|остановка|метро|порт'),('архитектурный объект','дворец|башня|дом|усадьба|ратуша|пассаж|здани'),('памятник','памятник|скульптура|монумент'),('торговля','рынок|торговый|трк|тц'),('развлечения / спорт','аквапарк|стадион|арена|ипподром|колесо обозрения')]:
        if re.search(pat,norm(name)): return kind
    return 'именованное место'
def phase(key,e,ep,pub):
    txt=norm(e['proof']); begin=ep.get('start_date'); end=ep.get('end_date'); published=pub['publication_date']
    if key=='kamal_unspecified':
        if re.search('новое здание|новый театр|хади такташа',txt): return 'kamal_new'
        if re.search('старое здание|старый театр|татарстан 1|парусник',txt) or (published and published<'2025-01-01'): return 'kamal_old'
    if key=='library':
        if re.search('ушковой|кремлевская 33|старое здание библиотеки',txt) or (published and published<'2020-01-01') or (end and end<'2020-01-01'): return 'KZN_OFF_caa616caf72d'
        if not (re.search('пушкина 86|нкц|новое здание|набережн',txt) or (begin and begin>='2021-01-01')): return 'library_unspecified'
    if key=='ekiyat':
        if re.search('сошествия святого духа|старое здание',txt) or (published and published<'2012-03-01') or (end and end<'2012-03-01'): return 'ekiyat_old'
        if not (re.search('замок|замка|петербургск|новое здание|сказочный дворец|сказочный театр',txt) or (begin and begin>='2012-03-01')): return 'ekiyat_unspecified'
    if key=='zoo':
        if 'замбези' in txt: return 'zambezi'
        if not (re.search('старый зоопарк|старого зоопарка|историческая территория|хади такташа 112',txt) or (published and published<'2019-01-01')): return 'zoo_generic'
    return key

def build(project):
    from evidence_work import build_themes,build_routes
    for folder in (GPKG.parent,DB.parent,TABS,MAPS): folder.mkdir(parents=True,exist_ok=True)
    for f in (GPKG,DB):
        if f.exists(): f.unlink()
    shutil.copyfile(BASE,GPKG); shutil.copyfile(CORPUS,DB)
    cr=ro(DB); trans=QgsCoordinateTransform(WGS,CRS,project)
    grid=layer(GPKG,'hex_reference')
    grid_rows={f.id():(f['hex_id'],f.geometry()) for f in grid.getFeatures()}
    grid_ids={key:g for key,g in grid_rows.values()}
    index=QgsSpatialIndex(grid.getFeatures())
    boundary=next(layer(GPKG,'kazan_boundary').getFeatures()).geometry()
    def hex_of(g):
        ids=sorted(grid_rows[i][0] for i in index.intersects(g.boundingBox()) if grid_rows[i][1].intersects(g))
        return ids[0] if len(ids)==1 else None

    corpus_places={r['id']:r for r in read(cr,'place')}
    names={k:v['canonical_name'] for k,v in corpus_places.items()}
    names.update(ekiyat_old='Прежняя площадка театра кукол «Экият»',ekiyat_unspecified='Театр кукол «Экият» (здание не уточнено)',library_unspecified='Национальная библиотека РТ (здание не уточнено)',zoo_generic='Казанский зооботсад (площадка не уточнена)')
    ext={k for k,r in corpus_places.items() if r['scope'].startswith('вне')}
    ambiguous={k for k,r in corpus_places.items() if r['scope'].startswith('точка или')}|{'ekiyat_unspecified','library_unspecified'}
    normalized=defaultdict(set)
    for key,name in names.items(): normalized[norm(name)].add(key)
    def name_key(name):
        n=norm(name)
        if n in SYNONYMS: return SYNONYMS[n]
        matches=normalized[n]
        return next(iter(matches)) if len(matches)==1 else None
    def add_name(key,name):
        if key not in names:
            names[key]=name; normalized[norm(name)].add(key)
        return key
    objs=read(cr,'program_object_reference'); objkey={}
    for o in sorted(objs,key=lambda r:r['official_or_commercial']!='official'):
        raw=json.loads(o['source_row_json'])
        key=name_key(o['name']) or objkey.get(raw.get('shared_official_object_id')) or o['id']
        objkey[o['id']]=add_name(key,o['name'])
        if o['scope'].startswith('outside'): ext.add(key)
    assert all(key in names for key in SYNONYMS.values())
    versions={r['id']:r for r in read(cr,'program_version')}
    programs={r['id']:r for r in read(cr,'program')}
    stops=read(cr,'program_stop')
    for row in stops:
        key=objkey.get(row['program_object_id']) or name_key(row['original_name']) or row['place_id']
        if not key and row['portal_item_id'] and row['original_name']:
            key=add_name('PORTAL_'+row['portal_item_id'],row['original_name'])
        if not key and row['version_id']=='C12@live':
            key=add_name('C12_DEPARTURE',row['original_name'])
        row['resolved_place']=key
    for i,line in enumerate(Path('work/commercial.psv').read_text(encoding='utf-8-sig').splitlines(),1):
        if not line or line.startswith('#'): continue
        pid,key,role,raw,source,note=line.split('|')
        if key and key not in names: key=name_key(raw) or add_name(key,raw)
        stops.append(dict(id=f'{pid}@live:V{i:03}',version_id=f'{pid}@live',original_name=raw,resolved_place=key or None,
            source_position=None,source_position_kind='объект описания, порядок не установлен',role_in_program=role,
            source_ref=source,context=note,portal_item_id=None,program_object_id=None))

    refs=defaultdict(list); geoms={}
    def add_geom(key,g,src,ref,accuracy,priority):
        if g.isEmpty() or not g.isGeosValid(): return
        typ={Qgis.GeometryType.Point:'точка',Qgis.GeometryType.Line:'линия',Qgis.GeometryType.Polygon:'территория'}.get(g.type())
        if not typ or typ=='точка' and broad(names[key],key): return
        refs[key].append((src,ref,typ,accuracy))
        if key not in geoms or priority>geoms[key][4]: geoms[key]=(g,typ,src,ref,priority,accuracy)
    for r in read(cr,'place_geometry_reference'):
        add_geom(r['place_id'],qgeom(r['gpkg_geometry']),r['source_ref'],f"{r['source_layer']}:{r['source_fid']}",
            'опорная точка именованного объекта' if r['source_layer'].endswith('point') else 'контур / ось именованного места',30)
    for o in objs:
        raw=json.loads(o['source_row_json']); src=raw.get('coordinate_evidence') or raw.get('coordinate_source')
        if src and o['lon'] is not None and o['lat'] is not None and raw.get('coordinate_review') not in ('1',1):
            g=QgsGeometry.fromPointXY(trans.transform(QgsPointXY(o['lon'],o['lat'])))
            add_geom(objkey[o['id']],g,src,o['id'],'опорная точка из сверенного реестра',25)
    osm=json.loads(Path('work/osm_areas.json').read_text(encoding='utf-8'))
    osm_by_id={a['osm']:a for a in osm}; osm_named=defaultdict(list)
    for a in osm:
        t=a['tags']
        if t.get('leisure') not in ('park','garden','nature_reserve') and t.get('boundary') not in ('administrative','protected_area') and t.get('place')!='square' and t.get('tourism')!='zoo': continue
        for n in set(t.get(f,'') for f in ('name','name:ru','official_name')):
            if n: osm_named[norm(n)].append(a['osm'])
    for key,n in names.items():
        m=norm(n); hits=osm_named[m]
        oid=AREA_IDS.get(key) or AREA_NAMES.get(m) or (hits[0] if broad(n,key) and len(hits)==1 else None)
        if oid:
            g=from_json(osm_by_id[oid]['geometry'],trans)
            if boundary.intersects(g): add_geom(key,g,'https://www.openstreetmap.org/'+oid,'локальный снимок OSM PBF','граница именованной территории',40)
    with ro(LOCAL) as loc:
        for t in ('local_survey_areas','local_survey_lines','local_interview_lines'):
            for r in read(loc,t):
                key=name_key(r['place_name'])
                if key and key not in geoms and 'географ' not in r['geo_method'].casefold():
                    add_geom(key,qgeom(r['geom']),r['geo_source'],f"{t}:{r['fid']}",'архивная геометрия именованного места',20)
    for key,n in names.items():
        compact={'дом к фукса':'way/251795812','концертный зал крк пирамида':'way/91641075'}
        if norm(n) in compact and key not in geoms:
            oid=compact[norm(n)]
            add_geom(key,from_json(osm_by_id[oid]['geometry'],trans),'https://www.openstreetmap.org/'+oid,'совпадение объекта и адреса; сохранённый OSM PBF','границы здания; положение внутри не установлено',50)
    named_lines=defaultdict(list)
    for f in layer(CONTEXT,'osm_context_streets').getFeatures():
        if f['name']!=NULL and f['name']:
            named_lines[norm(f['name'])].append((f.geometry(),f['osm_way_id']))
    for key,n in names.items():
        if key in geoms and key!='kreml_street': continue
        if broad(n,key)!='протяжённое место': continue
        k=norm(n); options=[k]
        if k.startswith('улица '): options.append(k[6:]+' улица')
        if k.endswith(' улица'): options.append('улица '+k[:-6])
        match=next((named_lines[n] for n in options if named_lines[n]),[])
        if match:
            g=QgsGeometry.collectGeometry([item[0] for item in match])
            add_geom(key,g,'OpenStreetMap / osm_context_streets','way/'+', way/'.join(str(item[1]) for item in match),'ось одноимённых сегментов',43)

    def location(key):
        if not key: return NO,None
        if key in ext: return OUT,None
        if key in ambiguous: return AMB,None
        if key in geoms:
            g,typ,*_=geoms[key]
            if not boundary.intersects(g): return OUT,None
            if typ=='точка':
                h=hex_of(g)
                return (LINK,h) if h else (AMB,None)
            if typ=='территория' and not broad(names[key],key):
                h=hex_of(g.pointOnSurface())
                if h and grid_ids[h].contains(g): return LINK,h
            return WIDE,None
        if broad(names[key],key): return WIDE,None
        return NO,None
    locations={k:location(k) for k in names}
    aliases=defaultdict(set); raw_aliases=[]
    def add_alias(k,raw,kind,rid):
        if k and raw:
            aliases[k].add(raw); raw_aliases.append(dict(place_id=k,original_name=raw,source_type=kind,record_id=rid))
    pubs={x['id']:x for x in read(cr,'publication')}; eps={x['id']:x for x in read(cr,'episode')}
    ambiguity=defaultdict(set)
    for r in read(cr,'ambiguity'): ambiguity[r['evidence_id']].add(r['category'])
    rows=[]; evidence_by_id={}
    for e in read(cr,'evidence'):
        pub=pubs[e['publication_id']]; ep=eps.get(e['episode_id'],{})
        key=phase(e['place_id'],e,ep,pub); status,h=locations.get(key,(NO,None))
        if not key and ambiguity[e['id']]-{'название вне словаря','атрибуция действия','датировка','покрытие словаря'}: status=AMB
        if not key and status==NO and broad(e['original_name']): status=WIDE
        add_alias(key,e['original_name'],'публикация',e['id'])
        date=ep.get('current_slice')
        time='современный датированный' if date=='внутри периода' else 'недатированный' if date in (None,'без календарной датировки') else 'архивный датированный' if date=='вне периода' else 'дата пересекает границу'
        row=dict(evidence_id=e['id'],publication_id=e['publication_id'],fragment_id=e['fragment_id'],episode_id=e['episode_id'],source_place_id=e['place_id'],place_id=key,
            original_name=e['original_name'],canonical_name=names.get(key),status=status,hex_id=h,visitor_role=ep.get('visitor_role',UNKNOWN),
            behavior=e['character'],time_slice=time,date_start=ep.get('start_date'),date_end=ep.get('end_date'),date_basis=ep.get('time_basis'),date_precision=ep.get('precision'),role_basis=ep.get('role_basis'),
            publication_date=pub['publication_date'],platform=pub['site'],source_url=pub['url'],quote=e['proof'],cue=e['cue'],method=e['method'],
            ambiguity='; '.join(sorted(ambiguity[e['id']])),weight=1 if h else None,allocation='одна ячейка геометрии объекта' if h else None)
        rows.append(row); evidence_by_id[e['id']]=row

    offer=[]
    for s in stops:
        v=versions[s['version_id']]; p=programs[v['program_id']]; key=s['resolved_place']
        state,h=locations.get(key,(NO,None))
        if not key:
            if s['original_name']=='набережная': state=AMB
            elif broad(s['original_name']): state=WIDE
        period='архив' if v['version_date']!=SNAP or 'архивная' in v['status'] else 'сезонная карточка вне сезона' if 'вне сезона' in v['status'] else 'актуальный снимок'
        kind='официальное' if p['source_kind'].startswith('официаль') else 'коммерческое'
        offer.append(dict(stop_id=s['id'],program_id=p['id'],version_id=v['id'],kind=kind,period=period,snapshot_date=v['version_date'],program_title=v['title'],
            program_status=v['status'],program_order=s['source_position'],position_basis=s['source_position_kind'],role_in_program=s['role_in_program'],
            original_name=s['original_name'],place_id=key,canonical_name=names.get(key),status=state,hex_id=h,source_url=v['source_url'],source_ref=s['source_ref'],
            context=s['context'],original_object_id=s['program_object_id'],portal_item_id=s['portal_item_id'],weight=1 if h else None))
        add_alias(key,s['original_name'],'программа',s['id'])
    for o in objs: add_alias(objkey[o['id']],o['name'],'реестр объектов',o['id'])
    place_rows=[]; gp=defaultdict(list); g_src=[]
    for key,name in sorted(names.items()):
        state,h=locations[key]; start,end,function,hist=HISTORY.get(key,(None,None,None,None))
        g,typ,source,ref,_,accuracy=geoms.get(key,(None,'нет',None,None,None,None))
        row=dict(place_id=key,canonical_name=name,original_aliases=j(sorted(aliases[key])),type=kind_for(name,key,typ),parent_place_id=PARENTS.get(key),
            geometry_type=typ,geometry_source=source,geometry_ref=ref,precision=accuracy,hex_id=h,status=state,
            verification='геометрия имеет сохранённый источник' if g else 'геометрия / версия требует уточнения',
            same_site_place_id={'kamal_old':'KZN_OFF_526b981c5748','KZN_OFF_526b981c5748':'kamal_old'}.get(key),valid_from=start,valid_to=end,function_note=function,history_source=hist,corpus_alias_patterns=corpus_places.get(key,{}).get('alias_patterns_json'))
        place_rows.append(row)
        if g: gp[typ].append((g,row))
        for s,reference,geom_type,a in refs[key]:
            g_src.append(dict(place_id=key,source=s,record=reference,geometry_type=geom_type,precision=a,selected=int(source==s and ref==reference)))
    print('Геокодирование',Counter(r['status'] for r in rows),Counter(r['status'] for r in offer),flush=True)
    aggregate(project,cr,pubs,eps,grid_ids,grid_rows,index,boundary,trans,geoms,place_rows,gp,g_src,raw_aliases,rows,evidence_by_id,offer)

def aggregate(project,cr,pubs,eps,grid,grid_rows,index,boundary,trans,geoms,places,gp,provenance,aliases,rows,by_id,offer):
    from evidence_work import build_themes,build_routes
    exp=defaultdict(set)
    for r in rows:
        if r['status']==LINK:
            for sl in ('накопленный',r['time_slice']):
                exp[(r['hex_id'],r['visitor_role'],sl,r['behavior'],r['publication_id'])].add(r['evidence_id'])
    exp_records=[dict(hex_id=h,visitor_role=role,time_slice=sl,behavior=typ,publication_id=pid,evidence_ids=j(sorted(ids)))
                for (h,role,sl,typ,pid),ids in sorted(exp.items())]
    exp_counts=Counter((h,role,sl,typ) for h,role,sl,typ,pid in exp)
    counts=[dict(hex_id=h,visitor_role=role,time_slice=sl,behavior=typ,publications=n) for (h,role,sl,typ),n in sorted(exp_counts.items())]
    vis=defaultdict(set); modern=defaultdict(set); undated=defaultdict(set); strict=defaultdict(set)
    unknown=defaultdict(set); other=defaultdict(set); experience=defaultdict(set)
    for (h,role,sl,typ,pid),ids in exp.items():
        if sl=='накопленный':
            if role==UNKNOWN and typ in OBSERVED: unknown[h].add(pid)
            if role==VISITOR and typ!=DIRECT and typ in OBSERVED: other[h].add(pid)
            if role==VISITOR and typ in OBSERVED: experience[h].add(pid)
        if role==VISITOR and typ==DIRECT:
            if sl=='накопленный': vis[h].add(pid)
            if sl=='современный датированный':
                modern[h].add(pid)
                if any(eps[by_id[eid]['episode_id']]['sensitivity_slice']=='внутри периода' for eid in ids): strict[h].add(pid)
            if sl=='недатированный': undated[h].add(pid)
    off='официальное'; com='коммерческое'; cur='актуальный снимок'; hist='архив'
    offer_count=defaultdict(set); offer_objects=defaultdict(set); offer_records=[]
    for r in offer:
        h=r['hex_id']
        if h:
            k=(h,r['kind'],r['period'])
            offer_count[k].add(r['program_id']); offer_objects[k].add(r['place_id'])
            offer_records.append({k:r[k] for k in ('hex_id','kind','period','program_id','version_id','stop_id','place_id','role_in_program','source_url')})
    def category(h):
        return int(bool(vis[h]))+2*int(bool(offer_count[h,off,cur]))+4*int(bool(offer_count[h,com,cur]))
    components=[]; component={}; support=set(vis)
    while support:
        queue=[min(support)]; support.remove(queue[0]); done=[]
        while queue:
            h=queue.pop(); done.append(h); g=grid[h]
            for f in index.intersects(g.boundingBox()):
                nh,ng=grid_rows[f]
                if nh in support and g.distance(ng)<0.002 and QgsGeometry(g.constGet().boundary()).intersection(ng.buffer(0.002,2)).length()>0.1:
                    support.remove(nh); queue.append(nh)
        g=QgsGeometry.unaryUnion([grid[h] for h in done]); n=len(components)+1
        components.append((g,dict(component_id=n,cell_n=len(done),hex_ids=j(sorted(done)),rule='смежность по ребру; только ячейки прямых посещений')))
        component.update({h:n for h in done})
    sites=sorted({r['site'] for r in pubs.values() if r['source_status']=='included'})
    nodes=[]; nodes_list=[]
    for h,ids in sorted(vis.items()):
        if len(ids)<3: continue
        sample=Counter(pubs[pid]['site'] for pid in ids); leave=min(len(ids)-sample[s] for s in sites)
        row=dict(hex_id=h,publications=len(ids),threshold_3=int(len(ids)>=3),threshold_5=int(len(ids)>=5),threshold_8=int(len(ids)>=8),
                 min_leave_site_out=leave,stable=int(len(ids)>=5 and leave>=3),platform_counts=j(dict(sample)),publication_ids=j(sorted(ids)))
        nodes_list.append(row)
        if row['stable']: nodes.append((grid[h].pointOnSurface(),row))
    node_set={r['hex_id'] for _,r in nodes}
    themes=build_themes(cr,by_id,pubs)
    t_count=defaultdict(set); t_code=defaultdict(set)
    for r in themes:
        if r['hex_id'] and r['in_panel']:
            t_count[r['hex_id'],r['kind']].add(r['publication_id'])
            t_code[r['hex_id'],r['kind'],r['code']].add(r['publication_id'])
    wide_counts=defaultdict(set); wide_themes=defaultdict(set)
    for r in rows:
        if r['status']==WIDE and r['place_id']:
            for sl in ('накопленный',r['time_slice']):
                wide_counts[r['place_id'],r['visitor_role'],sl,r['behavior']].add(r['publication_id'])
    wide_records=[dict(place_id=k,visitor_role=role,time_slice=sl,behavior=behavior,publications=len(ids),publication_ids=j(sorted(ids)))
                  for (k,role,sl,behavior),ids in sorted(wide_counts.items())]
    for r in themes:
        if r['verified'] and r['place_id']:
            wide_themes[r['place_id'],r['kind'],r['code'],r['visitor_role'],r['status']].add(r['publication_id'])
    place_themes=[dict(place_id=k,kind=kind,code=code,visitor_role=role,status=status,publications=len(ids),publication_ids=j(sorted(ids)))
                  for (k,kind,code,role,status),ids in sorted(wide_themes.items())]
    themes_by_code=[dict(hex_id=h,kind=kind,code=code,publications=len(ids),publication_ids=j(sorted(ids))) for (h,kind,code),ids in sorted(t_code.items())]
    metrics=[]; count_geo=[]
    for h in sorted(grid):
        row=dict(hex_id=h,official_n=len(offer_count[h,off,cur]),commercial_n=len(offer_count[h,com,cur]),
           official_places=len(offer_objects[h,off,cur]),commercial_places=len(offer_objects[h,com,cur]),
           official_archive_n=len(offer_count[h,off,hist]),commercial_archive_n=len(offer_count[h,com,hist]),
           commercial_seasonal_n=len(offer_count[h,com,'сезонная карточка вне сезона']),
           visits_all=len(vis[h]),visits_modern=len(modern[h]),visits_undated=len(undated[h]),visits_strict=len(strict[h]),
           visitor_experience=len(experience[h]),visitor_other=len(other[h]),unknown_role=len(unknown[h]),
           t3_class=category(h),component_id=component.get(h),stable_node=int(h in node_set),
           scenarios=len(t_count[h,'сценарий']),qualities=len(t_count[h,'качество']),problems=len(t_count[h,'проблема']))
        metrics.append(row); count_geo.append((grid[h],row))
    line_features,routes=build_routes(cr,geoms,by_id,pubs,trans,boundary)
    coverage=[]; coverage_keys={r['place_id'] for r in rows+offer if r['status']==WIDE}
    for key in sorted(coverage_keys & geoms.keys()):
        g,typ,*_=geoms[key]
        if typ=='точка': continue
        for fid in index.intersects(g.boundingBox()):
            h,cell=grid_rows[fid]
            if not cell.intersects(g): continue
            inter=cell.intersection(g); val=inter.area() if typ=='территория' else inter.length()
            if val>0.0001:
                coverage.append(dict(place_id=key,hex_id=h,intersection=val,units='м²' if typ=='территория' else 'м',rule='географический охват упоминания'))
    wide_offer=defaultdict(set)
    for r in offer:
        if r['status']==WIDE and r['period']==cur:
            wide_offer[r['place_id'],r['kind']].add(r['program_id'])
    for typ,wkb,name in [('точка','MultiPoint','places_points'),('линия','MultiLineString','places_lines'),('территория','MultiPolygon','places_areas')]:
        enriched=[]
        for g,r in gp[typ]:
            key=r['place_id']
            row=dict(r,wide_visits=len(wide_counts[key,VISITOR,'накопленный',DIRECT]),wide_official=len(wide_offer[key,off]),wide_commercial=len(wide_offer[key,com]))
            for code,field in [('сценарий','wide_scenario'),('качество','wide_quality'),('проблема','wide_problem')]:
                row[field]=len({t['publication_id'] for t in themes if t['place_id']==key and t['verified'] and t['visitor_role']==VISITOR and t['kind']==code and t['status']==WIDE})
            enriched.append((g,row))
        save_layer(name,wkb,enriched,project)
    save_layer('hex_metrics','MultiPolygon',count_geo,project,dict(metrics[0],component_id=0))
    save_layer('experience_contour','MultiPolygon',components,project)
    save_layer('concentration_nodes','Point',nodes,project,nodes_list[0])
    save_layer('documented_segments','MultiLineString',line_features,project,routes[0])
    for name in ('osm_context_streets','barrier_water'):
        v=layer(CONTEXT,name)
        write_layer(v,name,project,QgsCoordinateTransform(v.crs(),CRS,project) if v.crs()!=CRS else None)
    sources=inventory(cr)
    data={
        'gazetteer':('Справочник_мест',places),'place_alias':('Варианты_названий',aliases),'geometry_provenance':('Источники_геометрии',provenance),
        'mention_register':('Упоминания_и_статусы',rows),'program_position':('Позиции_программ',offer),'hex_experience':('Опыт_по_ролям_времени_типам',counts),
        'hex_experience_records':('Публикации_по_ячейкам',exp_records),'hex_offer_records':('Программы_по_ячейкам',offer_records),
        'wide_experience':('Опыт_по_протяжённым_местам',wide_records),'place_theme_code':('Темы_по_местам',place_themes),
        'place_coverage_hex':('Географический_охват_мест',coverage),'themes_evidence':('Свидетельства_сценариев_и_восприятия',themes),'hex_theme_code':('Темы_по_ячейкам',themes_by_code),
        'node_sensitivity':('Устойчивость_узлов',nodes_list),'route_evidence':('Участки_маршрутов',routes),'source_manifest':('Реестр_источников',sources),
        'program_checks':('Проверка_карточек',read(cr,'offer_check'))
    }
    with sqlite3.connect(GPKG) as db:
        for name,(label,rs) in data.items(): table(db,name,rs)
        for name,k in [('gazetteer','place_id'),('mention_register','evidence_id'),('program_position','stop_id'),('hex_metrics','hex_id')]:
            db.execute(f'CREATE UNIQUE INDEX "unique_{name}" ON "{name}"("{k}")')
        for name,k in [('mention_register','hex_id'),('mention_register','place_id'),('program_position','hex_id'),('program_position','place_id'),('hex_experience_records','hex_id'),('hex_offer_records','hex_id'),('themes_evidence','hex_id')]:
            db.execute(f'CREATE INDEX "ix_{name}_{k}" ON "{name}"("{k}")')
    write_csv(TABS/'Показатели_по_hex_id.csv',metrics)
    for name,rs in data.values(): write_csv(TABS/(name+'.csv'),rs)
    stats=dict(grid=len(grid),places=len(places),place_status=Counter(r['status'] for r in places),mention_status=Counter(r['status'] for r in rows),
               offer_status=Counter(r['status'] for r in offer),cell_nonzero={k:sum(bool(r[k]) for r in metrics) for k in list(metrics[0])[1:]},
               visitor_publications={k:len(set().union(*v.values())) for k,v in [('all',vis),('modern',modern),('undated',undated),('unknown',unknown)]},
               components=len(components),stable_nodes=len(nodes),thresholds={str(n):sum(r['publications']>=n for r in nodes_list) for n in (3,5,8)},
               theme_status=Counter(r['kind']+' | '+r['status'] for r in themes),route_types=Counter(r['status'] for r in routes),
               classes=Counter(str(r['t3_class']) for r in metrics))
    (TARGET/'05_Проверка.json').write_text(j(stats),encoding='utf-8')
    print(j(stats),flush=True)

def inventory(cr):
    data=[
        (ORIGINAL,'Исходный проект QGIS и ранняя серия'),
        (STAGE/'02_QGIS/Казань_НИР3_рабочая.qgz','Рабочая версия прежнего проекта'),
        (BASE,'Исходная сетка 250 м и граница, перенесены с исходными геометриями и ID'),
        (CORPUS,'База второго этапа, полностью сохранена в папке 02_Источники'),
        (STAGE/'04_база/НИР3_база.sqlite','База первого этапа; происхождение отзывов, маршрутов и локального корпуса'),
        (OLD/'nir3_gazetteer.gpkg','Архивный реестр исходных геометрий'),
        (OLD/'kazan_nir3_reviews570.gpkg','Исходные геометрии именованных мест, без прежних частот'),
        (CONTEXT,'Картографическая основа — улицы и вода'),
        (LOCAL,'Сохранённые геометрии районов и улиц'),
        (OLD/'nir3_review_maps/services/tatarstan_republic.osm.pbf','Сохранённый OSM-снимок — контуры парков, комплекса Кремля и др.'),
    ]
    rows=[dict(path=str(p),purpose=why,bytes=p.stat().st_size,sha256=sha(p),status='прочитан') for p,why in data]
    for r in read(cr,'route_source_file'):
        p=Path(r['path']); status=('SHA-256 совпадает' if sha(p)==r['sha256'] else 'изменён после второго этапа') if p.exists() else 'не найден'
        rows.append(dict(path=str(p),purpose=f"{r['format']}; точек {r['n_points']}; линий {r['n_lines']}; {r['line_disposition']}",
                         bytes=p.stat().st_size if p.exists() else None,sha256=r['sha256'],status=status))
    return rows

if __name__=='__main__':
    app=QgsApplication([],False); app.initQgis()
    project=QgsProject.instance(); project.setCrs(CRS)
    build(project)




