"""Локальный HTML по проверенным таблицам."""
from collections import Counter
from html import escape

STYLE="""
:root{--ink:#183034;--soft:#4a6365;--paper:#f3f6f3;--line:#d6e3da;--brand:#194547;--accent:#236f66}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.58 'Segoe UI',Arial,sans-serif}
header{background:var(--brand);color:#fff;padding:55px max(22px,5vw) 36px}header div,main,nav div{max-width:1120px;margin:auto}
header p{color:#e1ece6;max-width:72ch}h1{font-size:clamp(2rem,5.1vw,3.7rem);line-height:1.08;margin:0 0 .4em;letter-spacing:-.035em}
h2{font-size:clamp(1.6rem,3vw,2.2rem);letter-spacing:-.025em;margin:0 0 12px}h3{margin:24px 0 8px}
small{display:block;font-weight:700;letter-spacing:.09em;margin:0 0 14px}a{color:#165d56;text-underline-offset:3px}
header a{color:#153d3d;background:#dff1e5;font-weight:650;padding:8px 13px;border-radius:5px;text-decoration:none}
.actions,nav div{display:flex;flex-wrap:wrap;gap:12px}nav{background:#fff;padding:12px max(22px,5vw);border-bottom:1px solid var(--line)}
main{padding:12px 22px 36px}section{padding:26px 0;border-bottom:1px solid var(--line)}
p{max-width:88ch;margin:.55em 0 1em}.muted{color:var(--soft);font-size:.92rem}.scroll{overflow:auto;border:1px solid var(--line);border-radius:7px;margin:16px 0 20px;background:#fff}
table{width:100%;border-collapse:collapse;font-size:.92rem}th,td{padding:8px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{background:#e1eee6}tr:last-child td{border:0}tbody tr:nth-child(even){background:#f8faf8}.numeric{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.callout{padding:12px 16px;background:#e4f0e8;border-left:4px solid #418375;margin:16px 0}
.bars{display:grid;gap:8px;background:#fff;border:1px solid var(--line);border-radius:7px;padding:15px 17px}
.bar{display:grid;grid-template-columns:minmax(125px,1fr) minmax(80px,1fr) 3.1rem;align-items:center;gap:10px}.track{background:#e7eeea;border-radius:4px;height:10px;overflow:hidden}.fill{background:var(--accent);height:100%;width:var(--p)}
.fill.b{background:#a57532}.fill.c{background:#718789}details{margin:14px 0}summary{cursor:pointer;font-weight:650}
@media(max-width:620px){main{padding:8px 14px 20px}header{padding:35px 16px 28px}.bar{grid-template-columns:1fr 28% 2.3rem}}
"""

def E(x):
    return escape("" if x is None else str(x),quote=True)

def table(headers,rows):
    head="".join(f"<th scope=col>{E(v)}</th>" for v in headers)
    body=[]
    for row in rows:
        cells="".join(f'<td class="{"numeric" if isinstance(v,(int,float)) else "label"}">{E(v)}</td>' for v in row)
        body.append("<tr>"+cells+"</tr>")
    return f'<div class=scroll><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'

