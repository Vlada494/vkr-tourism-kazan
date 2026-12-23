"""Read-only audit of source QGZ and build an isolated, neutral working copy."""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from collections import Counter
from itertools import pairwise
from math import hypot
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from qgis.core import (
    Qgis, QgsFillSymbol, QgsGeometry, QgsProject, QgsReferencedRectangle, QgsUnitTypes,
    QgsVariantUtils, QgsVectorFileWriter, QgsVectorLayer, QgsApplication, QgsSingleSymbolRenderer,
)

GRID_FIELDS = ("fid", "hex_id", "grid_col", "grid_row", "size_m", "area_full_m2",
               "area_city_m2", "share_city", "edge_cell", "center_e", "center_n", "center_in_city")
TECH_GROUP = "НИР‑3 · проверенная пространственная основа"
ARCHIVE_GROUP = "Архив исходного проекта · справочно"


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def restore_embedded_paths(source, staging):
    # Relink only an exact filename match to a file physically embedded in the source QGZ.
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(staging, "w", zipfile.ZIP_DEFLATED) as dst:
        names = set(src.namelist())
        restored = Counter()
        for item in src.infolist():
            raw = src.read(item)
            if item.filename.endswith(".qgs"):
                xml = raw.decode("utf-8")
                def replace(match):
                    value = match[1]
                    parts = value.split("|", 1)
                    base = parts[0].replace("\\", "/").rsplit("/", 1)[-1]
                    if "/Temp/QGIS3-" not in parts[0].replace("\\", "/") or base not in names:
                        return match[0]
                    restored[base] += 1
                    return "<datasource>" + "attachment:" + "|".join([base, *parts[1:]]) + "</datasource>"
                raw = re.sub(r"<datasource>(.*?)</datasource>", replace, xml).encode("utf-8")
            dst.writestr(item, raw)
    return restored


def vector(project, name):
    matches = project.mapLayersByName(name)
    if len(matches) != 1 or not matches[0].isValid():
        raise RuntimeError(f"Expected one readable layer: {name}")
    return matches[0]


def geometry_keys(layer, key):
    return {str(f[key]): bytes(f.geometry().asWkb()) for f in layer.getFeatures()}


