"""Читаемый отчёт и ссылки на карты, таблицы и проект."""
from html import escape
from urllib.parse import quote
from layouts import OUTPUT,label_range

STYLE="""
:root{--paper:#f4f6f3;--white:#fff;--ink:#24312a;--muted:#4f6258;--line:#dbe4dc;--green:#236d51;--rose:#963f68}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.58 'Segoe UI',Arial,sans-serif}
header{background:#193c32;color:#fff;padding:49px 5vw 37px}header p{color:#e3efe8}header>div,main,nav>div,footer{max-width:1160px;margin:auto}
h1{font-size:clamp(2.1rem,5vw,3.8rem);line-height:1.08;letter-spacing:-.035em;margin:.2em 0 .45em}
.project{font-size:.84rem;font-weight:700;letter-spacing:.1em}nav{background:white;padding:12px 5vw;border-bottom:1px solid var(--line)}
nav>div,.actions{display:flex;gap:12px 22px;flex-wrap:wrap}header a{background:#e6f0e8;border-radius:5px;padding:7px 13px;color:#1b4033;text-decoration:none;font-weight:650}
main{padding:8px 24px 38px}section{padding:24px 0;border-bottom:1px solid var(--line)}h2{font-size:clamp(1.5rem,3vw,2.15rem);margin:0 0 10px;letter-spacing:-.025em}h3{margin:19px 0 8px}
a{color:#185b45;text-underline-offset:3px}p{max-width:90ch;margin:.5em 0 1em}.muted{font-size:.92rem;color:var(--muted)}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:17px}.card{background:white;border:1px solid var(--line);border-radius:7px;padding:13px 15px}
.card img{width:100%;display:block;border:1px solid var(--line);margin:10px 0;aspect-ratio:420/297;object-fit:contain}
.card h3{margin:1px 0 9px}.card p{font-size:.94rem}
.table{overflow:auto;background:#fff;border:1px solid var(--line);border-radius:7px;margin:13px 0 19px}table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{padding:8px 11px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}th{background:#e5eee6}tbody tr:nth-child(even){background:#f8faf7}tbody tr:last-child td{border:0}.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
summary{cursor:pointer;font-weight:650}details{margin:12px 0}footer{padding:16px 24px 30px;color:var(--muted)}
@media(max-width:730px){.cards{grid-template-columns:1fr}main{padding:8px 14px 22px}header{padding:34px 18px 28px}}
"""

def E(s):
    return escape(str(s) if s is not None else "",quote=True)

def href(path,label):
    return f'<a href="{quote(path,safe="/")}">{E(label)}</a>'

def table(headers,rows):
    head="".join(f"<th scope=col>{E(x)}</th>" for x in headers)
    body=[]
    for row in rows:
        body.append("<tr>"+"".join(f'<td class="{"n" if isinstance(v,int) else "s"}">{E(v)}</td>' for v in row)+"</tr>")
    return f'<div class=table><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'

