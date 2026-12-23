"""Сверка геометрий и сборка геоданных Л2.1 в PyQGIS."""
import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsFeatureRequest,
    QgsField,QgsGeometry,QgsPointXY,QgsProject,QgsRectangle,QgsVectorFileWriter,
    QgsVectorLayer,QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant

CRS=QgsCoordinateReferenceSystem("EPSG:32639")
SHAPES={0:("point","MultiPoint","Точка"),1:("line","MultiLineString","Линия"),2:("area","MultiPolygon","Территория")}
PANELS=("L1","AX","AY")
CONTEXT_LAYERS=("streets","waterways","water","settlement","green","buildings")
PROMENADE="L1_dd47752dfe56"
KABAN_OFFICIAL="https://parkikazani.ru/park/naberezhnaya-ozera-kaban/"
SLOBODA_OFFICIAL="https://go.kzn.ru/places/staro-tatarskaia-sloboda"
OSM="https://www.openstreetmap.org/"
SELECTED_POLYGONS={
    "gorky":("green",[(45,"way/56255060","парк Горького")],"Именованный полигон парка в подложке проекта."),
    "uritsky":("green",[(18507,"relation/14172354","Парк Урицкого")],"Именованный полигон парка в подложке проекта."),
    "german_switzerland":("green",[(24834,"relation/18117598","Русско-Немецкая Швейцария")],"Контур одноимённого урочища из подложки."),
    "blue_lakes":("water",[(81,"way/72455654","Малое Голубое озеро"),(83,"way/72526146","Большое Голубое озеро"),
                            (683,"way/354119861","Проточное озеро")],
        "Три контура водоёмов как один объект. Частота относится к группе. https://go.kzn.ru/excursions/ekskursiia-k-volsebnym-golubym-ozeram"),
    "kaban":("water",[(1900,"relation/3974315","Нижний Кабан")],"Выбран только контур Нижнего Кабана. Обобщённый «Кабан» остаётся без привязки."),
    "L1_518cafeb552f":("green",[(5615,"way/386686309","Бульвар Белые цветы")],"Именованный контур бульвара. Суммарная частота относится к территории."),
}
# Только совпавшие именованные заведения и станция. Числа прежнего корпуса
# не используются. Точки предназначены для представления объекта целиком.
EARLIER_POINTS={
    "L1_ed09cffa59dd":(5,"artcenter"),"gorkipark_mall":(17,"gorkipark_mall"),
    "L1_c28597c35994":(26,"kgasu"),"korston":(28,"korston"),"L1_aa29e8297330":(38,"mega"),
    "metro_dubrav":(40,"metro_dubrav"),"L1_2a39c159a0a2":(42,"metro_kozya"),
    "parkhouse":(53,"parkhouse"),"L1_7f478625abab":(61,"salt"),
}
STREETS={
    "L1_3d70b1ca0880":("улица Карла Маркса",(378500,6183400,385200,6187300)),
    "L1_948fee6e14fc":("улица Горького",(379200,6183800,384600,6186400)),
    "L1_7bf5069d6e6a":("Чистопольская улица",(378000,6186200,387600,6190500)),
    "L1_d1b2198d488c":("улица Декабристов",(375800,6184900,382800,6193200)),
    "L1_c0e770de78f0":("улица Муштари",(379200,6183000,384000,6186400)),
}
LABELS={
    "blacklake":"Чёрное озеро","baumana":"Ул. Баумана",PROMENADE:"Набережная Кабана","kazan_mall":"KazanMall",
    "gorky":"Парк Горького","gorkomet":"Горкинско-Ометьевский лес","profsoyuznaya":"Ул. Профсоюзная",
    "victorypark":"Парк Победы","uritsky":"Парк Урицкого","kremlin":"Казанский Кремль",
    "kremlin_bank":"Кремлёвская набережная","chasha":"Центр семьи «Казан»",
    "blue_lakes":"Голубые озёра","allreligions":"Храм всех религий","lyadsky":"Лядской сад",
    "german_switzerland":"Русско-Немецкая Швейцария","uram":"Парк «Урам»",
    "L1_518cafeb552f":"Бульвар «Белые цветы»","L1_868484cf08b8":"Театр кукол «Экият»",
    "L1_b7332cc7a450":"Национальная библиотека","L1_3d70b1ca0880":"Ул. Карла Маркса",
    "hermitage_garden":"Сад «Эрмитаж»",
}