def stats(vals, digits=6):
    return {"min": round(min(vals), digits), "median": round(sorted(vals)[len(vals)//2], digits),
            "max": round(max(vals), digits)}


def save_base(layer, package, name, context, fields=None):
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    opts.layerName = name
    if package.exists():
        opts.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    if fields is not None:
        opts.attributes = [layer.fields().indexFromName(key) for key in fields]
        if -1 in opts.attributes:
            raise RuntimeError("Missing source grid fields")
    code, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(package), context, opts)
    if code != QgsVectorFileWriter.NoError:
        raise RuntimeError(message)


def run(source, out, staging):
    if out.exists():
        raise FileExistsError(f"Choose a new output folder: {out}")
    source_hash = sha256(source)
    project = QgsProject.instance()
    restored = restore_embedded_paths(source, staging)
    if not project.read(str(staging)):
        raise RuntimeError(f"QGIS could not open {staging}")
    grid = vector(project, "Гексагоны Казани — 250 м, прозрачность 75%")
    review_grid = vector(project, "Справочная сетка 250 м")
    candidates = [l for l in project.mapLayers().values()
                  if isinstance(l, QgsVectorLayer) and l.isValid() and
                  l.source().split("|")[-1] == "layername=kazan_boundary"]
    if len(candidates) != 1:
        raise RuntimeError("Expected one readable kazan_boundary layer")
    boundary = candidates[0]
    context = project.transformContext()
    if not grid.crs().isValid() or grid.crs() != boundary.crs() or grid.crs().isGeographic() or grid.crs().mapUnits() != Qgis.DistanceUnit.Meters:
        raise RuntimeError("Grid and boundary must have the same projected CRS in metres")
    mask_features = list(boundary.getFeatures())
    mask = QgsGeometry.unaryUnion([f.geometry() for f in mask_features])
    if mask.isEmpty() or not mask.isGeosValid():
        raise RuntimeError("Unreadable or invalid study boundary")

    rows = []
    centers, edge_types = {}, Counter()
    geometries, ids, fids = [], Counter(), Counter()
    invalid, empty, null_id = [], [], []
    sample = None
    for f in grid.getFeatures():
        g = f.geometry()
        raw_id = f["hex_id"]
        key = "" if QgsVariantUtils.isNull(raw_id) else str(raw_id).strip()
        fids[f.id()] += 1
        if key:
            ids[key] += 1
        else:
            null_id.append(f.id())
        valid = not g.isEmpty() and g.isGeosValid()
        if not valid:
            (empty if g.isEmpty() else invalid).append(key or f.id())
        edge = int(f["edge_cell"])
        edge_types[edge] += 1
        centers[int(f["grid_col"]), int(f["grid_row"])] = float(f["center_e"]), float(f["center_n"])
        if not g.isEmpty():
            geometries.append(g)
        if not edge and valid and sample is None:
            sample = (key, g)
        rows.append(dict(fid=f.id(), hex_id=key, grid_col=f["grid_col"], grid_row=f["grid_row"],
                         edge_cell=edge, center_in_city=f["center_in_city"], center_e=f["center_e"],
                         center_n=f["center_n"], area_m2=round(g.area(), 8),
                         area_attr_m2=f["area_city_m2"], share_city=f["share_city"],
                         geos_valid=int(valid), empty=int(g.isEmpty()),
                         wkb_sha256=hashlib.sha256(bytes(g.asWkb())).hexdigest()))
    if sample is None:
        raise RuntimeError("No intact hexagon to measure")
    key, g = sample
    vertices = list(g.vertices())
    sides = [hypot(b.x()-a.x(), b.y()-a.y()) for a, b in pairwise(vertices)]
    centroid = g.centroid().asPoint()
    apothems = [QgsGeometry.fromPolylineXY([a, b]).distance(g.centroid())
                for a, b in pairwise([type(centroid)(v) for v in vertices])]
    opposite_vertices = [hypot(vertices[i].x()-vertices[i+3].x(), vertices[i].y()-vertices[i+3].y()) for i in range(3)]
    neighbor_offsets = Counter()
    for (col, row), (x, y) in centers.items():
        for dc, dr in ((0, 1), (1, -1), (1, 0), (1, 1)):
            n = centers.get((col+dc,row+dr))
            if n and 249.99 < hypot(n[0]-x,n[1]-y) < 250.01:
                neighbor_offsets[(round(n[0]-x,6),round(n[1]-y,6))] += 1
    sum_area = sum(g.area() for g in geometries)
    union = QgsGeometry.unaryUnion(geometries)
    if union.isEmpty() or not union.isGeosValid():
        raise RuntimeError(f"Invalid union of grid geometries: {union.lastError()}")
    # GEOS fixed precision of 1 mm avoids slivers from floating point overlay.
    from qgis.core import QgsGeometryParameters
    parameters = QgsGeometryParameters()
    parameters.setGridSize(.001)
    uncovered = mask.difference(union, parameters)
    outside = union.difference(mask, parameters)
    if uncovered.lastError() or outside.lastError():
        raise RuntimeError("Could not compare grid and boundary")
    before_wkb = geometry_keys(grid, "hex_id")
    compare_wkb = geometry_keys(review_grid, "hex_id")
    inventory = []
    for node in project.layerTreeRoot().findLayers():
        lyr = node.layer()
        src = lyr.source().replace("\\", "/")
        if lyr.providerType() == "ogr":
            src = src.split("|", 1)[0].rsplit("/", 1)[-1] + ("|" + src.split("|", 1)[1] if "|" in src else "")
        inventory.append(dict(layer=lyr.name(), provider=lyr.providerType(), source=src,
                              valid=int(lyr.isValid()), crs=lyr.crs().authid(),
                              count=lyr.featureCount() if isinstance(lyr, QgsVectorLayer) and lyr.isValid() else ""))
    invalid_sources = [row for row in inventory if not row["valid"]]
    if empty or invalid or null_id or len(ids)!=len(rows) or len(fids)!=len(rows) or invalid_sources:
        raise RuntimeError(f"Geometry/ID/source checks failed: {empty[:5]}, {invalid[:5]}, {null_id[:5]}, {invalid_sources[:5]}")

    audit = out/"01_проверки"
    data = out/"02_QGIS"
    audit.mkdir(parents=True)
    data.mkdir()
    package = data/"Основа.gpkg"
    save_base(grid, package, "hex_reference", context, GRID_FIELDS)
    save_base(boundary, package, "kazan_boundary", context)
    clean_grid = QgsVectorLayer(str(package)+"|layername=hex_reference","Сетка Казани · 250 м","ogr")
    clean_boundary = QgsVectorLayer(str(package)+"|layername=kazan_boundary","Граница территории исследования","ogr")
    if geometry_keys(clean_grid,"hex_id") != before_wkb or geometry_keys(clean_boundary,"fid") != geometry_keys(boundary,"fid"):
        raise RuntimeError("The working copy changed source geometry or IDs")
    clean_ids = {str(f["hex_id"]): f.id() for f in clean_grid.getFeatures()}
    if clean_ids != {row["hex_id"]: row["fid"] for row in rows}:
        raise RuntimeError("The working copy changed source FIDs")

    tree = project.layerTreeRoot()
    old_children = list(tree.children())
    technical = tree.insertGroup(0, TECH_GROUP)
    archive = tree.addGroup(ARCHIVE_GROUP)
    for child in old_children:
        clone = child.clone()
        archive.addChildNode(clone)
        tree.removeChildNode(child)
    archive.setItemVisibilityChecked(False)
    archive.setExpanded(False)
    clean_grid.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "style": "no", "outline_color": "104,133,143,255", "outline_width": "0.11"})))
    clean_boundary.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "style": "no", "outline_color": "39,63,79,255", "outline_width": "0.4"})))
    for layer in (clean_boundary,clean_grid):
        layer.setReadOnly(True)
        project.addMapLayer(layer, False)
        technical.addLayer(layer)
    for layout in list(project.layoutManager().layouts()):
        project.layoutManager().removeLayout(layout)
    for theme in list(project.mapThemeCollection().mapThemes()):
        project.mapThemeCollection().removeMapTheme(theme)
    project.setCrs(grid.crs())
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(clean_boundary.extent(),grid.crs()))
    project.setTitle("НИР‑3 · Казань · рабочая копия для консультации")
    output = data/"Казань_НИР3_рабочая.qgz"
    project.setFileName(str(output))
    if not project.write():
        raise RuntimeError("Cannot write the project copy")
    report = dict(
        qgis=Qgis.QGIS_VERSION, source_project=str(source), source_sha256=source_hash,
        relinked_layer_references=dict(restored), original_layers=len(inventory),
        original_invalid_layers=len(invalid_sources),
        layer_name=grid.name(), source_table="hex_tourism_counts", reference_table="review_hex_570",
        grid_crs=grid.crs().authid(), crs_name=grid.crs().description(), units=QgsUnitTypes.toString(grid.crs().mapUnits()),
        geometry_type=grid.wkbType().name, count=len(rows), unique_hex_id=len(ids), null_id=len(null_id),
        duplicate_id=sum(count-1 for count in ids.values()), invalid_geometry=len(invalid), empty_geometry=len(empty),
        id_examples=[min(ids),max(ids)], complete_cells=edge_types[0], edge_cells=edge_types[1],
        center_inside=sum(int(row["center_in_city"]) for row in rows),
        complete_area_m2=stats([row["area_m2"] for row in rows if not row["edge_cell"]]),
        edge_area_m2=stats([row["area_m2"] for row in rows if row["edge_cell"]]),
        max_area_attr_delta_m2=max(abs(row["area_m2"]-row["area_attr_m2"]) for row in rows),
        extent_m=[grid.extent().xMinimum(),grid.extent().yMinimum(),grid.extent().xMaximum(),grid.extent().yMaximum()],
        sample_hex_id=key, sample_edge_m=stats(sides), sample_flat_to_flat_m=stats([2*a for a in apothems]),
        sample_vertex_to_vertex_m=stats(opposite_vertices),
        adjacent_center_offsets_m=[[*offset,n] for offset,n in sorted(neighbor_offsets.items())],
        area_sum_m2=sum_area, union_area_m2=union.area(), overlap_residual_m2=sum_area-union.area(),
        boundary_feature_count=len(mask_features), boundary_attributes=dict(zip(boundary.fields().names(), mask_features[0].attributes())),
        boundary_area_m2=mask.area(), uncovered_boundary_m2=uncovered.area(), outside_boundary_m2=outside.area(),
        overlay_precision_m=.001, review_grid_crs=review_grid.crs().authid(),
        other_grid_count=len(compare_wkb), id_set_equal=before_wkb.keys()==compare_wkb.keys(),
        wkb_equal_per_id=sum(before_wkb[k]==compare_wkb.get(k) for k in before_wkb),
        topology_equal_per_id=sum(wkb==compare_wkb[k] or equal_wkb(wkb,compare_wkb[k]) for k,wkb in before_wkb.items() if k in compare_wkb),
        preserved_grid_wkb_hex_id_fid=True, preserved_boundary_wkb_fid=True,
    )
    project.clear()
    if not project.read(str(output)):
        raise RuntimeError("Working project could not be reopened")
    reopened_grid = vector(project, "Сетка Казани · 250 м")
    local_invalid = [l.name() for l in project.mapLayers().values() if l.providerType() != "wms" and not l.isValid()]
    reopened_ids = {str(f["hex_id"]):f.id() for f in reopened_grid.getFeatures()}
    if local_invalid or geometry_keys(reopened_grid,"hex_id") != before_wkb or reopened_ids != clean_ids:
        raise RuntimeError(f"Reopen validation failed: {local_invalid}")
    if sha256(source) != source_hash:
        raise RuntimeError("Source project changed during the audit")
    report.update(reopened_layer_count=len(project.mapLayers()), reopened_invalid_local_layers=local_invalid,
                  working_project_sha256=sha256(output), working_gpkg_sha256=sha256(package))
    write_csv(audit/"Ячейки_проверка.csv", rows)
    write_csv(audit/"Слои_проекта.csv", inventory)
    (audit/"Паспорт_сетки.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def equal_wkb(a, b):
    first, second = QgsGeometry(), QgsGeometry()
    first.fromWkb(a)
    second.fromWkb(b)
    return first.isGeosEqual(second)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    app = QgsApplication([], False)
    app.initQgis()
    try:
        with tempfile.TemporaryDirectory(prefix="nir3-") as folder:
            result = run(args.source.resolve(), args.out.resolve(), Path(folder)/args.source.name)
            print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        QgsProject.instance().clear()

