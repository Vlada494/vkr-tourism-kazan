"""Apply source-checked place corrections to T2 without recalculating T3 or T4."""
from qgis.core import QgsWkbTypes

from common import csv_out, ro, rows, save
from maps_m import MARK, clone_add, dot, labels, show
from spatial_m import CRS, dest_layer, load


CHURCH = "KZN_OFF_b7257cd933c9"
OUTSIDE = "food_buyan"
CORRECTIONS = {
    CHURCH: (
        ("4d2661f59bd5214b", "Не дошли мы до", "Храм-памятника Спаса Нерукотворного", ", зато проезжали его."),
        ("c021cd55eeba0cd3", "Но зато увидели с высоты интересный храм",
         "Храм-памятник воинам, павшим при взятии Казани в 1552 году", ""),
    ),
    "syuyumbike": (
        ("575a3c494d46baa5", "Есть здесь и башня", "башня красавицы-царицы Сюимбике", "."),
        ("955e4a72db2a49cf", "Мы узнали легенду", "падающей башни и царицы по имени Сююмбике", "."),
        ("d82489ffa7ffa873", "В первую очередь мы отправились в центр города",
         "падающей башней царицы Сююмбике", "."),
    ),
    "kamal_old": (
        ("278387a0b7177860", "Вблизи озера расположены", "театр Камала", ""),
        ("37c7f168dbe31de7", "На ее территории расположен", "театр Г.Камала",
         ", с необычной архитектурой, ночью имеющий очень привлекательный вид."),
        ("4ae2ecd6c1610eec", "Мы оказались на площади, с одной стороны окруженной озером",
         "театром им. Камала", ""),
        ("4d2cefd7d2b1d55e", "Озеро Нижний Кабан и Театр Камала", "Театр Камала", ""),
        ("9f738515c2315948", "На берегу озер располагается", "здание театра имени Камала", "."),
        ("c0c7068660ec6b08", "Прогуливаясь по улице Татарстан 1",
         "государственный академический театр имени Галиасгара Камала", "."),
        ("f6aac3143208bd26", "С другой стороны озера располагается",
         "Татарский государственный академический театр имени Галиасгара Камала", ""),
        ("38fffab3a7a3c238", "Еще есть театр недалеко", "театр имени Камала", ""),
        ("3a5ef694522b56d4", "Сейчас же эта территория никогда не бывает пустынной",
         "театр Камала", ""),
        ("416d9b9432aabcc2", "Здание, изображенное на самой первой фотографии моего отзыва",
         "татарский государственный академический театр имени Галиасгара Камала", "."),
        ("4f02efa78d5f568c", "Дошли до театра им. Камала", "театра им. Камала", "."),
        ("82f0e6ad9221f705", "Наиболее эффектный вид на озеро открывается от",
         "театра имени Камала", "."),
        ("89a26671471eafce", "Вверху: Татарский академический театр имени Г. Камала",
         "Татарский академический театр имени Г. Камала", "."),
        ("ceeb9951a97935ac", "В оставшееся до отъезда время мы отдыхали на озере Нижний Кабан",
         "театра имени Камала", "."),
    ),
    OUTSIDE: (
        ("c6757f2ad27abd03", "В Свияжске мы обедали недалеко от пожарной части",
         'кафе "Буян"', "."),
    ),
}

LABELS = {
    CHURCH: "Храм-памятник Спаса Нерукотворного",
    "kamal_old": "Прежний театр Камала",
    "syuyumbike": "Башня Сююмбике",
}


def extract_evidence(reviews):
    evidence = []
    for object_id, selections in CORRECTIONS.items():
        for review_id, opening, name, ending in selections:
            review = reviews[review_id]
            body = review["text"]
            quote_start = body.index(opening)
            start = body.index(name, quote_start)
            end = start + len(name)
            assert start - quote_start < 500
            assert not ending or body.startswith(ending, end)
            quote_end = end + len(ending)
            evidence.append(dict(
                review_id=review_id, site=review["site"], date=review["publication_date"], url=review["url"],
                object_id=object_id, start=start, end=end, surface=body[start:end],
                quote_start=quote_start, quote_end=quote_end, quote=body[quote_start:quote_end],
                action="исключено: вне Казани" if object_id == OUTSIDE else "добавлена пара «отзыв — объект»",
            ))
    return evidence


def features(layer, key, value):
    return list(layer.getFeatures(f'"{key}" = \'{value}\''))


def exclude(layer, field, values):
    joined = ",".join(f"'{v}'" for v in sorted(values))
    old = layer.subsetString()
    prefix = f"({old}) AND " if old else ""
    assert layer.setSubsetString(f'{prefix}"{field}" NOT IN ({joined})')
    return layer