def canonical(s):
    return " ".join(re.findall(r"\w+",s.casefold().replace("ё","е")))

def layer(path,table):
    v=QgsVectorLayer(f"{path}|layername={table}",table,"ogr")
    assert v.isValid(),(path,table)
    return v

def feat(v,fid):
    r=v.getFeature(int(fid))
    assert r.isValid() and not r.geometry().isEmpty(),(v.name(),fid)
    return r

def multipart(items,kind):
    if len(items)==1:
        geom=QgsGeometry(items[0])
    else:
        geom=QgsGeometry.collectGeometry(items)
    assert geom.type()==kind and not geom.isEmpty()
    if not geom.isMultipart():
        assert geom.convertToMultiType()
    return geom

def save_layer(v,path,table,context,extent=None,new_file=False):
    opts=QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName="GPKG"
    opts.layerName=table
    opts.fileEncoding="UTF-8"
    opts.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteFile if new_file or not path.exists() else QgsVectorFileWriter.CreateOrOverwriteLayer
    if extent is not None:
        opts.filterExtent=extent
    result=QgsVectorFileWriter.writeAsVectorFormatV3(v,str(path),context,opts)
    assert result[0]==QgsVectorFileWriter.NoError,(table,result)

def summary_stats(rows,context,panel):
    shown=[r for r in rows if r["status"]=="Показано"]
    unshown=[r for r in rows if r["status"]!="Показано"]
    participants={p for r in shown for p in r["participants"]}
    return {
        "all_places":len(rows),"shown_places":len(shown),"unshown_places":len(unshown),
        "shown_evidence":len({e for r in shown for e in r["evidence"]}),
        "unshown_evidence":len({e for r in unshown for e in r["evidence"]}),
        "context":sum(r["panel"]==panel for r in context),"shown_people":len(participants),
        "recovered":sum(r["origin"]!="Л1.1 · класс А" for r in shown),
        "types":dict(Counter(r["shape"] for r in shown)),
        "hist":dict(sorted(Counter(r["n"] for r in shown).items())),
        "not_mapped":dict(Counter(r["status"] for r in unshown)),
    }

def write_csv(path,headers,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream,delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)

def assert_grid(original,copied):
    def digest(path):
        h=sha256()
        with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
            count=db.execute("select count(*), count(distinct hex_id),min(size_m),max(size_m) from hex_reference").fetchone()
            for hid,blob in db.execute("select hex_id,geom from hex_reference order by hex_id"):
                # GPKG может пересчитать конверт. Сравниваем WKB после заголовка.
                offset=8+{0:0,1:32,2:48,3:48,4:64}[(blob[3]>>1)&7]
                h.update(hid.encode())
                h.update(blob[offset:])
        return count,h.hexdigest()
    d=digest(original)
    assert d==digest(copied) and d[0]==(11572,11572,250.0,250.0)
    return d[1]

def stable_extent(shown):
    extent=QgsRectangle(368600,6173900,394500,6196600)
    for row in shown:
        extent.combineExtentWith(row["geometry"].boundingBox())
    extent.grow(1050)
    return extent

