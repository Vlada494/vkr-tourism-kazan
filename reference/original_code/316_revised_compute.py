from build import *
import sys,itertools
PRE=Path('outputs/NIR-3')
NEW=Path('outputs/NIR-3-revised')
GEO=NEW/'01_QGIS/tourism_series.gpkg'
TABLES=NEW/'02_Таблицы'
CORP=PRE/'02_Источники/Туристский_корпус_НИР3.sqlite'
INPUT=PRE/'01_QGIS/tourism_series.gpkg'
ACC='накопленный'
MOD='2024–2026'
NAR='2025–2026'
UND='недатированный'
TITLES={
    0:'Недостаточно сведений',1:'Только посещения',2:'Только предложение',3:'Посещения и предложение'
}
# Same destination when a venue contains several named buildings or exhibits.
FAMILY={
 'islam_museum':'kremlin','hermitage_museum':'kremlin','kreml_kazan':'kremlin_gate',
 'KZN_OFF_39496d6418d0':'zoo_generic','KZN_OFF_44c8ba7f60c1':'tatderevnya',
 'koltso':'tukay','tukay_square':'tukay','metro_tukay':'tukay',
 'giant_house':'baumana_attractions','illusion':'baumana_attractions',
 'KZN_OFF_526b981c5748':'kamal_old',
}
# Decisions refer to the exact evidence IDs, not to publication-level keywords.
DECISIONS={
 1:('исключено','Дом Ушковой назван ориентиром, действие относится к собору.'),
 5:('исключено','Движение к храму без подтверждения прибытия в этом фрагменте.'),
 12:('исключено','Посещение приписано Петру I, автор пересказывает историю.'),
 16:('исключено','Смешаны названия двух разных соборов; точное место не установлено.'),
 20:('переход','Объект служит началом перехода; само посещение не описано.'),
 22:('исключено','Посадка на причале у Чаши; это другой объект.'),
 32:('исключено','Посетили сквер перед дворцом, сам дворец — ориентир.'),
 40:('переход','Дошли до торгового центра для посадки в метро; посещение ТЦ не описано.'),
 57:('исключено','Гипотетический вид на объект из кабины колеса.'),
 59:('переход','Библиотека названа границей прогулки по набережной.'),
 71:('исключено','Северный вокзал отсутствует во фрагменте; действие относится к цирку.'),
 72:('исключено','Поездка на метро, а запись привязана к железнодорожному вокзалу.'),
 74:('исключено','Название ратуши смешано с монастырём; место неоднозначно.'),
 76:('исключено','В музей социалистического быта предлагают скидку; посещение не описано.'),
 83:('исключено','Не подтверждена локализация подъёма именно в башне; учтено в аудите.'),
 87:('подобъект','Описаны конкретные музеи, отдельная прогулка по улице не указана.'),
 90:('подобъект','Описано проживание в хостеле, улица служит адресом.'),
 91:('подобъект','Посещена столовая, улица служит адресом.'),
 94:('подобъект','Посещена столовая, улица служит адресом.'),
 96:('исключено','Это отвергнутый адрес пункта выдачи, автор посетил другой адрес.'),
 105:('исключено','Общее сравнение с Арбатом, прямое свидетельство отсутствует.'),
 106:('подобъект','Описан театр, улица служит адресом.'),
 112:('подобъект','Описано заведение на улице.'),
 120:('исключено','Посещение города, Кремль назван как оценка; есть отдельное прямое свидетельство.'),
 132:('переход','Движение в сторону Кремля, достижение цели не указано.'),
 137:('переход','Прогулка вокруг, пребывание на территории Кремля не указано.'),
 143:('исключено','Прогулка по набережной, Кремль — ориентир.'),
 147:('исключено','Объясняется вход в Кремль, эпизод посещения не описан.'),
 148:('переход','Обход стен снаружи без посещения территории.'),
 163:('исключено','Историческое сообщение о Петре I.'),
 177:('переход','Остановка транспорта, самостоятельный осмотр площади не описан.'),
 182:('исключено','Цель визита в Казань, факт посещения аквапарка во фрагменте не установлен.'),
}
OUTDOOR=set([4,14,21,24,25,28,29,30,31,37,48,79,82,115,123,125,138,149,161,164,174])
VISITOR='временный посетитель'

