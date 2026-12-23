"""Собирает проект QGIS, обе карты, CSV и HTML."""
import argparse
import csv
import json
import os
from pathlib import Path

os.environ["OGR_SQLITE_JOURNAL"]="DELETE"

from qgis.core import QgsApplication,QgsProject
from qgis.PyQt.QtGui import QFontDatabase

from layouts import make
from report import create
from spatial import LABELS, PANELS, assert_grid, build, layer, stable_extent, summary_stats, write_csv

ROOT=Path(__file__).resolve().parents[1]
PRIOR=Path.home()/"Documents/Codex/2026-10-01/1-2-gis-qgis-kml-geojson/work/local_field_20261027/audit_ytOWPG_kazan_local_field_20261027.gpkg"

def load_ready(data):
    """Повторно открывает результаты пространственной части для макетов."""
    gpkg=ROOT/"01_QGIS/local_l22.gpkg"
    ready={}
    for table in ("local_point","local_line","local_area"):
        v=layer(gpkg,table)
        for f in v.getFeatures():
            ready[f["panel"],f["place_id"]]=f.geometry(),f["geo_origin"]
    with (ROOT/"03_Таблицы/01_Значения.csv").open(encoding="utf-8-sig",newline="") as f:
        prepared={(r["Панель"],r["ID места"]):r for r in csv.DictReader(f,delimiter=";")}
    rows=[]
    for panel,info in data["panels"].items():
        for original in info["rows"]:
            pid=original["place_id"]
            item=prepared[panel,pid]
            row={**original,"panel":panel,"status":item["Отображение Л2.2"],
                 "shape":item["Тип геометрии"],"geo_id":item["ID геометрии"],"note":item["Решение"],
                 "origin":"",
                 "label":LABELS.get(pid,original["name"])}
            assert int(item["Участники"])==row["n"]
            if row["status"]=="Показано":
                row["geometry"],row["origin"]=ready.pop((panel,pid))
            rows.append(row)
    assert not ready
    shown=[r for r in rows if r["status"]=="Показано"]
    stats={panel:summary_stats([r for r in rows if r["panel"]==panel],data["context"],panel,set(data["current"])) for panel in PANELS}
    stats.update(grid_sha256=assert_grid(Path(data["gpkg"]),gpkg),
                 total_unique_places=len({r["place_id"] for r in rows}),
                 shown_unique_places=len({r["place_id"] for r in shown}),
                 shown_unique_evidence=len({e for r in shown for e in r["evidence"]}),
                 unshown_unique_evidence=len({e for r in rows if r["status"]!="Показано" for e in r["evidence"]}))
    return rows,stable_extent(),stats

def survey_tables(data,stats):
    target=ROOT/"03_Таблицы"
    survey=data["survey"]
    write_csv(target/"07_Л3_Варианты_ответов.csv",
        ["Вопрос","Столбец S01 для выбора","Вариант","Участников","Ответили","Группа","Доля ответивших, %","ID анкет"],
        ([q.upper(),r["code"] if q=="bc" else q.upper(),r["label"],r["n"],survey["statuses"]["Q_"+q.upper()]["answered"],
          len(data["current"]),round(100*r["n"]/survey["statuses"]["Q_"+q.upper()]["answered"],2)," ".join(r["ids"])]
         for q in ("ba","bc","bo") for r in survey[q]))
    write_csv(target/"08_Л3_Пожелания_и_причины.csv",
        ["ID анкеты","Ячейка S01","ID места","Место / тип","Формулировка ответа","Пояснение","ID свидетельства"],
        ([rid,row["cell"],p["id"],p["name"],row["value"],p["reason"],p["evidence"]]
         for rid,row in survey["bp"].items() for p in row["places"]))
    write_csv(target/"09_Охват_по_анкетам.csv",
        ["Панель","Группа","Ответили","Есть хотя бы одно место на карте","Ни одного места на карте",
         "Ответили без места на карте","ID анкет с местом","ID анкет без места"],
        ([p,len(data["current"]),data["panels"][p]["answered"],s["shown_people"],s["unshown_people"],
          data["panels"][p]["answered"]-s["shown_people"]," ".join(s["shown_ids"])," ".join(s["unshown_ids"])]
         for p,s in ((p,stats[p]) for p in PANELS)))
    write_csv(target/"10_Л3_Проверка_смысла_BB.csv",
        ["ID анкеты","Ячейка S01","Ответ","Роль по Л1.1","Решение","ID свидетельства"],
        ([r["id"],r["cell"],r["text"],r["role"],r["note"],r["evidence"]] for r in survey["excluded_bb"]))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--context",type=Path)
    parser.add_argument("--prior-geometry",type=Path,default=PRIOR)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--data-only",action="store_true",help="собрать GeoPackage и CSV")
    modes.add_argument("--use-data",action="store_true",help="собрать макеты из сохранённых GeoPackage и CSV")
    args=parser.parse_args()
    snapshot=ROOT/"04_Код/Источники/qa_selected.json"
    data=json.loads(snapshot.read_text("utf-8"))
    backdrop=args.context or Path(data["gpkg"]).with_name("osm_full_context.gpkg")
    application=QgsApplication([],False)
    application.initQgis()
    if not args.data_only and "Segoe UI" not in QFontDatabase().families() and os.name=="nt":
        fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in ("segoeui.ttf","seguisb.ttf","segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts/name))
        if "Segoe UI" not in QFontDatabase().families():
            raise RuntimeError("Не удалось загрузить шрифт Segoe UI для экспорта карт.")
    if args.use_data:
        rows,extent,stats=load_ready(data)
    else:
        rows,extent,stats=build(ROOT,data,backdrop,args.prior_geometry,QgsProject.instance())
    if args.data_only:
        return
    intervals=make(ROOT,rows,extent,stats,data["survey"])
    survey_tables(data,stats)
    create(ROOT,data,rows,stats,intervals)
    (ROOT/"03_Таблицы/06_Контроль_расчётов.json").write_text(
        json.dumps({"stats":stats,"classes":intervals,"overview_epsg32639":extent.toString(),
                    "base_path":str(backdrop),"prior_geometry":str(args.prior_geometry),
                    "qa_file":data["workbook"],"qa_sha256":data["workbook_sha256"]},
                    ensure_ascii=False,indent=2),encoding="utf-8")
    print("Собраны три макета, PNG, PDF, геоданные и отчёт.")

if __name__=="__main__":
    main()