def build(root,data,base_path,prior_path,context):
    source=Path(data["gpkg"])
    assert sha256(source.read_bytes()).hexdigest()==data["gpkg_sha256"]
    project_source=Path(data["project"])
    assert sha256(project_source.read_bytes()).hexdigest()==data["project_sha256"]
    # Считываем исходный проект для проверки привязки к подложке и геоданным.
    basis=QgsProject()
    assert basis.read(str(project_source))
    assert any("hex_reference" in l.source() for l in basis.mapLayers().values())
    assert basis.crs()==CRS
    boundary=layer(source,"kazan_boundary")
    city=QgsGeometry.unaryUnion([f.geometry() for f in boundary.getFeatures()])
    requested={r["place_id"]:r for p in data["panels"].values() for r in p["rows"]}
    geometry={}
    cached={}
    def get(path,table):
        key=path,table
        if key not in cached:
            cached[key]=layer(path,table)
            assert cached[key].crs()==CRS,(path,table)
        return cached[key]

    for pid,row in requested.items():
        qa=row["qa"]
        if qa[3]=="А":
            _,table,fid,pid_geo,geo_name=qa[5:10]
            obj=feat(get(source,table),fid)
            assert obj["place_id"]==pid_geo,(qa,obj.attributes())
            geom=obj.geometry()
            assert SHAPES[geom.type()][2]==qa[2]
            geometry[pid]=(geom,qa[5],qa[11],qa[14],"Л1.1 · класс А",str(source),f"{table}:{fid}")
    for pid,(table,spec,note) in SELECTED_POLYGONS.items():
        if pid not in requested:
            continue
        shapes=[]
        for fid,oid,name in spec:
            obj=feat(get(base_path,table),fid)
            assert (obj["osm_id"],obj["name"])==(oid,name)
            assert obj.geometry().isGeosValid()
            shapes.append(obj.geometry())
        geometry[pid]=(multipart(shapes,2),"OSM:"+",".join(s[1] for s in spec),
            " | ".join(OSM+s[1] for s in spec),note,"Сверено в Л2.1",str(base_path),
            f"{table}:"+",".join(str(s[0]) for s in spec))
    for pid,(name,search) in STREETS.items():
        if pid not in requested:
            continue
        box=QgsRectangle(*search)
        features=[f for f in get(base_path,"streets").getFeatures(QgsFeatureRequest().setFilterRect(box))
                  if canonical(f["name"] or "")==canonical(name) and box.contains(f.geometry().boundingBox())]
        if not features:
            continue
        shape=QgsGeometry.unaryUnion([f.geometry() for f in features])
        if shape.type()!=1 or shape.isEmpty():
            continue
        oids=sorted({f["osm_id"] for f in features})
        fids=sorted(f.id() for f in features)
        geometry[pid]=(multipart([shape],1),"OSM:"+",".join(oids),
            " | ".join(OSM+o for o in oids),f"Точное название в городской зоне {name}. Геометрия одноимённых сегментов, включая отдельные проезжие части.",
            "Сверено в Л2.1",str(base_path),"streets:"+",".join(map(str,fids)))
    if prior_path and prior_path.is_file():
        for pid,(fid,key) in EARLIER_POINTS.items():
            if pid not in requested:
                continue
            f=feat(get(prior_path,"local_survey_places"),fid)
            assert f["place_key"]==key and f["geo_status"]=="mapped_anchor" and f["geo_source"]
            # В названиях торговых центров слово «Парк» обозначает бренд.
            assert requested[pid]["qa"][2]=="Точка" or requested[pid]["name"].startswith(("ТЦ ","ТРЦ ")),(pid,requested[pid]["qa"])
            geometry[pid]=(f.geometry(),f"Ранее:local_survey_places:{fid}",f["geo_source"],
                "Опорная точка совпавшего именованного объекта. Сверены ID, имя и географический тип.",
                "Сверено в Л2.1",str(prior_path),f"local_survey_places:{fid}")
    if PROMENADE in requested:
        kpath=root/"04_Код/Источники/kaban_osm_ways.json"
        snapshot=json.loads(kpath.read_text("utf-8"))
        transform=QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),CRS,context)
        assert len({w["way"] for w in snapshot["ways"]})==len(snapshot["ways"])
        routes=[]
        lake=feat(get(base_path,"water"),1900).geometry()
        for w in snapshot["ways"]:
            assert w["tags"]["highway"] in {"footway","steps"}
            geom=QgsGeometry.fromPolylineXY([transform.transform(QgsPointXY(*p)) for p in w["coordinates"]])
            assert geom.distance(lake)<35
            routes.append(geom)
        geom=multipart(routes,1)
        assert 4500<geom.length()<7200
        geometry[PROMENADE]=(geom,"OSM:Кабан:"+str(len(routes)),
            KABAN_OFFICIAL+" | "+" | ".join(OSM+"way/"+w["way"] for w in snapshot["ways"]),
            "Выбранные пешеходные участки набережной Нижнего Кабана. Частота относится к названному променаду целиком, локализация проходов участников отсутствует.",
            "Сверено в Л2.1 · участки",str(kpath),"OSM API 0.6 · way IDs в снимке")
    all_rows=[]
    for panel,info in data["panels"].items():
        for original in info["rows"]:
            row={**original,"panel":panel,"question":info["question"],"indicator":info["indicator"]}
            pid,qa=row["place_id"],row["qa"]
            row.update(shape="",geo_id="",geo_url="",origin="",geo_path="",geo_ref="",note="")
            if pid in geometry:
                g,ref,url,note,origin,geo_path,geo_ref=geometry[pid]
                if not city.intersects(g):
                    row.update(status="Вне городского охвата",shape=SHAPES[g.type()][2],geo_id=ref,
                               geo_url=url,origin=origin,geo_path=geo_path,geo_ref=geo_ref,
                               note="Проверенная геометрия не пересекает границу Казани. "+note)
                else:
                    assert g.isGeosValid(),pid
                    row.update(status="Показано",geometry=g,shape=SHAPES[g.type()][2],geo_id=ref,
                               geo_url=url,origin=origin,geo_path=geo_path,geo_ref=geo_ref,note=note)
            elif pid in {"st_slaboda","admiral","sukon_area"}:
                row.update(status="Территория без проверенного контура",note=(
                    "Для Старо-Татарской слободы найдено официальное описание и именованная точка OSM. "
                    "Готовый проверенный контур отсутствует. "+SLOBODA_OFFICIAL if pid=="st_slaboda" else
                    "Историческое название сохраняется. Проверенный контур не установлен."))
            elif "Вне" in qa[13] or "Загород" in qa[14] or "загород" in qa[14].lower() or "вне Казани" in row["name"]:
                row.update(status="Вне городского охвата",note=qa[14])
            elif qa[3]=="В":
                row.update(status="Нет точного места",note=qa[14])
            else:
                row.update(status="Геометрия требует проверки",note=qa[14])
            row["label"]=LABELS.get(pid,row["name"])
            all_rows.append(row)

    shown=[r for r in all_rows if r["status"]=="Показано"]
    for r in shown:
        assert len(r["participants"])==len(set(r["participants"]))==r["n"]
    assert len({(r["panel"],r["place_id"]) for r in all_rows})==len(all_rows)
    extent=stable_extent(shown)
    gis=root/"01_QGIS"
    out=gis/"local_l21.gpkg"
    backdrop=gis/"context_l21.gpkg"
    save_layer(get(source,"hex_reference"),out,"hex_reference",context.transformContext(),new_file=True)
    save_layer(boundary,out,"kazan_boundary",context.transformContext())
    grid_hash=assert_grid(source,out)
    rect=QgsRectangle(extent)
    rect.grow(10500)
    for i,name in enumerate(CONTEXT_LAYERS):
        save_layer(get(base_path,name),backdrop,name,context.transformContext(),extent=rect,new_file=i==0)
    for kind,(suffix,wkb,typ) in SHAPES.items():
        v=QgsVectorLayer(wkb+"?crs=epsg:32639",suffix,"memory")
        provider=v.dataProvider()
        fields=[QgsField(k,QVariant.Int if k in {"n","answered","sample_n","evidence_n"} else QVariant.String)
                for k in ("place_id","name","panel","question","n","answered","sample_n","evidence_n",
                          "participants","source_cells","evidence_ids","geo_id","geo_source","geo_origin","geo_note")]
        provider.addAttributes(fields)
        v.updateFields()
        for row in shown:
            if row["geometry"].type()!=kind:
                continue
            feature=QgsFeature(v.fields())
            feature.setGeometry(multipart([row["geometry"]],kind))
            feature.setAttributes([row["place_id"],row["name"],row["panel"],row["question"],row["n"],row["answered"],
                row["sample"],len(row["evidence"])," ".join(row["participants"])," ".join(row["cells"]),
                " ".join(row["evidence"]),row["geo_id"],row["geo_url"],row["origin"],row["note"]])
            assert provider.addFeatures([feature])[0]
        v.updateExtents()
        save_layer(v,out,"local_"+suffix,context.transformContext())

    tables=root/"03_Таблицы"
    headers=["Панель","Вопрос","Показатель","ID места","Название","Участники","Ответили","Группа",
        "Свидетельства","Статус Л1.1","Отображение Л2.1","Тип геометрии","ID геометрии","Решение",
        "ID анкет","ID свидетельств","Ячейки S01","Неоднозначные ячейки Л1.1","Источники геометрии"]
    def vals(r):
        return [r["panel"],r["question"],r["indicator"],r["place_id"],r["name"],r["n"],r["answered"],r["sample"],
            len(r["evidence"]),r["qa"][3],r["status"],r["shape"],r["geo_id"],r["note"],
            " ".join(r["participants"])," ".join(r["evidence"])," ".join(r["cells"])," ".join(r["ambiguous_cells"]),r["geo_url"]]
    write_csv(tables/"01_Значения.csv",headers,map(vals,all_rows))
    write_csv(tables/"02_Не_показано.csv",headers,map(vals,(r for r in all_rows if r["status"]!="Показано")))
    unique={r["place_id"]:r for r in all_rows}
    write_csv(tables/"03_Соответствие_геометрии.csv",
        ["ID места","Название","Статус Л1.1","Решение Л2.1","Тип","ID геометрии","Происхождение","Входной файл","Локатор","Ссылки","Пояснение"],
        ([r["place_id"],r["name"],r["qa"][3],r["status"],r["shape"],r["geo_id"],r["origin"],r["geo_path"],r["geo_ref"],r["geo_url"],r["note"]]
         for r in unique.values()))
    write_csv(tables/"04_Трассировка_свидетельств.csv",
        ["Панель","ID места","Отображение","ID свидетельства","ID анкеты","Вопрос","Ячейка S01","Фрагмент названия"],
        ([r["panel"],r["place_id"],r["status"],*e] for r in all_rows for e in r["refs"]))
    keys=("panel","evidence","participant","cell","scope","quote","note")
    write_csv(tables/"05_Контекст_без_ID_места.csv",
        ["Панель","ID свидетельства","ID анкеты","Ячейка S01","Область","Исходный фрагмент","Примечание"],
        ([r[k] for k in keys] for r in data["context"]))
    stats={panel:summary_stats([r for r in all_rows if r["panel"]==panel],data["context"],panel) for panel in PANELS}
    stats["grid_sha256"]=grid_hash
    stats["total_unique_places"]=len(unique)
    stats["shown_unique_places"]=len({r["place_id"] for r in shown})
    stats["shown_unique_evidence"]=len({e for r in shown for e in r["evidence"]})
    stats["unshown_unique_evidence"]=len({e for r in all_rows if r["status"]!="Показано" for e in r["evidence"]})
    print(json.dumps(stats,ensure_ascii=False))
    return all_rows,extent,stats
