import csv,json,sqlite3,hashlib
from collections import Counter
from pathlib import Path
base=Path("outputs/НИР-3_рабочие_файлы")
for src,name in (("registry","Реестр_источников"),("indicators","Показатели"),("codebook","Кодировочная_книга")):
    with Path("work",src+".psv").open(encoding="utf-8-sig",newline="") as f:
        rows=[r for r in csv.reader(f,delimiter="|") if r]
    assert all(len(r)==len(rows[0]) for r in rows),src
    with (base/"05_методика"/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
        csv.writer(f,delimiter=";").writerows(rows)
db=sqlite3.connect((base/"04_база/НИР3_база.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
counts={t:db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in (
"source_file","review","survey_case","survey_question","survey_answer","interview","interview_paragraph",
"official_route","official_object","official_inclusion","route_geometry_file","commercial_offer","hex_reference",
"event_time","evidence","geocoding","hex_assignment")}
reviews=dict(db.execute("SELECT review_id,text FROM review"))
extracted={r["id"]:r["text"] for r in map(json.loads,(base/"03_промежуточные_таблицы/Отзывы_script_data_полные_тексты.jsonl").read_text(encoding="utf-8").splitlines()) if r["status"]=="included"}
cohorts=dict(db.execute("SELECT cohort,count(*) FROM survey_case GROUP BY cohort"))
interviews=db.execute("SELECT case_id,count(*),sum(length(text)) FROM interview_paragraph GROUP BY case_id").fetchall()
survey_questions=db.execute("SELECT count(*) FROM survey_question WHERE excel_column >= 74 OR excel_column <= 4").fetchone()[0]
geometry_check=dict(db.execute("SELECT hex_id,wkb_sha256 FROM hex_reference"))
with (base/"01_проверки/Ячейки_проверка.csv").open(encoding="utf-8-sig",newline="") as f:
    wkb_matches=geometry_check=={r["hex_id"]:r["wkb_sha256"] for r in csv.DictReader(f,delimiter=";")}
integrity=db.execute("PRAGMA integrity_check").fetchone()[0]
fkey=db.execute("PRAGMA foreign_key_check").fetchall()
route_join=db.execute("SELECT count(*) FROM official_inclusion r LEFT JOIN official_object o USING(object_id) WHERE o.object_id IS NULL").fetchone()[0]
grid_audit=json.loads((base/"01_проверки/Паспорт_сетки.json").read_text(encoding="utf-8"))
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
project_hash_ok=sha(base/"02_QGIS/Казань_НИР3_рабочая.qgz")==grid_audit["working_project_sha256"]
package_hash_ok=sha(base/"02_QGIS/Основа.gpkg")==grid_audit["working_gpkg_sha256"]
assert reviews==extracted and len(reviews)==570 and counts["survey_case"]==74 and counts["survey_answer"]==74*69
assert len(interviews)==4 and len(geometry_check)==11572 and wkb_matches and not survey_questions
assert integrity=="ok" and not fkey and not route_join and project_hash_ok and package_hash_ok
report={"integrity":integrity,"foreign_key_errors":fkey,"counts":counts,"reviews_match_script_data":len(reviews),
        "survey_cohorts":cohorts,"survey_admin_or_contact_columns":survey_questions,
        "interview_paragraphs_and_characters":interviews,"inclusions_without_object":route_join,
        "grid_id_wkb_match":wkb_matches,"checked_project_hash_unchanged":project_hash_ok,
        "checked_geopackage_hash_unchanged":package_hash_ok,
        "review_publication_dates":db.execute("SELECT min(substr(publication_date,1,10)),max(substr(publication_date,1,10)) FROM review").fetchone(),
        "survey_creation_dates":db.execute("SELECT min(submitted_on),max(submitted_on) FROM survey_case").fetchone(),
        "geom_file_formats":dict(db.execute("SELECT format,count(*) FROM route_geometry_file GROUP BY format")),
        "commercial_platforms":dict(db.execute("SELECT platform,count(*) FROM commercial_offer GROUP BY platform"))}
(base/"04_база/Проверка_базы.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=True,indent=2))


