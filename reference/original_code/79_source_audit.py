import csv, datetime as dt, hashlib, json, re, sqlite3, sys, tempfile, zipfile
from collections import Counter
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

from openpyxl import load_workbook
from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")
D = Path("D:/ИТМО/НИР-3")
U = Path("C:/Users/Vlada")
DESK = U/"Desktop/вкр"
OLD = U/"Documents/Codex/2026-10-01/1-2-gis-qgis-kml-geojson"
OFF = OLD/"outputs/Казань_официальные_объекты_ИТОГ_20261027"
OUT = Path("outputs/НИР-3_рабочие_файлы")
AUDIT = OUT/"01_проверки"
DATA = OUT/"03_промежуточные_таблицы"
DATA.mkdir(exist_ok=True)
PROJECT = D/"QGIS/Казань_НИР3_все_результаты.qgz"
CORPUS = D/"туристский слой/Итоговый корпус туристских отзывов_2026-10-29"
HTML = CORPUS/"Отчёт_об_итоговом_корпусе.html"
SURVEY = next((U/"Downloads").glob("2026-11-10 Опрос*.xlsx"))
PREVIOUS_SURVEY = next(D.glob("2026-10-27 Опрос*.xlsx"))
REVIEW_FILES = [DESK/"Частота упоминаний туристами объектов.xlsx",DESK/"топ 10 мест упомянутых туристами в отзывах+сезонность.xlsx"]
OFF_OBJECTS = OFF/"01_Уникальные_объекты_официального_предложения.csv"
OFF_ROUTES = OFF/"02_Все_включения_объектов_в_маршруты.csv"
ROUTES_SNAPSHOT = OLD/"work/portal_route_recovery_20261027/portal_routes_snapshot.json"
LOCAL_CASES = D/"QGIS/Таблицы/Локальное_поле/Состав_интервью_и_связь_с_картами.csv"
NIR1 = DESK/"нир 1/16.01. Романова В. Отчет по НИР-1.pdf"
NIR2 = DESK/"НИР-2 готовый.pdf"

def sha(data): return hashlib.sha256(data).hexdigest()

def csv_read(path, delimiter=","):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delimiter))

def csv_save(path, fields, rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";")
        w.writerow(fields)
        w.writerows(rows)