def create(root,data,rows,stats,intervals):
    names={"L1":"Л1 · Повседневное использование","AX":"Л2 · Первый визит (AX)","AY":"Л2 · Уже знаком (AY)"}
    counts=[]
    exclusions=[]
    leaders=[]
    misses=[]
    for panel,name in names.items():
        s=stats[panel]
        counts.append([name,data["panels"][panel]["answered"],data["panels"][panel]["substantive"],s["all_places"],
                       s["shown_places"],s["shown_evidence"],s["unshown_places"],s["unshown_evidence"],s["context"]])
        picked=sorted((r for r in rows if r["panel"]==panel and r["status"]=="Показано"),key=lambda r:(-r["n"],r["label"]))
        leaders.extend([[name,r["label"],r["n"],r["shape"]] for r in picked[:6]])
        absent=sorted((r for r in rows if r["panel"]==panel and r["status"]!="Показано"),key=lambda r:(-r["n"],r["label"]))
        misses.extend([[name,r["name"],r["n"],r["status"]] for r in absent[:6]])
        outside=[r for r in absent if r["status"]=="Вне городского охвата"]
        outside_evidence={e for r in outside for e in r["evidence"]}
        exclusions.append([name,len(absent)-len(outside),s["unshown_evidence"]-len(outside_evidence),
                           len(outside),len(outside_evidence)])
    unique={r["place_id"]:r for r in rows}
    recovered=[r for r in unique.values() if r["status"]=="Показано" and not r["origin"].startswith("Л1.1")]
    geo_examples=[]
    for pid in ("L1_dd47752dfe56","gorky","uritsky","blue_lakes","german_switzerland","st_slaboda","admiral"):
        r=unique[pid]
        geo_examples.append([r["name"],r["status"],r["geo_id"] or "—",r["note"].split(" https://")[0]])
    cards=[]
    for key,title,descr in [
        ("L1","Л1. Повседневное использование","Обзор города, увеличенный центр и пять наиболее часто названных мест."),
        ("L2","Л2. Рекомендации гостям","AX и AY в одинаковых обзорных и детальных рамках. Общая малиновая шкала."),
    ]:
        path="02_Карты/"+OUTPUT[key]
        cards.append(f'<article class=card><h3>{E(title)}</h3><p>{E(descr)}</p>'
                     f'<a href="{quote(path+".pdf",safe="/")}"><img src="{quote(path+".png",safe="/")}" alt="{E(title)}"></a>'
                     f'<div class=actions>{href(path+".pdf","PDF · А3")}{href(path+".png","PNG · 300 dpi")}</div></article>')
    distributions=[]
    for panel in names:
        s=stats[panel]
        distributions.append([names[panel],", ".join(f"{n}: {v}" for n,v in s["hist"].items()),
                              ", ".join(label_range(*r) for r in intervals["L1" if panel=="L1" else "L2"])])
    types=[[names[p],*[stats[p]["types"].get(k,0) for k in ("Точка","Линия","Территория")],stats[p]["recovered"]] for p in names]
    l1_counts={r["place_id"]:r["n"] for r in rows if r["panel"]=="L1" and r["status"]=="Показано"}
    html=f"""<!doctype html>
<html lang=ru><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>НИР-3 · Л2.1 · Первые карты локального слоя</title><style>{STYLE}</style></head><body>
<header><div><span class=project>НИР-3 · ЭТАП Л2.1</span><h1>Первые карты локального слоя Казани</h1>
<p>Повседневное использование по ответам опроса и места, которые участники рекомендуют гостям. Сентябрь — октябрь 2026 года.</p>
<div class=actions>{href("01_QGIS/Казань_НИР3_Л1–Л2.qgz","Открыть проект QGIS")}
{href("03_Таблицы/01_Значения.csv","Значения и ID анкет")}{href("03_Таблицы/02_Не_показано.csv","Непоказанные места")}</div>
</div></header>
<nav aria-label="Разделы"><div><a href="#maps">Карты</a><a href="#coverage">Охват</a><a href="#geo">Геометрии</a><a href="#method">Методика</a></div></nav>
<main>
<section id=maps><h2>Карты Л1 и Л2</h2><div class=cards>{''.join(cards)}</div>
<p>В Л1 чаще всего названы улица Баумана и Чёрное озеро (по {l1_counts.get("baumana",0)} участников), набережная Кабана ({l1_counts.get("L1_dd47752dfe56",0)}), KazanMall ({l1_counts.get("kazan_mall",0)}) и парк Горького ({l1_counts.get("gorky",0)}). Названные места видны и в центре, и в других частях города. Среди них Горкинско-Ометьевский лес, парк Победы и парк Урицкого.</p>
<p>В AX выделяются Казанский Кремль (35), улица Баумана (15) и Кремлёвская набережная (9). В AY среди показанных мест чаще названы Храм всех религий (5), Горкинско-Ометьевский лес, Лядской сад и Русско-Немецкая Швейцария (по 4). Речь идёт о рекомендациях участников в двух разных ситуациях.</p>
{table(["Панель","Место","Участников","Отображение"],leaders)}
</section>
<section id=coverage><h2>Что удалось отобразить</h2>
{table(["Панель","Ответили","Содержательные ответы¹","Мест / типов в сводке","Показано мест","Показано свидетельств",
        "Осталось мест / типов","Осталось свидетельств","Контекст без ID"],counts)}
<p class=muted>¹ По статусам Л1.1. В число ответивших входят, например, ответы «не знаю». Свидетельство — строка с отдельным ID, а число на карте считается по уникальным анкетам для конкретного места. Контекстные строки без ID места приведены отдельно. Они могут относиться к ответам с уже нанесёнными местами.</p>
<p>По трём панелям показано {stats["shown_unique_places"]} различных ID мест из {stats["total_unique_places"]}. С ними связаны {stats["shown_unique_evidence"]} свидетельств. Ещё {stats["unshown_unique_evidence"]} свидетельств с ID места относятся к непоказанным объектам. Один объект может присутствовать в нескольких показателях, поэтому число уникальных мест не получают сложением строк панелей.</p>
{table(["Панель","Точки","Линии","Территории","Дополнены геометрией на Л2.1"],types)}
<h3>Причины исключения из карт</h3>
{table(["Панель","Географическая неопределённость · мест / типов","Свидетельств",
        "Вне городского охвата · мест / типов","Свидетельств"],exclusions)}
<h3>Наиболее частые непоказанные ответы</h3>
{table(["Панель","Место или формулировка","Участников","Причина"],misses)}
<p>Общие упоминания центра, парков и набережных сохраняются в исходном виде. Для именованных территорий со спорным контуром или заведений с неустановленным филиалом есть отдельные строки с решением. Загородные рекомендации перечислены среди непоказанных. {href("03_Таблицы/02_Не_показано.csv","Полный список")}</p>
</section>
<section id=geo><h2>Как проверена геометрия</h2>
<p>Переиспользованы объекты класса А из существующего проекта. Для {len(recovered)} дополнительных ID проверены именованные полигоны, оси улиц, опорные точки и береговые дорожки. В таблице соответствий указаны исходный слой, FID или OSM ID и источник. Частоты прежних туристских и локальных слоёв не использованы. {href("03_Таблицы/03_Соответствие_геометрии.csv","Соответствие геометрии")}</p>
{table(["Объект","Решение","ID геометрии","Основание"],geo_examples)}
<p>Набережная Кабана показана сверенными пешеходными участками у Нижнего Кабана, включая настилы из снимка OSM. Частота относится ко всему названному месту. Голубые озёра рекомендовали 5 участников AY. Три проверенных контура лежат за городской границей, поэтому запись осталась в таблице. Для Старо-Татарской слободы найдено официальное описание и точечная запись OSM. До появления проверенного контура частоты слободы доступны в таблице. <a href="https://parkikazani.ru/park/naberezhnaya-ozera-kaban/">Дирекция парков Казани</a> · <a href="https://go.kzn.ru/excursions/ekskursiia-k-volsebnym-golubym-ozeram">Три Голубых озера</a> · <a href="https://go.kzn.ru/places/staro-tatarskaia-sloboda">Старо-Татарская слобода</a> · <a href="https://www.openstreetmap.org/node/3688565521">Запись OSM</a></p>
</section>
<section id=method><h2>Единица подсчёта и оформление</h2>
<p>Использованы листы 05, 11, 20, 21, 24 и 31 файла Л1.1. ID и состав групп сверены по листам 02, 04 и 18. Для Л1 взято объединение H+AE+AH. Один участник учитывается один раз на место, даже если назвал его в нескольких вопросах. В Л2 наборы AX и AY рассчитаны самостоятельно. Исходные ответы доступны по ID свидетельства и ячейке S01. {href("03_Таблицы/04_Трассировка_свидетельств.csv","Трассировка")}</p>
<p>Цвет показывает класс числа участников. Точка обозначает именованный объект, линия — ось, полигон — контур территории. Градации рассчитаны методом естественных разрывов Дженкса на отображённых частотах. Для Л2 использовано совместное распределение значений AX и AY исключительно при выборе цветовой шкалы.</p>
{table(["Панель","Распределение n: число мест","Интервалы шкалы"],distributions)}
<p>Геометрия и hex_id всех 11 572 ячеек сетки 250 м сверены с исходным слоем. Сетка доступна в проекте как справочный слой. Частоты показаны на объектах. Подложка сохраняет улицы и воду по обе стороны городской границы в пределах охвата макетов.</p>
<p>Данные описывают набор названных мест в этой выборке. Для оценки потоков, регулярности посещения, нагрузки и территориального охвата практик потребуются самостоятельные измерения. {href("04_Код/Воспроизводимость.txt","Порядок пересборки")}</p>
</section>
</main><footer>НИР-3 · Л2.1 · Казань · Объектные частоты опроса</footer></body></html>"""
    (root/"Л2.1_Отчёт.html").write_text(html,encoding="utf-8")
