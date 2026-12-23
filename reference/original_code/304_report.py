"""Генерация автономного HTML-отчёта из тех же таблиц, что и Excel."""
from collections import Counter
from html import escape
from pathlib import Path

STYLE = """
:root{color-scheme:light;--ink:#172d32;--muted:#4a6064;--paper:#f2f5f2;--white:#fff;--line:#dce6df;--accent:#236b65;--warm:#a65932}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.62 'Segoe UI',Arial,sans-serif}
header{background:#163a3e;color:white;padding:58px 5vw 44px}
header p{color:#d5e7e0;max-width:760px}
header>div,nav>div,main,footer{max-width:1160px;margin:auto}
h1{max-width:900px;font-size:clamp(2.1rem,5vw,4rem);line-height:1.08;margin:.3em 0;letter-spacing:-.035em}
.eyebrow{font-size:.86rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase}
.buttons{display:flex;flex-wrap:wrap;gap:12px}
.button{border:1px solid #91b5ae;padding:8px 15px;color:white;border-radius:6px;font-weight:600;text-decoration:none}
.button.primary{background:#e1f0e7;color:#173637}
nav{background:white;border-bottom:1px solid var(--line);padding:12px 5vw}
nav div{display:flex;gap:8px 24px;flex-wrap:wrap}
nav a{font-size:.91rem;font-weight:650}
a{color:#175c59;text-underline-offset:3px}
main{padding:10px 24px 36px}
section{padding:26px 0;border-bottom:1px solid #ccdcd2;scroll-margin-top:16px}
section h2{font-size:clamp(1.5rem,3vw,2.25rem);margin:0 0 10px;letter-spacing:-.025em}
section h3{font-size:1.15rem;margin:24px 0 8px}
p{margin:.55em 0 1em;max-width:85ch}
.hint{color:var(--muted);font-size:.92rem}
.table{overflow:auto;background:white;border:1px solid var(--line);border-radius:8px;margin:14px 0 22px}
table{border-collapse:collapse;width:100%;font-size:.91rem}
th,td{padding:9px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#e1eee7;font-weight:700}
tr:last-child td{border-bottom:0}
td.n{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
tbody tr:nth-child(even){background:#f8faf8}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}
figure{padding:18px;margin:14px 0;background:white;border:1px solid var(--line);border-radius:8px}
figcaption{font-weight:700;margin-bottom:10px}
.bar-row{display:grid;grid-template-columns:minmax(130px,1fr) minmax(90px,1fr) 3.1rem;gap:10px;align-items:center;margin:.5rem 0;font-size:.91rem}
.bar-track{background:#e6eeea;height:.62rem;border-radius:.5rem;overflow:hidden}
.bar{height:100%;width:var(--width);background:var(--accent)}
.bar.alt{background:var(--warm)}
.bar-num{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
.notes{background:#e8f1eb;border-left:4px solid #4b7f71;padding:13px 16px;margin:16px 0}
.case{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 0}
.case article{background:white;border:1px solid var(--line);padding:12px 15px;border-radius:7px}
.case h3{margin:0 0 4px}
.case p{margin:.25em 0}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}
.gallery figure{margin:0;padding:12px}
.gallery img{width:100%;height:150px;object-fit:contain;display:block}
.gallery figcaption{font-size:.87rem;margin:8px 0 0}
summary{font-weight:650;cursor:pointer}
footer{padding:20px 24px 40px;color:var(--muted);font-size:.87rem}
@media(max-width:800px){.two,.case{grid-template-columns:1fr}main{padding:6px 15px 28px}.bar-row{grid-template-columns:minmax(110px,1fr) minmax(55px,1fr) 2.6rem}header{padding:40px 20px 32px}}
@media print{body{background:white;font-size:11pt}header{background:white;color:var(--ink);padding:0}header p{color:var(--ink)}nav,.buttons{display:none}main{padding:0}table{font-size:9pt}tr,figure,.case article{break-inside:avoid}section{padding:14px 0}}
"""

def E(x):
    return escape(str(x) if x is not None else "", quote=True)