def json_save(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")

def sheet(path):
    wb=load_workbook(path,read_only=True,data_only=True)
    try: return [tuple(r) for r in wb.worksheets[0].values if any(v is not None and str(v).strip() for v in r)]
    finally: wb.close()

class EmbeddedJSON(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=False
        self.matches=[]
    def handle_starttag(self,tag,attrs):
        if tag=="script" and dict(attrs).get("id")=="data":
            self.matches.append([])
            self.active=True
    def handle_endtag(self,tag):
        if tag=="script": self.active=False
    def handle_data(self,data):
        if self.active: self.matches[-1].append(data)

h=EmbeddedJSON()
html_bytes=HTML.read_bytes()
h.feed(html_bytes.decode("utf-8-sig"))
assert len(h.matches)==1
reviews=json.loads("".join(h.matches[0]))
review_by_id={r["id"]:r for r in reviews}
assert len(review_by_id)==len(reviews) and all(r["text"].strip() and r["publication_date"] for r in reviews)
included={r["id"]:r for r in reviews if r["status"]=="included"}
text_check=[(r["id"],len(r["text"]),r["chars"]) for r in reviews if len(r["text"])!=r["chars"]]
if text_check: print("Different text lengths",len(text_check))
corpus_rows={r["id"]:r for r in map(json.loads,(CORPUS/"corpus.jsonl").read_text(encoding="utf-8-sig").splitlines())}
corpus_match=sum(r["text"]==corpus_rows.get(k,{}).get("text") for k,r in included.items())
with (DATA/"Отзывы_script_data_полные_тексты.jsonl").open("w",encoding="utf-8",newline="\n") as f:
    for r in reviews: f.write(json.dumps(r,ensure_ascii=False)+"\n")
cstats={status:{"n":len(rows),"from":min(r["publication_date"][:10] for r in rows),
                "to":max(r["publication_date"][:10] for r in rows),
                "site":dict(Counter(r["site"] for r in rows))}
        for status in sorted({r["status"] for r in reviews})
        if (rows:=[r for r in reviews if r["status"]==status])}

survey_header,*survey=sheet(SURVEY)
old_header,*old_survey=sheet(PREVIOUS_SURVEY)
assert len({r[0] for r in survey})==len(survey)
sr_dates=[dt.datetime.fromisoformat(r[2]).date().isoformat() for r in survey]
surv_status=Counter(r[4] for r in survey)
csv_save(DATA/"Опрос_заполненность_полей.csv",("столбец_Excel","вопрос_или_поле","заполнено","из_анкет"),
         ((i+1,label,sum(i<len(row) and row[i] is not None and str(row[i]).strip()!="" for row in survey),len(survey))
          for i,label in enumerate(survey_header) if i!=74))
csv_save(DATA/"Опрос_состав_выборки.csv",("статус","анкет"),surv_status.items())

case_rows=csv_read(LOCAL_CASES,";")
official=csv_read(OFF_OBJECTS)
routes=csv_read(OFF_ROUTES)
commercial_header,*commercial=sheet(DESK/"Экскурсии.xlsx")
norm_titles=lambda x: " ".join(x.split()).casefold()
route_ids={r["portal_route_id"] for r in routes}
distinct_route_entries={(r["portal_route_id"],r["position"]) for r in routes}
snap=json.loads(ROUTES_SNAPSHOT.read_text(encoding="utf-8-sig"))
print("SNAPSHOT",list(snap) if isinstance(snap,dict) else type(snap))
print("CASES",[(c["case_id"],c["map_case"]) for c in case_rows])
route_dir=U/"Desktop/маршруты тур"
geo_paths=list(route_dir.rglob("*.geojson"))
kml_paths=list(route_dir.rglob("*.kml"))
route_geoms=Counter()
route_geom_files=Counter()
for p in geo_paths:
    raw=json.loads(p.read_text(encoding="utf-8-sig"))
    kinds={f.get("geometry",{}).get("type") for f in raw.get("features",[]) if f.get("geometry")}
    route_geoms.update(f["geometry"]["type"] for f in raw.get("features",[]) if f.get("geometry"))
    route_geom_files.update(kinds)
kml_line_files=sum(b"<LineString" in p.read_bytes() for p in kml_paths)

hex_ref={}
link_stats={}
grid_matches=[]
source_tables=[]
local_stats={}
with zipfile.ZipFile(PROJECT) as z, tempfile.TemporaryDirectory(prefix="nir3-data-") as scratch:
    names=[n for n in z.namelist() if n.endswith(".gpkg")]
    filenames={}
    for n in names:
        p=Path(scratch)/n
        p.write_bytes(z.read(n))
        filenames[n]=p
    def open_db(pattern):
        p=next(p for n,p in filenames.items() if pattern in n)
        return closing(sqlite3.connect(p.resolve().as_uri()+"?immutable=1",uri=True))
    with open_db("all_data") as c:
        hex_ref=dict(c.execute("SELECT hex_id,geom FROM hex_tourism_counts"))
        official_matches={r[0] for r in c.execute("SELECT object_id FROM official_objects")}
        off_overlap=len(official_matches & {r["object_id"] for r in official if r["scope"]=="inside_city"})
        workbook_offers={norm_titles(r[1]) for r in commercial}
        stored_offers={norm_titles(r[0]) for r in c.execute("SELECT title FROM commercial_offers")}
    # OGR can change the GeoPackage envelope while preserving WKB. Use the spec envelope flags.
    def wkb(g):
        envelope_doubles=(0,4,6,6,8)[(g[3]>>1)&7]
        return g[8+envelope_doubles*8:]
    for name,p in filenames.items():
        with closing(sqlite3.connect(p.resolve().as_uri()+"?immutable=1",uri=True)) as c:
            for table,kind,srs in c.execute("SELECT table_name,data_type,srs_id FROM gpkg_contents ORDER BY table_name"):
                n=c.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                source_tables.append((name,table,kind,srs,n))
                if table not in {"review_hex_570","local_survey_hex","local_interview_hex","local_mental_map_hex",
                                 "service_hex_250","transport_hex_250","walk_hex_250","barrier_hex_250",
                                 "heritage_hex_250"}: continue
                rows=list(c.execute(f'SELECT hex_id,geom FROM "{table}"'))
                distinct={k for k,_ in rows}
                hit=sum(k in hex_ref and wkb(g)==wkb(hex_ref[k]) for k,g in rows)
                grid_matches.append((table,n,len(distinct),len(distinct-hex_ref.keys()),len(hex_ref.keys()-distinct),hit,srs))
    with open_db("reviews570") as c:
        links=list(c.execute("SELECT review_id,place_key,place_name,hex_id,geo_kind,sentiment,seasons,scenarios,problems,url FROM review_spatial_link"))
        ids={r[0] for r in links}
        assert ids<=included.keys()
        assert len({(r[0],r[1]) for r in links})==len(links)
        assert all(r[-1]==included[r[0]]["url"] for r in links)
        assert all(r[3] in hex_ref for r in links if r[3])
        by_id=Counter(r[0] for r in links)
        by_geo=Counter((r[4],bool(r[3])) for r in links)
        link_stats=dict(links=len(links),reviews=len(ids),review_without_links=len(included.keys()-ids),
                        points_with_hex=sum(1 for r in links if r[3]),
                        reviews_with_hex=len({r[0] for r in links if r[3]}),
                        by_geo=[dict(geometry=k,hex_id=int(b),n=n) for (k,b),n in sorted(by_geo.items())],
                        registry=list(c.execute("SELECT geo_kind,count(*) FROM review_spatial_registry GROUP BY geo_kind")))
        csv_save(DATA/"Отзывы_проверка_по_ID.csv",("review_id","site","publication_date","status","chars_text","archive_links","audit"),
                 ((r["id"],r["site"],r["publication_date"],r["status"],len(r["text"]),by_id[r["id"]],
                   "есть строки в архиве" if by_id[r["id"]] else ("проверить вручную" if r["status"]=="included" else "вне рабочей выборки"))
                  for r in reviews))
        csv_save(DATA/"Отзывы_архивные_связи.csv",("review_id","place_key","place_name","hex_id","geo_kind","sentiment","seasons","scenarios","problems","url"),
                 links)
    with open_db("local_field") as c:
        local_stats=dict(evidence=c.execute("SELECT source_type,count(*),count(DISTINCT case_id) FROM local_coded_evidence GROUP BY source_type").fetchall(),
                         geocoding=c.execute("SELECT source_type,geo_status,count(*) FROM local_coded_evidence GROUP BY source_type,geo_status").fetchall(),
                         cases=c.execute("SELECT cohort,eligible,count(*) FROM local_survey_cases GROUP BY cohort,eligible").fetchall())
    with open_db("transport_250") as c:
        stop_cols=[x[1] for x in c.execute("pragma table_info(transport_stops)")]
        transit=c.execute("SELECT mode,inside_city,count(*) FROM transport_stops GROUP BY mode,inside_city").fetchall()
csv_save(AUDIT/"Сверка_сеток_слоёв.csv",("table","count","unique_id","unknown_id","grid_cells_without_row","same_wkb","epsg"),grid_matches)
csv_save(AUDIT/"Таблицы_вложенных_GPKG.csv",("attachment","table","data_type","srs_id","records"),source_tables)
checks=dict(
    project_tables=len(source_tables),
    reports={p.name:len(PdfReader(p).pages) for p in (NIR1,NIR2)},
    corpus=dict(records=len(reviews),status=cstats,nonempty=len(reviews),text_char_errors=len(text_check),matches_corpus_jsonl=corpus_match,
                stored_corpus_n=len(corpus_rows),source_html_sha256=sha(html_bytes),archive_link=link_stats),
    survey=dict(n=len(survey),columns=len(survey_header),dates=[min(sr_dates),max(sr_dates)],cohorts=dict(surv_status),
                identical_to_previous=survey_header==old_header and {r[0]:r for r in survey}=={r[0]:r for r in old_survey}),
    local=dict(n_interview=len(case_rows),n_mental=len([r for r in case_rows if r["map_case"]]),archive=local_stats),
    official=dict(inclusions=len(routes),unique_route_position=len(distinct_route_entries),routes=len(route_ids),
                  objects=len(official),objects_city_match=off_overlap,project_objects=len(official_matches),
                  scope=dict(Counter(r["scope"] for r in official)),raw_geojson=len(geo_paths),raw_geojson_files_by_kind=dict(route_geom_files),
                  raw_kml=len(kml_paths),raw_kml_line_files=kml_line_files),
    commercial=dict(n=len(commercial),platforms=dict(Counter(r[0] for r in commercial)),match_offer_titles=workbook_offers==stored_offers),
    transit=transit,
)
json_save(AUDIT/"Проверка_источников.json",checks)

pngs=[U/"AppData/Local/Temp"/("codex-clipboard-"+key+".png") for key in ("ea90c859-4480-467f-98ce-8f67b1dfc056","51f4c9dd-757d-4156-a96a-20a3df4f9b46")]
files=[PROJECT,NIR1,NIR2,HTML,CORPUS/"corpus.jsonl",SURVEY,PREVIOUS_SURVEY,
       DESK/"Экскурсии.xlsx",*REVIEW_FILES,LOCAL_CASES,OFF_OBJECTS,OFF_ROUTES,ROUTES_SNAPSHOT,
       DESK/"Основная карта – Казань генеральный план.pdf",*pngs]
csv_save(AUDIT/"Исходники_SHA256.csv",("absolute_path","bytes","sha256"),
         ((str(p),p.stat().st_size,sha(p.read_bytes())) for p in files))
print(json.dumps(checks,ensure_ascii=False,indent=2))

