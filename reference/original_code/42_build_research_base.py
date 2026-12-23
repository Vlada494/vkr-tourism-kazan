"""Build a staged research database from the verified November 2026 source set."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from openpyxl import load_workbook

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE source_file (
 source_id TEXT PRIMARY KEY, path TEXT NOT NULL, sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, role TEXT NOT NULL
);
CREATE TABLE review (
 review_id TEXT PRIMARY KEY, platform TEXT NOT NULL, source_url TEXT NOT NULL,
 title TEXT, publication_date TEXT NOT NULL, text TEXT NOT NULL CHECK(length(text)>0),
 source_id TEXT NOT NULL REFERENCES source_file, archival_code TEXT,
 processing_state TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE survey_question (
 question_id TEXT PRIMARY KEY, excel_column INTEGER UNIQUE NOT NULL, prompt TEXT NOT NULL
);
CREATE TABLE survey_case (
 case_id TEXT PRIMARY KEY, excel_row INTEGER UNIQUE NOT NULL, cohort TEXT NOT NULL,
 submitted_on TEXT NOT NULL, source_id TEXT NOT NULL REFERENCES source_file,
 processing_state TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE survey_answer (
 case_id TEXT REFERENCES survey_case, question_id TEXT REFERENCES survey_question,
 answer TEXT, PRIMARY KEY(case_id,question_id)
);
CREATE TABLE interview (
 case_id TEXT PRIMARY KEY, source_id TEXT REFERENCES source_file, declared_full INTEGER NOT NULL,
 transcription_created TEXT, source_note TEXT NOT NULL, processing_state TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE interview_paragraph (
 case_id TEXT REFERENCES interview, paragraph_n INTEGER, text TEXT NOT NULL, PRIMARY KEY(case_id,paragraph_n)
);
CREATE TABLE official_route (
 route_id TEXT PRIMARY KEY, source_id TEXT REFERENCES source_file, title TEXT, url TEXT, snapshot_at TEXT, snapshot_json TEXT NOT NULL
);
CREATE TABLE official_inclusion (
 route_id TEXT REFERENCES official_route, position INTEGER NOT NULL, portal_object_id TEXT, object_id TEXT NOT NULL,
 object_raw TEXT NOT NULL, scope TEXT, source_id TEXT REFERENCES source_file, PRIMARY KEY(route_id,position)
);
CREATE TABLE official_object (
 object_id TEXT PRIMARY KEY, source_id TEXT REFERENCES source_file, name TEXT NOT NULL,
 scope TEXT, lon REAL, lat REAL, source_row_json TEXT NOT NULL
);
CREATE TABLE route_geometry_file (
 source_id TEXT PRIMARY KEY REFERENCES source_file, format TEXT NOT NULL, n_points INTEGER, n_lines INTEGER,
 route_id TEXT REFERENCES official_route, check_state TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE commercial_offer (
 offer_id TEXT PRIMARY KEY, excel_row INTEGER UNIQUE NOT NULL, source_id TEXT REFERENCES source_file,
 platform TEXT NOT NULL, source_url TEXT NOT NULL, title TEXT NOT NULL, source_row_json TEXT NOT NULL,
 processing_state TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE hex_reference (
 hex_id TEXT PRIMARY KEY, fid INTEGER UNIQUE NOT NULL, area_m2 REAL NOT NULL, edge_cell INTEGER NOT NULL, wkb_sha256 TEXT NOT NULL
);
CREATE TABLE event_time (
 time_id INTEGER PRIMARY KEY, source_type TEXT NOT NULL, case_id TEXT NOT NULL, locator TEXT NOT NULL,
 experience_type TEXT NOT NULL CHECK(experience_type IN ('episode','accumulated','general','unknown')),
 start_date TEXT, end_date TEXT, time_precision TEXT NOT NULL, time_rule TEXT NOT NULL, time_evidence TEXT, confidence TEXT NOT NULL,
 CHECK(start_date IS NULL OR end_date IS NULL OR start_date<=end_date)
);
CREATE TABLE place (
 place_id TEXT PRIMARY KEY, canonical_name TEXT NOT NULL, aliases_json TEXT
);
CREATE TABLE evidence (
 evidence_id TEXT PRIMARY KEY, source_type TEXT NOT NULL, case_id TEXT NOT NULL, locator TEXT NOT NULL,
 quote TEXT, code TEXT NOT NULL, place_raw TEXT, place_id TEXT REFERENCES place, time_id INTEGER REFERENCES event_time,
 decision TEXT NOT NULL, reviewer TEXT
);
CREATE TABLE geocoding (
 geocode_id INTEGER PRIMARY KEY, evidence_id TEXT NOT NULL REFERENCES evidence, place_id TEXT REFERENCES place,
 geometry_kind TEXT NOT NULL, geo_status TEXT NOT NULL, method TEXT, reference TEXT, confidence TEXT NOT NULL,
 source_geometry_id TEXT, notes TEXT
);
CREATE TABLE hex_assignment (
 geocode_id INTEGER REFERENCES geocoding, hex_id TEXT REFERENCES hex_reference, relation TEXT NOT NULL,
 length_m REAL, area_m2 REAL, PRIMARY KEY(geocode_id,hex_id,relation)
);
CREATE VIEW interview_texts AS
SELECT i.case_id, i.source_id, p.paragraph_n, p.text FROM interview i JOIN interview_paragraph p USING(case_id);
"""

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def file_hash(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def workbook_rows(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return [(i,r) for i,r in enumerate(book.worksheets[0].values,1) if any(v is not None and str(v).strip() for v in r)]
    finally:
        book.close()


def document_paragraphs(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    for i, paragraph in enumerate(root.findall(".//w:body//w:p",NS),1):
        items = []
        for node in paragraph.iter():
            if node.tag == "{"+NS["w"]+"}t":
                items.append(node.text or "")
            if node.tag in ("{"+NS["w"]+"}br","{"+NS["w"]+"}tab"):
                items.append("\n" if node.tag.endswith("}br") else "\t")
        value = "".join(items)
        if value.strip():
            yield i,value


def geom_kinds(path):
    if path.suffix.casefold()==".geojson":
        src=json.loads(path.read_text(encoding="utf-8-sig"))
        kinds=[(f.get("geometry") or {}).get("type","") for f in src.get("features",[])]
        return sum("Point" in k for k in kinds),sum("LineString" in k for k in kinds)
    root=ET.parse(path).getroot()
    kinds=[e.tag.rsplit("}",1)[-1] for e in root.iter()]
    return kinds.count("Point"),kinds.count("LineString")


def build(db, cfg):
    base = Path(cfg["first_stage"])
    paths = {k:Path(v) for k,v in cfg["paths"].items()}
    def register(key,p,role):
        db.execute("INSERT INTO source_file VALUES (?,?,?,?,?)",(key,str(p.resolve()),file_hash(p),p.stat().st_size,role))

    for key,p in paths.items():
        if p.is_file():
            register(key,p,key)

    records = base/"03_промежуточные_таблицы/Отзывы_script_data_полные_тексты.jsonl"
    register("embedded_extract",records,"JSON script#data, извлечённый на первом этапе")
    with records.open(encoding="utf-8-sig") as f:
        selected=[r for r in map(json.loads,f) if r["status"]=="included"]
    db.executemany("INSERT INTO review VALUES (?,?,?,?,?,?,?,?,'pending')",
                   [(r["id"],r["site"],r["url"],r["title"],r["publication_date"],r["text"],"embedded_extract",r["code"]) for r in selected])

    (_,header),*survey = workbook_rows(paths["survey"])
    cohorts={"Да, живу в Казани":"current","Раньше жил(а) в Казани, сейчас нет":"former",
             "Живу рядом с Казанью, но часто бываю в городе":"nearby","Нет, я не живу и не жил(а) в Казани":"none"}
    # Skip the original platform ID, operational timestamps and contact/permission fields.
    items=[(f"Q{i+1:02}",i,str(header[i]).strip()) for i in range(4,73)]
    db.executemany("INSERT INTO survey_question VALUES (?,?,?)",[(k,i+1,label) for k,i,label in items])
    for row_number,row in survey:
        case=f"S{row_number-1:03}"
        date=dt.datetime.fromisoformat(str(row[2])).date().isoformat()
        db.execute("INSERT INTO survey_case VALUES (?,?,?,?,?,'pending')",(case,row_number,cohorts[row[4]],date,"survey"))
        db.executemany("INSERT INTO survey_answer VALUES (?,?,?)",[(case,k,None if row[i] is None else str(row[i])) for k,i,_ in items])

    for case,entry in cfg["interviews"].items():
        file=Path(entry["path"])
        register(case,file,"Основная расшифровка интервью")
        ps=list(document_paragraphs(file))
        db.execute("INSERT INTO interview VALUES (?,?,?,?,?,'pending')",
                   (case,case,int(entry["declared_full"]),entry["transcription_created"],entry["note"]))
        db.executemany("INSERT INTO interview_paragraph VALUES (?,?,?)",[(case,i,t) for i,t in ps])

    for entry in cfg["supplement"]:
        register(entry["key"],Path(entry["path"]),entry["role"])
    for i, p in enumerate(sorted(Path(cfg["mental_dir"]).glob("*")),1):
        if p.suffix.casefold() in {".png",".jpg",".qgz"}:
            register(f"MFILE{i:02}",p,"Эскиз ментальной карты, версия или проект с проверкой геометрии в отдельном аудите")

    route_snapshot = json.loads(paths["official_snapshot"].read_text(encoding="utf-8-sig"))
    db.executemany("INSERT INTO official_route VALUES (?,?,?,?,?,?)",
                   [(str(r["portal_route_id"]),"official_snapshot",r["name"],r["url"],route_snapshot["retrieved_utc"],
                     json.dumps(r,ensure_ascii=False)) for r in route_snapshot["routes"]])
    db.executemany("INSERT INTO official_object VALUES (?,?,?,?,?,?,?)",
                   [(r["object_id"],"official_objects",r["object_name"],r["scope"],r["longitude"] or None,
                     r["latitude"] or None,json.dumps(r,ensure_ascii=False)) for r in read_csv(paths["official_objects"])])
    db.executemany("INSERT INTO official_inclusion VALUES (?,?,?,?,?,?,?)",
                   [(r["portal_route_id"],int(r["position"]),r["portal_object_id"],r["object_id"],r["official_object_name"],r["scope"],"official_inclusions")
                    for r in read_csv(paths["official_inclusions"])])
    for i,p in enumerate(sorted(p for p in paths["route_dir"].rglob("*") if p.suffix.casefold() in (".geojson",".kml")),1):
        key=f"G{i:03}"
        register(key,p,"Локальный файл геометрии официального маршрута, версии сохранены отдельно")
        n_points,n_lines=geom_kinds(p)
        db.execute("INSERT INTO route_geometry_file VALUES (?,?,?,?,NULL,'pending')",(key,p.suffix.casefold()[1:],n_points,n_lines))

    (_,header),*commercial=workbook_rows(paths["commercial"])
    for n,row in commercial:
        platform=urlparse(row[0]).hostname
        db.execute("INSERT INTO commercial_offer VALUES (?,?,?,?,?,?,?,'pending')",
                   (f"C{n-1:02}",n,"commercial",platform,row[0],row[1],json.dumps(dict(zip(header,row)),ensure_ascii=False,default=str)))

    cell_path = base/"01_проверки/Ячейки_проверка.csv"
    register("hex_audit",cell_path,"Ранее проверенная геометрия и идентификаторы")
    db.executemany("INSERT INTO hex_reference VALUES (?,?,?,?,?)",
                   [(r["hex_id"],int(r["fid"]),float(r["area_m2"]),int(r["edge_cell"]),r["wkb_sha256"]) for r in read_csv(cell_path,";")])
    counts={t:db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in ("review","survey_case","survey_question","survey_answer","interview","interview_paragraph","official_route",
                      "official_object","official_inclusion","route_geometry_file","commercial_offer","hex_reference","event_time","evidence")}
    expected={"review":570,"survey_case":74,"survey_answer":74*69,"interview":4,"official_route":33,"official_object":179,
              "official_inclusion":327,"route_geometry_file":77,"commercial_offer":12,"hex_reference":11572}
    if any(counts[k]!=v for k,v in expected.items()) or db.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError(f"Unexpected counts or bad foreign keys: {counts}")
    return counts


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    cfg=json.loads(args.config.read_text(encoding="utf-8-sig"))
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as scratch:
        candidate=Path(scratch)/"research.sqlite"
        db=sqlite3.connect(candidate)
        try:
            db.executescript(SCHEMA)
            with db:
                counts=build(db,cfg)
            if db.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                raise RuntimeError("SQLite integrity check failed")
        finally:
            db.close()
        candidate.replace(args.output)
    print(json.dumps(counts,ensure_ascii=True,indent=2))


if __name__=="__main__":
    main()