def apply_t2_corrections(project, overview, detail, root, source):
    gis = root / "gis"
    baseline = gis / "mentions_m.gpkg"
    city_source = gis / "tourism_series.gpkg"
    official = load(city_source, "places_points")
    points = load(baseline, "m_places_points")
    grid = load(baseline, "m_hex")
    assert official.crs().authid() == points.crs().authid() == grid.crs().authid() == CRS
    city = [f.geometry() for f in load(city_source, "kazan_boundary").getFeatures()]
    reviews = {r["id"]: r for r in rows(source / "Таблицы" / "Реестр_570.csv")}
    evidence = extract_evidence(reviews)
    assert len({(r["object_id"], r["review_id"]) for r in evidence}) == len(evidence)
    with ro(baseline) as db:
        catalog = {r["object_id"]: r for r in db.execute("SELECT * FROM m_catalog")}
        pairs = {(r["object_id"], r["review_id"]) for r in db.execute("SELECT object_id,review_id FROM m_pair_index")}
        assert CHURCH not in catalog
        assert {(k,r) for k,r in pairs if k == OUTSIDE} == {(OUTSIDE,"c6757f2ad27abd03")}
        assert not catalog[OUTSIDE]["hex_id"] and catalog[OUTSIDE]["geo_type"] == "нет"
        active = db.execute("SELECT count(*) FROM m_hex WHERE M > 0").fetchone()[0]
        objects, cells = [], []
        for key, label in LABELS.items():
            additions = {r["review_id"] for r in evidence if r["object_id"] == key}
            assert not additions.intersection({r for k,r in pairs if k == key})
            if key == CHURCH:
                f, = features(official, "place_id", key)
                name, old_m, geometry_source = f["canonical_name"], 0, f["geometry_source"]
            else:
                f, = features(points, "object_id", key)
                name, old_m, geometry_source = f["object"], f["M"], f["geometry_source"]
            hex_id = f["hex_id"]
            point = f.geometry()
            cell, = features(grid, "hex_id", hex_id)
            polygon = cell.geometry()
            assert polygon.contains(point)
            assert any(g.contains(point) for g in city)
            assert overview.extent().contains(point.boundingBox()) and detail.extent().contains(point.boundingBox())
            old_members = {r[0] for r in db.execute("SELECT review_id FROM m_hex_reviews WHERE hex_id = ?", (hex_id,))}
            assert cell["M"] == len(old_members)
            m_hex = len(old_members | additions)
            assert m_hex >= cell["M"]
            m_object = old_m + len(additions)
            objects.append((dict(object_id=key, name=name, label=f"{label} · {m_object}", hex_id=hex_id, M=m_object,
                                 M_before=old_m, geometry_source=geometry_source), point))
            cells.append((dict(hex_id=hex_id, M=m_hex, M_before=cell["M"]), polygon))
        assert len({r["hex_id"] for r,_ in cells}) == len(cells)

    target = gis / "t2_corrections.gpkg"
    dest_layer(target, "t2_corrected_objects", QgsWkbTypes.displayString(points.wkbType()),
               dict(object_id=str, name=str, label=str, hex_id=str, M=int, M_before=int, geometry_source=str), objects)
    dest_layer(target, "t2_corrected_hex", QgsWkbTypes.displayString(grid.wkbType()),
               dict(hex_id=str, M=int, M_before=int), cells)
    csv_out(root / "tables" / "Т2_Свидетельства_поправок.csv", evidence)
    stats = dict(reviews=len(reviews), places=len((catalog.keys() | {CHURCH}) - {OUTSIDE}),
                 active_cells=active + sum(r["M_before"] == 0 for r,_ in cells),
                 objects=[r for r,_ in objects], cells=[r for r,_ in cells],
                 excluded=[dict(object_id=OUTSIDE, name=catalog[OUTSIDE]["object"], reason="Свияжск")])
    save(root / "tables" / "Т2_Поправки.json", stats)

    group = project.layerTreeRoot().addGroup("Т2 · Проверенные поправки")
    cell_layer = clone_add(project, group, target, "t2_corrected_hex", "Т2 · Исправленные ячейки")
    detail_point = labels(clone_add(project, group, target, "t2_corrected_objects", "Т2 · Уточнённые объекты"), "label", 8.5)
    overview_point = show(clone_add(project, group, target, "t2_corrected_objects", "Т2 · Поправки на обзоре",
                                   f'''"object_id" = '{CHURCH}' '''), dot(MARK, 1.35))
    cached = {}
    for item, marker in ((overview, overview_point), (detail, detail_point)):
        layers = []
        for layer in item.layers():
            if "layername=m_hex|" in layer.source():
                if layer.id() not in cached:
                    cell_layer.setRenderer(layer.renderer().clone())
                    base = layer.clone()
                    base.setName("Т2 · Ячейки исходного расчёта")
                    exclude(base, "hex_id", [r["hex_id"] for r,_ in cells])
                    project.addMapLayer(base, False)
                    group.addLayer(base)
                    cached[layer.id()] = base
                layers.extend([cell_layer, cached[layer.id()]])
            elif item is detail and "layername=m_labels" in layer.source():
                base = layer.clone()
                base.setName("Т2 · Исходные подписи")
                exclude(base, "object_id", LABELS)
                project.addMapLayer(base, False)
                group.addLayer(base)
                layers.append(base)
            else:
                layers.append(layer)
        item.setLayers([marker, *layers])
        item.refresh()
    group.setExpanded(False)
    group.setItemVisibilityCheckedRecursive(False)
    return stats


def count_label(stats):
    return f"{stats['reviews']} отзывов   /   {stats['places']} объектов   /   {stats['active_cells']} ячейки с M"