def write_report(path,t,s,old):
    metrics=t["25_Частоты_до_после"][1:]
    geo=t["20_Геометрии"][1:]
    status=s["geo"]
    names={r[0]:r[1] for r in geo}
    ready=[r for r in geo if r[3]=="А"]
    sample_ids=["baumana","kremlin","blacklake","kremlin_bank","smena","victorypark","gorkomet","kazan_mall"]
    example_ready=[r for pid in sample_ids for r in ready if r[0]==pid]
    ready_types=Counter(r[2] for r in ready)
    bars=""
    for state,label,css in (("А","А · Готово","a"),("Б","Б · Проверить","b"),("В","В · Без точной привязки","c")):
        n=status.get(state,0)
        bars+=f'<div class=bar><span>{label}</span><div class=track aria-hidden=true><div class="fill {css}" style="--p:{100*n/len(geo):.2f}%"></div></div><strong class=numeric>{n}</strong></div>'
    original={tuple(r[:4]):r[6] for r in old[1:]}
    new={tuple(r[:4]):r[6] for r in t["05_Опрос_места"][1:]}
    selected=[]
    for group,cat,q,pid in (original.keys()|new.keys()):
        k=(group,cat,q,pid)
        a,b=original.get(k,0),new.get(k,0)
        if group=="Нынешние" and a!=b and pid in names:
            selected.append([cat,q,names[pid],a,b,b-a])
    selected=sorted(selected,key=lambda r:(-abs(r[-1]),r[0],r[1],r[2]))[:16]
    sources=t["29_Сверка_источников"][1:]
    unresolved=[r for r in geo if r[3]!="А" and (r[0] in {"gorky","arsk_cemetery","L1_dd47752dfe56","kaban"} or
                any(x in r[1] for x in ("Берёзовая роща","Урай","Кольцо — площадь","Центр — границы")))]
    splits=[r for r in t["24_Соответствие_ID"][1:] if r[0]=="L1_8163ea1f090b"]
    split_values=[[r[3],names.get(r[1],r[1]),r[-1].split(" https://")[0]] for r in splits]
    maps=t["30_Сверка_рисунков"][1:]
    checked=sum(len(t[name])-1 for name in ("22_Остатки_261",))
    html=f"""<!doctype html>
<html lang=ru><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>НИР-3 · Л1.1 · Проверка локальной базы</title><style>{STYLE}</style></head><body>
<header><div><small>НИР-3 · ЭТАП Л1.1</small><h1>Проверка локальной базы Казани</h1>
<p>Исправленные свидетельства опроса, сверка интервью и рисунков, реестр геометрий для следующего этапа в QGIS.</p>
<div class=actions><a href="Л1_Локальные_данные_QA.xlsx">Открыть Excel</a><a href="Л1_Готовность_картографирования.csv">Таблица для QGIS</a><a href="Л1_Журнал_исправлений.csv">Журнал</a></div>
</div></header>
<nav aria-label="Разделы"><div><a href="#changes">Исправления</a><a href="#counts">Показатели</a><a href="#voices">Интервью и рисунки</a><a href="#gis">Готовность к картам</a><a href="#open">Решения исследователя</a></div></nav>
<main>
<section id=changes><h2>Что исправлено</h2>
<p>Состав сохранён. В опросе 74 анкеты, из них 63 нынешних жителя, 8 бывших, 2 живут рядом и 1 никогда не жил в Казани. В интервью 6 участников, которым соответствуют 7 графических файлов. Алина и Алёна имеют разные идентификаторы. Дополнительная схема районов Алины учтена как M02b.</p>
{table(["Единица","Л1","Л1.1","Изменение"],[
["Свидетельства опроса",s["before_e"],s["after_e"],f'{s["new_e"]} добавлено, {s["corrected_e"]} изменено с сохранением ID'],
["ID мест в сводке опроса",s["before_places"],s["after_places"],f'{s["new_places"]} дополнительных ID в сводке. {s["corrected_old_places"]} прежних ID затронуты правками'],
["Элементы рисунков",109,109,"Статусы уточнены в приоритетных случаях"]])}
<p>Сверены все {checked} прежних «Фрагментов вне словаря» и 194 записи неоднозначных названий из Л1. В таблицах сохранены исходная ячейка, фрагмент, полный ответ и решение. Именованное место может оставаться без точной привязки.</p>
{table(["Результат чтения остатка","Строк"],s["frags"].items())}
<h3>Исправление правила «мак»</h3>
<p>Четыре ошибочных совпадения разнесены по исходному смыслу. Старый ID и связь с новыми ID видны на листе 24. Объект «Максимус» и идентификация «Максимилиана» остаются открытыми.</p>
{table(["Ячейка","Решение","Основание"],split_values)}
<p class=muted><a href="https://kazan.maximilians.ru/contacts/">Контакты ресторана «Максимилианс»</a> · <a href="https://tatmitropolia.ru/all_publications/hramy_tatarstana/?ID=44568">Вознесенский Макарьевский монастырь</a></p>
<p>Исправлены и другие контекстные ошибки. Сочетания «набережная Казанки» учитываются как единое упоминание набережной. В BB32 ТРК «Кольцо» служит ориентиром окрестностей. В AE69 улицы описывают границы района. В AE73 различены положительные оценки и описание городской артерии.</p>
</section>
<section id=counts><h2>Ключевые показатели</h2>
<p>Все числа ниже относятся к 63 нынешним жителям. Лист 26 содержит уникальный ID каждой анкеты, исходный ID и исходную ячейку. Одна анкета учитывается один раз в пределах показателя.</p>
{table(["Показатель","Л1","По тексту до смыслового отбора","Л1.1","Δ"],[[r[1],r[2],r[3],r[4],r[5]] for r in metrics])}
<div class=callout>В BB 38 ответов с упоминанием Баумана. В 37 случаях упоминание относится к вопросу о многолюдности. BB73 отдельно сопоставляет туристскую Баумана и «питейную» Профсоюзную. BB69 называет Баумана в ответ на BB и признаёт ожидаемую туристскую функцию улицы.</div>
<p>AI и AR относятся к местам, перечисленным в AH, на уровне ответа. По H+AE+AH один человек засчитывается один раз на место, даже если указал его в нескольких вопросах. Отдельные H, AE и AH можно анализировать самостоятельно.</p>
<details><summary>Примеры изменений частот по местам</summary>
{table(["Показатель","Вопрос","Место","Л1","Л1.1","Δ"],selected)}</details>
<p class=muted>Лист 27 показывает исходные фрагменты для наиболее частых мест каждого основного показателя, включая равные частоты на границе отбора.</p>
</section>
<section id=voices><h2>Интервью и ментальные карты</h2>
<p>Перепроверены 24 смешанных фрагмента. В {24-s["voice_remaining"]} удалось выделить часть ответа, которая принадлежит участнику по контексту. Для {s["voice_remaining"]} роль или референт остаются открытыми. Статусы опираются на доступные тексты, а очередность голосов в спорных местах требует аудио.</p>
{table(["Источник","Случай","Локатор","Решение"],sources)}
<p>Сверены обозначения и расхождения на всех рисунках. Для M03 источники дают красный путь к спорту и зелёный к подруге. На M04 чтение «ГАП» опирается на разговор о лесе. У M06 видны перемычки через реку, значение отдельных букв и линий требует уточнения.</p>
{table(["Статус элементов","Число"],s["map"].items())}
<details><summary>Приоритетные расхождения на рисунках</summary>
{table(["Карта","Фрагмент","Статус QA","Решение"],[[r[0],r[3],r[5],r[7]] for r in maps])}</details>
</section>
<section id=gis><h2>Готовность к картографированию</h2>
<div class=bars>{bars}</div>
<p>Статусы относятся к {len(geo)} уникальным ID мест в опросе. Статус А получили {len(ready)} мест с подходящей геометрией из S17, включая {ready_types["Точка"]} точечных объектов, {ready_types["Линия"]} линий и {ready_types["Территория"]} территорий. В сводке остаются {s["unresolved_e"]} свидетельств по местам со статусом В.</p>
{table(["Примеры А","Тип","ID геометрии","Источник в проекте"],[[r[1],r[2],r[5],r[11]] for r in example_ready])}
<p>Статус Б означает, что нужно подтвердить контур, участок или тип геометрии. При статусе В ответы остаются в таблице и тексте, включая широкие зоны, обобщённые типы мест и загородные упоминания. Проверенные линии и полигоны сохраняют исходный тип. Исходная сетка S17 сохраняет 11 572 идентификатора hex_id.</p>
<p>CSV организован по сочетанию <strong>место × группа × показатель × вопрос</strong>. Для класса А соединяйте запись с указанным слоем S17 по FID и проверяйте ID в GPKG. Ключ ID геометрии содержит слой и FID. Ссылки на анкеты доступны как ID анкеты, ячейка S01 и ID свидетельства.</p>
</section>
<section id=open><h2>Что требует решения</h2>
{table(["Место","Статус","Что проверить"],[[r[1],r[3],r[14]] for r in unresolved])}
<p>По «Берёзовой роще» уточнить, какой массив имелся в виду. Для «парка Урай» проверить, говорил ли участник об «Ураме». Остальные открытые привязки и вопросы к рисункам сведены на листе 12. <a href="https://go.kzn.ru/places/molodeznyi-ekstrim-park-uram">«Урам» у Миллениума</a> · <a href="https://t.me/s/kzn_official/13093?q=%23%D1%81%D0%B0%D0%B1%D0%B0%D0%BD%D1%82%D1%83%D0%B9">Рощи в Мирном и Дербышках</a></p>
<p class=callout>К локальным картам Л1–Л4 можно переходить с классом А. Классы Б и В можно использовать в таблицах и тексте с указанным уровнем определённости. Карта будет описывать ответы участников этой выборки.</p>
<p class=muted><a href="Воспроизводимость.txt">Порядок пересборки и проверки</a></p>
</section>
</main></body></html>"""
    path.write_text(html,encoding="utf-8")
