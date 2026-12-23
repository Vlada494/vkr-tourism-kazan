from pathlib import Path
import json, sqlite3, sys

WORK=Path.cwd()
t=json.loads((WORK/"outputs/NIR3_LOCAL_STAGE1_QA/Данные/tables.json").read_text("utf-8"))["sheets"]
source=Path(next(r[3] for r in t["01_Источники"][1:] if r[0]=="S17"))
base=source.with_name("osm_full_context.gpkg")
old=Path.home()/"Documents/Codex/2026-10-01/1-2-gis-qgis-kml-geojson/work/local_field_20261027/audit_ytOWPG_kazan_local_field_20261027.gpkg"
for path in [source,base,old]:
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
        print(path.name)
        for name,dtype,srs,x1,y1,x2,y2 in db.execute("select table_name,data_type,srs_id,min_x,min_y,max_x,max_y from gpkg_contents"):
            if name in {"green","streets","water","waterways","settlement","buildings","kazan_boundary","hex_reference","t2_wide_areas"} or path==old:
                print(name,srs,tuple(round(x) if x else None for x in (x1,y1,x2,y2)),[x[1] for x in db.execute(f'pragma table_info("{name}")')])
        for name, in db.execute("select table_name from gpkg_contents where data_type='features'"):
            cols={x[1] for x in db.execute(f'pragma table_info("{name}")')}
            namecol=next((x for x in ("canonical_name","name","name_ru","place_name","normalized_name") if x in cols),None)
            if not namecol:
                continue
            attrs=[x for x in ("fid","osm_id","osm_type","kind","place_id","geometry_source","geometry_ref","precision","place_key","location_status") if x in cols]
            attrs.insert(1,namecol)
            for row in db.execute(f'select {",".join(attrs)} from "{name}" where "{namecol}" like ? or "{namecol}" like ? or "{namecol}" like ? or "{namecol}" like ? or "{namecol}" like ? or "{namecol}" like ?',("%Горького%","%Татарская слобода%","%Кабан%","%Урицкого%","%Голубое озеро%","%Швейцария%")):
                print(name,row)