def table(headers, rows):
    head="".join(f"<th scope=col>{E(label)}</th>" for label in headers)
    body="".join("<tr>"+"".join(f'<td class="{"n" if isinstance(v,(int,float)) else "s"}">{E(v)}</td>' for v in row)+"</tr>" for row in rows)
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

def bars(title, data, total, subtitle="", alt=False):
    rows=[]
    for name,n in data:
        rows.append(f'<div class="bar-row"><span>{E(name)}</span><div class="bar-track" aria-hidden="true"><div class="bar {"alt" if alt else ""}" style="--width:{100*n/total:.3f}%"></div></div><span class="bar-num">{n}</span></div>')
    return f"<figure><figcaption>{E(title)}</figcaption>{''.join(rows)}<p class=hint>{E(subtitle)}</p></figure>"

def write_report(path, t, grid, lookup):
    people=t["02_Участники"][1:75]
    interviews=t["02_Участники"][-6:]
    group=Counter(p[3] for p in people)
    first=min(p[5] for p in people)[:10]
    last=max(p[6] for p in people)[:10]
    fmt=lambda iso: ".".join(reversed(iso.split("-")))
    counts=t["05_Опрос_места"][1:]
    themes=t["06_Опрос_темы"][1:]
    survey=t["04_Опрос_свидетельства"][1:]
    current={p[0] for p in people if p[3]=="Нынешние"}
    current_ev=[e for e in survey if e[1] in current]
    current_n=len(current)
    iv=t["07_Интервью"][1:]
    certain=sum("требуется" not in x[8].lower() for x in iv)
    bb={rid:lookup[rid,"Q_BB"] for rid in current}
    bp={rid:lookup[rid,"Q_BP"] for rid in current}
    ba=Counter(lookup[rid,"Q_BA"][5] for rid in current)
    bo=Counter(lookup[rid,"Q_BO"][5] for rid in current)
    ba_yes=ba["Да"]+ba["Скорее да"]
    bo_yes=bo["Да"]+bo["Скорее да"]
    bq=Counter(lookup[rid,"Q_BQ"][5] for rid in current)
    bq_agree=sum(n for answer,n in bq.items() if answer.startswith(("Полностью согласен","Скорее согласен")))
    bbc=Counter(a[4] for a in bb.values())
    bpc=Counter(a[4] for a in bp.values())
    bb_named={e[1] for e in current_ev if e[3]=="Q_BB" and e[5]=="Туристская многолюдность" and e[8]}
    bb_clear={e[1] for e in current_ev if e[3]=="Q_BB" and e[5]=="Туристская многолюдность" and e[8] and
              e[15]!="Неопределённый объект" and not e[9].startswith("Центр —")}
    n_maps=len({m[1] for m in t["08_Ментальные_карты"][1:]})
    n_elements=len(t["09_Элементы_карт"])-1
    n_routes=len(t["10_Маршруты"])-1
    counts_tabs=[]
    for q,cat,label in [
        ("H+AE+AH","Использование","Назвали среди используемых"),
        ("Q_AH","Положительная оценка","Положительная оценка, одиночный объект"),
        ("Q_AG","Явное избегание","Явно описали избегание"),
        ("Q_AG","Конкретное неудобство","Причина в ответе об избегании"),
        ("Q_AW","Неприятная оценка","Назвали среди неприятных"),
        ("Q_AX","Рекомендация впервые","Рекомендация для первого визита"),
        ("Q_AY","Рекомендация знакомому с городом","Рекомендация знакомому с городом"),
        ("Q_AZ","Редко показывают","Места, которые редко показывают"),
        ("Q_BB","Туристская многолюдность","Места туристской многолюдности"),
        ("Q_BP","Ограничить популяризацию","Пожелание о популяризации"),
    ]:
        candidates=[r for r in counts if r[:3]==["Нынешние",cat,q]]
        if q!="Q_BP":
            candidates=candidates[:4]
        for row in candidates:
            counts_tabs.append([label,q,row[4],row[6],row[8],row[9],row[10],row[3]])
    def top_theme(q):
        return [(r[3],r[4]) for r in themes if r[0]=="Нынешние" and r[2]=="Q_"+q][:6]
    distributions=[[option,ba[option],bo[option]] for option in ("Да","Скорее да","Скорее нет","Нет","Затрудняюсь ответить")]
    source_rows=[
        [row[0],row[1],row[2],row[6]] for row in t["01_Источники"][1:] if row[0] not in ("S00","S24")
    ]
    qa_cases=[row for row in t["12_Проверка"][1:] if row[0]=="Пример проверки"]
    discrepancy=[row for row in t["12_Проверка"][1:] if row[0]=="Сверка рисунка"]
    crop_rows=[row for row in t["12_Проверка"][1:] if row[0]=="Чтение рисунка"]
    photos="".join(f'<figure><a href="{E(row[5].split(" | ")[0])}"><img src="{E(row[5].split(" | ")[0])}" alt="{E(row[1]+" "+row[3])}"></a><figcaption>{E(row[1]+" · "+row[3])}</figcaption></figure>' for row in crop_rows)
    html=f"""<!doctype html>
<html lang=ru><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>НИР-3 · Л1 · Локальные данные Казани</title><style>{STYLE}</style></head><body>
<header><div><span class=eyebrow>НИР-3 · Этап Л1</span>
<h1>Локальные данные Казани</h1>
<p>Первичный анализ опроса жителей, интервью и ментальных карт. Данные опроса собраны с {fmt(first)} по {fmt(last)}.</p>
<div class=buttons><a class="button primary" href="Л1_Локальные_данные.xlsx">Открыть Excel</a><a class=button href="Воспроизводимость.txt">Как пересобрать материалы</a></div>
</div></header>
<nav aria-label="Разделы отчёта"><div><a href="#sample">Выборка</a><a href="#survey">Опрос</a><a href="#interviews">Интервью</a><a href="#maps">Рисунки</a><a href="#review">Проверка</a><a href="#sources">Источники</a></div></nav>
<main>
<section id=sample><h2>Состав данных</h2>
<p>В исходном Excel {len(people)} уникальных ID. Основная группа включает {current_n} нынешних жителей Казани. В Excel отдельно можно отфильтровать три остальные группы. Интервью охватывают {len(interviews)} отдельных случаев.</p>
{table(["Статус в анкете","Участников"],group.items())}
<p class=hint>Опрос содержит {len(survey)} кодированных свидетельств, из них {len(current_ev)} в основной группе. В это число входят отмеченные варианты, фрагменты свободного текста и выделенные упоминания мест. Частоты рассчитываются по участникам.</p>
</section>
<section id=survey><h2>Первичные результаты опроса</h2>
<div class=two>
{bars("Есть места, где туристов слишком много",[(x,ba[x]) for x,_,_ in distributions],current_n,"BA · 63 нынешних жителя")}
{bars("Есть места, которые лучше не популяризировать",[(x,bo[x]) for x,_,_ in distributions],current_n,"BO · 63 нынешних жителя",True)}
</div>
<p><strong>{ba_yes} из {current_n}</strong> ответили «да» или «скорее да» на вопрос BA. В BB {bbc["Содержательно"]} дали содержательный текст, {len(bb_named)} назвали место или участок в контексте многолюдности, у {len(bb_clear)} есть хотя бы одно достаточно определённое название. Ответ BB73 отдельно описывает туристскую функцию Баумана. Ещё один подходящий участник пропустил BB.</p>
<p><strong>{bo_yes} из {current_n}</strong> выбрали «да» или «скорее да» на вопрос BO. В BP {bpc["Содержательно"]} дали содержательное уточнение, {bpc["Пусто"]} оставили поле пустым, {bpc["Технический символ"]} поставил подчёркивание. Двое прямо пояснили пожелание сохранением природного характера или места (BP62, BP64). Остальные содержательные уточнения перечисляют места и типы мест. В группе бывших жителей отдельно зафиксировано пожелание сохранить тишину Горкинско-Ометьевского леса (BP48).</p>
<div class=notes>В BA и BO 63 ответа на каждый вопрос. В BB знаменатель 45 учитывает все содержательные уточнения, включая BB73. В BP знаменатель 5. Доли остальных показателей и ID анкет доступны в Excel.</div>
<p><strong>{bq_agree} из {current_n}</strong> нынешних жителей полностью или скорее согласны, что за пределами популярных туристических маршрутов есть интересные места (BQ). Какие места могли бы быть интересны и при этом редко показываются, участники отвечали отдельно в AZ.</p>
<h3>Названные места по отдельным показателям</h3>
{table(["Показатель","Вопрос","Место","Участников","Ответили","Пусто","Неприменимо","ID места"],counts_tabs)}
<p class=hint>Показаны первые четыре строки каждого показателя по частоте, включая широкие территории, если они так названы. В BP показаны все строки. Полная сводка с ID анкет и свидетельств находится на листе 05.</p>
<div class=two>
{bars("Что ценят в названных местах",top_theme("AI"),current_n,"AI–AT · число участников из 63, отметивших вариант")}
{bars("Что, по мнению участников, может мешать",top_theme("BC"),current_n,"BC–BL · гипотетический вопрос, число участников из 63",True)}
</div>
<p>В множественном выборе один человек может отметить несколько причин. Причины симпатии сохраняются на уровне ответа, если в AH перечислено несколько мест. Столбцы BC–BL описывают возможные последствия. Отдельный прямой вопрос о согласии с ростом туристской нагрузки отсутствует.</p>
<details><summary>Другие темы опроса</summary>
{table(["Вопрос","Тема или вариант","Нынешних жителей"],[[q,label,n] for q in ("I","T","AC","AG","AW") for label,n in top_theme(q)])}
</details>
</section>
<section id=interviews><h2>Интервью и повседневные практики</h2>
{table(["ID","Участник","Проживание на момент интервью","Основание","Текстовые материалы","Рисунок"],[i[:6] for i in interviews])}
<p>В таблице интервью {len(iv)} фрагмента, включая {len(iv)-certain} смешанных блока для сверки. У Данилы отмечено шесть последовательных частей по сбросам времени. В расшифровках Whisper одинаковая помета SPEAKER может относиться к обеим ролям. Локатор сочетает источник, абзац и таймкод, где он имеется.</p>
<div class=case>
<article><h3>Мосты как опора для объяснения города</h3><p>Алёна прямо описывает три моста как точки отсчёта. У Владимира они соединяют части города и сходятся к центру.</p><p class=hint>S05 03:31.98 · S04 01:28.35 и 02:53.26 · M05 и M06</p></article>
<article><h3>Практики сохраняются во времени по-разному</h3><p>У Аделя школьные секции, поездки в центр и поездки на учёбу относятся к разным периодам. У Ирины выбор маршрута зависел от расположения остановок, пробок и возможности пройти пешком.</p><p class=hint>S02 P024, P046 · S03 30:14.44–35:33.84</p></article>
<article><h3>Одна улица допускает несколько оценок</h3><p>Данила использовал Баумана для встреч и описывает скопление людей. Алина говорит о шуме и неудобном переходе у Кольца. Эти ответы кодируются раздельно.</p><p class=hint>S02 P036, P168, P329, P337 · S15 P029</p></article>
<article><h3>Оценки и посещение набережной и аквапарка</h3><p>Данила положительно отзывается о виде на воду и перспективе Кремлёвской набережной и отдельно говорит о том, что ей не пользуется. Адель избегает аквапарка в туристский сезон из-за наплыва.</p><p class=hint>S02 P029, P148–160</p></article>
</div>
<h3>Два источника Ирины</h3>
{table(t["16_Сверка_Ирины"][0],t["16_Сверка_Ирины"][1:])}
</section>
<section id=maps><h2>Ментальные карты и подтверждённые перемещения</h2>
<p>Доступны рисунки {n_maps} участников. У Алины два доступных листа. Три рисунка из НИР-2 сопоставлены с именными сканами и конспектами. Остальные проверены по имени и содержанию интервью. Первично разобрано {n_elements} элементов, {len(t["15_Оценки_на_картах"])-1} связей со смысловыми оценками и {n_routes} записей о явно описанных перемещениях по опросу и интервью.</p>
{table(["Карта","Участник","Источник и рисунок","Читаемость","Основание соответствия"],[[m[0],m[2],m[3]+" · "+m[6],m[12],m[15]] for m in t["08_Ментальные_карты"][1:]])}
<p>Например, часы на Баумана относятся к узлу на M02, потому что Алина описывает их как место встреч (S02 P033). На M04 квадраты с «М» расшифровываются по словам Данилы (S02 P111). Субъективный сектор «Жуть» сохраняется со своим контуром и значением из интервью (S02 P094, P294, P397). Линии поездок Ирины разбираются вместе с описаниями из двух текстов (S02 P046, S03 30:14.44–42:46.24).</p>
<h3>Увеличенные фрагменты для сверки</h3>
<div class=gallery>{photos}</div>
<h3>Расхождения и открытые вопросы</h3>
{table(["Карта","Текст","Расхождение / неопределённость","Что сверить"],[[r[1],r[4],r[3],r[5]] for r in discrepancy])}
</section>
<section id=review><h2>Методика и контроль качества</h2>
<p>Анкета привязана к исходному ID и строке. Листы 04, 07 и 09 сохраняют локаторы для опроса, интервью и рисунков. Лист 14 содержит контекст ответов, лист 18 — знаменатели, лист 12 — решения и очередь ручной сверки. Для интервью P указывает номер абзаца Word, а D — отрезок между сбросами таймкодов Данилы.</p>
<p>Нормализация использует существующий справочник и дополнительные правила. Сад «Эрмитаж» и центр «Эрмитаж-Казань» различаются при наличии уточнения. «Эрмитаж» без уточнения, «набережная» и театр Камала без версии остаются отдельными записями. Привязка крупной территории сохраняется на её уровне.</p>
<details><summary>Примеры преобразования исходных ответов</summary>
{table(["Локатор","Случай","Исходный фрагмент","Решение"],[[r[1],r[3],r[4],r[5]] for r in qa_cases])}
</details>
<p>Программные проверки охватывают уникальность анкет, соответствие фрагментов выгруженным ответам и трассировку сводок к уникальным ID. Точечный повторный просмотр выявил ошибку при разборе обратного порядка слов в BB49 и помог отделить туристскую функцию улицы от оценки многолюдности в BB73. Три анкеты одновременно выбирают возможные помехи и вариант «Жителям это не мешает». Оба варианта видны в Excel.</p>
<p>Выборка описывает опрошенных, а интервью — опыт шести случаев. Открытые ответы закодированы предварительно, словарный поиск может пропускать редкие названия и неверно определять референт. Доступны полные ответы для повторного чтения. Автоматические расшифровки сохраняют ошибки речи и смены ролей. Рисунки передают субъективный масштаб, контуры и избирательное внимание.</p>
<p>Для продолжения сверить неоднозначные названия и границы, пройти список неподхваченных фрагментов, проверить таймкоды смешанных реплик по аудио при наличии, уточнить цвета и перекрытия линий на оригиналах. После сверки можно фиксировать достоверные географические привязки.</p>
</section>
<section id=sources><h2>Источники и пространственная основа</h2>
<p>В НИР-1 использована постановка исследования, в НИР-2 — описание ментального картирования и категории Линча. Редакция НИР-2 из 107 страниц содержит рисунки на с. 104–105, редакция из 111 страниц — на с. 108–109. Excel и общий DOCX найдены под именами без суффикса «(1)». Полные пути и контрольные суммы находятся на листе 01.</p>
<p>Пространственная основа S16–S17 содержит слой <code>hex_reference</code> из {grid[0]} уникальных гексагонов с исходным параметром размера {int(grid[2])} м. Справочник S18 используется для идентификаторов мест. Аналитические пороги Т3 в локальную базу не включены.</p>
<details><summary>Реестр файлов</summary>{table(["Код","Тип","Файл","Использование"],source_rows)}</details>
</section>
</main><footer>НИР-3 · Л1 · Казань · Первичное кодирование локальных данных</footer></body></html>"""
    Path(path).write_text(html,encoding="utf-8")