def read_inputs():
    src=ro(INPUT); cr=ro(CORP)
    mentions=read(src,'mention_register'); by_id={r['evidence_id']:r for r in mentions}
    episodes={r['id']:r for r in read(cr,'episode')}
    places={r['place_id']:r for r in read(src,'gazetteer')}
    offers=read(src,'program_position')
    platforms=sorted({r['site'] for r in read(cr,'publication') if r['source_status']=='included'})
    return src,cr,mentions,by_id,episodes,places,offers,platforms

def audit(by_id,episodes):
    checked={}
    for line in Path('work/direct_probe.txt').read_text(encoding='utf-8-sig').splitlines():
        n,ident,*_=line.split('|');n=int(n)
        default=('внешний осмотр / прибытие','Автор сообщает о прибытии к именованному объекту или его осмотре снаружи.') if n in OUTDOOR else ('посещение','Личное присутствие / действие на территории или внутри объекта.')
        status,reason=DECISIONS.get(n,default)
        checked[ident]=(status,reason)
    # The parks with named footprints can be evaluated as places without spreading visits over cells.
    for ident in ('dd1a908435f6f02c:M0008','0a67a4d8cc6d9235:M0024','3e2c2efc5927c8bc:M0001','5f8bca88ce4b985b:M0036','d06cca71799eebf8:M0026','e988795b125e0c83:M0023','e988795b125e0c83:M0038','4d6f04341c2eb006:M0043','d06cca71799eebf8:M0067','e988795b125e0c83:M0024'):
        checked[ident]=('посещение','Явное личное присутствие в именованном месте с широкой географией.')
    assert all(r['evidence_id'] in checked for r in by_id.values() if r['hex_id'] and r['visitor_role']==VISITOR and r['behavior']==DIRECT)
    result=[]
    for ident,(status,reason) in checked.items():
        r=by_id[ident]; ep=episodes.get(r['episode_id'],{})
        keep=status in ('посещение','внешний осмотр / прибытие')
        assert r['visitor_role']==VISITOR and r['behavior']==DIRECT
        result.append(dict(evidence_id=ident,publication_id=r['publication_id'],place_id=r['place_id'],hex_id=r['hex_id'],
            place_name=r['canonical_name'],platform=r['platform'],decision=status,reason=reason,in_visits=int(keep),
            date_start=r['date_start'],date_end=r['date_end'],period=r['time_slice'],date_basis=r['date_basis'],
            modern=int(ep.get('current_slice')=='внутри периода'),narrow=int(ep.get('sensitivity_slice')=='внутри периода'),
            source_url=r['source_url'],quote=r['quote']))
    return result

def origin_family(key,places):
    current=key
    for _ in range(10):
        n=FAMILY.get(current)
        if not n:
            parent=places.get(current,{}).get('parent_place_id')
            n=parent if parent and parent!='baumana' else current
        if n==current: return current
        current=n
    raise ValueError(key)

def components(keys,neighbors):
    left=set(keys);out=[]
    while left:
        seed=min(left);left.remove(seed);wave=[seed];seen=[]
        while wave:
            head=wave.pop();seen.append(head)
            nxt=left & neighbors[head]
            left-=nxt;wave.extend(sorted(nxt))
        out.append(sorted(seen))
    return sorted(out,key=lambda group:(-len(group),group[0]))

def spatial(gdb):
    grid=layer(gdb,'hex_reference')
    feats=list(grid.getFeatures())
    geoms={f['hex_id']:f.geometry() for f in feats}
    coords={(int(f['grid_col']),int(f['grid_row'])):f['hex_id'] for f in feats}
    vectors={f['hex_id']:(f['center_e'],f['center_n'],int(f['grid_col']),int(f['grid_row'])) for f in feats}
    return geoms,coords,vectors

def make_neighbors(geoms,coords,vectors,active):
    neighbors=defaultdict(set)
    for k in active:
        x,y,c,r=vectors[k]
        for dc,dr in itertools.product((-1,0,1),repeat=2):
            h=coords.get((c+dc,r+dr))
            if h and h!=k and h in active:
                X,Y,*_=vectors[h]
                if abs((x-X)**2+(y-Y)**2-250**2)>0.6: continue
                a=geoms[k]; b=geoms[h]
                # Require a common city-clipped edge, ignoring millimetric numerical offsets.
                if QgsGeometry(a.constGet().boundary()).intersection(b.buffer(.002,2)).length()>.05:
                    neighbors[k].add(h)
    return neighbors

def calculate(checked,offers,platforms):
    vis={x:defaultdict(dict) for x in (ACC,MOD,NAR,UND)}
    types=defaultdict(dict)
    for r in checked:
        if not r['hex_id'] or not r['in_visits']: continue
        h=r['hex_id'];p=r['publication_id']
        spans=[ACC]+([MOD] if r['modern'] else [])+([NAR] if r['narrow'] else [])+([UND] if r['period']==UND else [])
        for span in spans:
            vis[span][h][p]=r['platform']
        if r['decision']=='посещение':types[h][p]=r['platform']
    prop=defaultdict(lambda:defaultdict(set))
    for r in offers:
        if r['period']=='актуальный снимок' and r['hex_id']:
            prop[r['hex_id']][r['kind']].add(r['program_id'])
    return vis,prop,types

def run():
    src,cr,mentions,by_id,eps,places,offers,platforms=read_inputs()
    checked=audit(by_id,eps)
    vis,prop,interior=calculate(checked,offers,platforms)
    geoms,coords,vectors=spatial(INPUT)
    neighbors=make_neighbors(geoms,coords,vectors,set(vis[ACC]))
    print('Audited',len(checked),Counter(r['decision'] for r in checked))
    for period,rows in vis.items():
        print('slice',period,len(rows),len(set().union(*[set(x) for x in rows.values()])),sorted((k,len(v)) for k,v in rows.items() if period in (MOD,NAR)))
    print('counts',Counter(map(len,vis[ACC].values())))
    for span,vs in [(ACC,vis[ACC]),(MOD,vis[MOD]),(NAR,vis[NAR]),('без осмотра снаружи',interior)]:
        for omit in ['']+platforms:
            counts={h:sum(s!=omit for s in rs.values()) for h,rs in vs.items()}
            for minimum in (1,2,3,4,5,8):
                group=components([h for h,n in counts.items() if n>=minimum and h in prop],neighbors)
                if not omit or minimum==2:
                    print(span,omit,minimum,[len(c) for c in group],group[0] if group else [])
    fam=defaultdict(dict);curr=defaultdict(dict); fam_p=defaultdict(lambda:defaultdict(set))
    for r in checked:
        if r['in_visits'] and r['place_id'] and (r['hex_id'] or places[r['place_id']]['geometry_type']=='территория'):
            key=origin_family(r['place_id'],places);fam[key][r['publication_id']]=r['platform']
            if r['modern']: curr[key][r['publication_id']]=r['platform']
    for o in offers:
        if o['period']=='актуальный снимок' and o['place_id']:
            fam_p[origin_family(o['place_id'],places)][o['kind']].add(o['program_id'])
    print('nodes')
    for k,p in sorted(fam.items(),key=lambda row:-len(row[1])):
        if len(p)>=2:
            print(k,places.get(k,{}).get('canonical_name',k),len(p),Counter(p.values()),len(curr[k]),{s:len(v) for s,v in fam_p[k].items()})
    print('proposed')
    for pid, key_a,key_b in [('O45','water_riviera','chasha'),('O44','syuyumbike','farmers'),('O44','farmers','kremlin_bank')]:
        print([(x['program_order'],x['place_id'],x['source_url']) for x in offers if x['version_id']==pid+'@live' and x['place_id'] in (key_a,key_b)])
    return checked,vis,prop,interior

if __name__=='__main__':
    app=QgsApplication([],False);app.initQgis();run()
