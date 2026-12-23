"""Write the HTML report and prepare typed tables for workbook.mjs."""
from collections import Counter
from html import escape
import csv
import json
from pathlib import Path
import sys

out=Path(sys.argv[1]).resolve()
work=Path(sys.argv[2]).resolve()
tables=out/'Таблицы'
summary=json.loads((work/'summary.json').read_text(encoding='utf-8'))

def load(name):
    with (tables/(name+'.csv')).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream,delimiter=';'))

objects=load('Сопоставление_объектов')
spatial=load('Пространственные_характеристики_по_ячейкам')
intersections=load('Пересечения_анкет')
outside=load('Охват_свидетельств_по_источникам')
checks=summary['checks']
lookup={r['ID объекта']:r for r in objects}
official='Т1 · официальные маршруты'
commercial='Т1 · коммерческие экскурсии'
reviews='Т2 · уникальные отзывы'
ax='Л2 · AX · первое знакомство'
ay='Л2 · AY · повторное знакомство'
bb='Восприятие мест скопления туристов жителями'

def num(value):
    if value in ('',None):
        return None
    try:
        return int(value)
    except ValueError:
        return float(value)

def matrix(rows, headers, numerical=()):
    return [headers]+[[num(r[k]) if k in numerical else r[k] or None for k in headers] for r in rows]

object_columns=list(objects[0])
cols=['ID объекта','Объект','Геометрия','hex_id','Пересечение','Единица / правило',
      'n_okn','n_culture','historic_pct','territories_pct','zones_pct','has_anchor','reach_5','reach_10','reach_15',
      'walk_stop_min','walk_metro_min','stop_name','metro_name','routes_10_n','stop_state','metro_state',
      'n_food','n_toilet','n_wc_open','n_wc_unknown','n_rest_pts','rest_area_pct','n_categories',
      'water_pct','major_m','rail_m','fence_m','steps_n','cross_n','rail_cross_n',
      'walk_from_spass_tower_min','walk_from_chasha_min','walk_from_ekiyat_min','walk_from_tukay_square_min']
sp_text=set(cols[:4]+['Единица / правило','stop_name','metro_name','stop_state','metro_state'])
check_headers=list(checks[0])
workbook={
    'Объекты':{'title':'Сопоставление туристских данных и ответов жителей',
               'note':'Одна строка на именованный объект. Пусто означает отсутствие основания для значения. Ноль означает отсутствие записи в охваченном наборе.',
               'rows':matrix(objects,object_columns,object_columns[3:14]+object_columns[16:26])},
    'Ячейки С4':{'title':'Пространственные условия в местах сопоставления',
                 'note':'Одна строка на пару объект–гексагон. Значения относятся к ячейке 250 м. Поля и единицы описаны в отчёте.',
                 'rows':matrix(spatial,cols,[k for k in cols if k not in sp_text])},
    'Проверка карт':{'title':'Охват и пространственное сопоставление С1–С4',
                     'note':'Учёт по ID объекта. Записи трассировки включают агрегаты Л1–Л3. Разбивка по источникам находится на отдельном листе.',
                     'rows':matrix(checks,check_headers,check_headers[2:-1])},
    'Свидетельства вне карт':{'title':'Охват свидетельств по источникам',
                              'note':'Числа относятся к единицам указанного источника. Полная трассировка и локаторы сохранены в CSV.',
                              'rows':matrix(outside,list(outside[0]),['Свидетельств вне карты'])},
    'Пересечения Л1–Л4':{'title':'Совпадения ответов на уровне анкеты',
                         'note':'Перенесены из книги Л2.4 и сверены с ID анкет из проверенной базы.',
                         'rows':matrix(intersections,list(intersections[0]),['Участников в пересечении'])},
    'Источники':{'title':'Версии источников и охват',
                  'note':'Для каждого свидетельства локатор приведён в таблице «Трассировка_свидетельств.csv».',
                  'rows':matrix(summary['sources'],list(summary['sources'][0]))}
}
(work/'workbook.json').write_text(json.dumps(workbook,ensure_ascii=False),encoding='utf-8')

def html_table(headers, rows):
    body=''.join('<tr>'+''.join(f'<td>{escape(str(v if v is not None else "—"))}</td>' for v in row)+'</tr>' for row in rows)
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{escape(h)}</th>' for h in headers)+'</tr></thead><tbody>'+body+'</tbody></table></div>'

def offer_groups(field):
    totals=Counter()
    for r in objects:
        if int(r[field] or 0)<1:
            continue
        o=int(r[official] or 0)
        c=int(r[commercial] or 0)
        has_reviews=int(r[reviews] or 0)>0
        totals['all']+=1
        totals['offer']+=int(bool(o or c))
        totals['review_only']+=int(not (o or c) and has_reviews)
        totals['neither']+=int(not (o or c) and not has_reviews)
    return totals

scenario1,scenario2=map(offer_groups,(ax,ay))
show_cols=['Название',official,commercial,reviews,'Л1 · повседневное использование',ax,ay,bb,
           'Л4 · прямое избегание','Л4 · неудобство или отрицательная оценка','Т4 · проверенные отзывы о проблемах']
short_heads=['Объект','Т1 офиц.','Т1 комм.','Т2','Л1','AX','AY','Л3 · BB','Л4 избегание','Л4 неудобство','Т4']
spot=html_table(short_heads,[[r[k] if r[k] is not None else '—' for k in show_cols] for r in summary['spot']])
quality=html_table(['Карта','Объектов в отборе','Общий ID двух блоков','Локальные без пары','Туристские без пары',
                    'Объектов на карте','Вне карты из отбора','Совпадения среди нанесённых'],
                   [[r[k] for k in [check_headers[0],*check_headers[2:9]]] for r in checks])
scenario_table=html_table(['Сценарий','Названных объектов','Есть в Т1','Есть в Т2, без записи в Т1','Без записи в Т1 и Т2'],
                          [[name,*(v[k] for k in ['all','offer','review_only','neither'])]
                           for name,v in [('AX · первое знакомство',scenario1),('AY · повторное знакомство',scenario2)]])
source_items=''.join(f'<li><b>{escape(r["Блок"])}</b> · {escape(r["Охват"])}. <a href="{escape(r["Источник"].split("#")[0],quote=True)}">Исходный файл</a></li>' for r in summary['sources'])
map_files=''.join(f'<a href="Карты/С{i}.pdf">С{i} · PDF</a> <a class="secondary" href="Карты/С{i}.png">PNG</a>' for i in range(1,5))
qa_count=summary['intersection_checks'].get('Сходится',0)

doc=f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Казань · НИР-3 · Этап 5</title><style>
:root{{--ink:#1d2b28;--muted:#53665d;--accent:#225c62;--edge:#d8e1d9;--paper:#fafbf8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.58 "Segoe UI",Arial,sans-serif}}
main{{max-width:1120px;margin:auto;padding:42px 28px 70px}}
header{{border-bottom:1px solid var(--edge);padding-bottom:24px}}
.meta{{font-size:13px;letter-spacing:.08em;font-weight:700;color:var(--accent)}}h1{{font-size:clamp(30px,5vw,48px);line-height:1.1;margin:.4em 0}}h2{{margin:1.7em 0 .4em;line-height:1.24}}h3{{margin:1.25em 0 .25em}}p{{margin:.5em 0 .95em}}a{{color:#205c66}}nav{{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}}nav a{{padding:5px 10px;border:1px solid var(--edge);border-radius:5px;text-decoration:none;background:white}}nav a.secondary{{margin-right:11px;color:var(--muted)}}li{{margin:.3em 0}}.scroll{{overflow-x:auto;margin:10px 0 18px}}table{{border-collapse:collapse;font-size:14px;width:100%;background:#fff}}th,td{{padding:8px 10px;border:1px solid var(--edge);text-align:left;vertical-align:top}}th{{background:#eaf0eb}}td:not(:first-child){{font-variant-numeric:tabular-nums}}.muted{{color:var(--muted);font-size:14px}}.callout{{border-left:4px solid #35735f;background:#edf2ec;padding:12px 16px;margin:14px 0}}
</style></head>
<body><main><header><div class="meta">НИР-3 / КАЗАНЬ / ЭТАП 5</div>
<h1>Комплексное пространственное сопоставление</h1>
<p>Туристские данные, интересы жителей и пространственные условия</p>
<nav aria-label="Карты">{map_files}</nav>
<nav aria-label="Данные"><a href="Сопоставление_С1–С4.xlsx">Сводная книга</a><a href="Казань_НИР3_С1–С4.qgz">Проект QGIS</a><a href="Код/Воспроизведение.md">Воспроизведение</a></nav></header>
<section><h2>Что показало сопоставление</h2>
<h3>С1 · Туристская представленность и повседневное использование</h3>
<p>Улица Баумана и парк «Чёрное озеро» получили по 14 упоминаний в Л1. Частоты Т2 различаются: 366 и 29 уникальных отзывов соответственно. Кремль встретился в 438 отзывах и был назван 6 участниками в Л1. Это совпадения по объекту в разных источниках.</p>
<h3>С2 · Рекомендации жителей и туристское предложение</h3>
<p>Кремль назвали 35 участников в AX. В AY его в проверенном наборе рекомендаций не назвали. «Чёрное озеро» назвали 5 участников в AX и 3 в AY. Озеро Нижний Кабан и набережная учитываются раздельно. Для озера подтверждены две коммерческие программы актуального снимка, для набережной — восемь официальных маршрутов.</p>
{scenario_table}<p class="muted">Подсчитаны названные объекты, включая строки, для которых не удалось построить надёжную геометрию. Пустые связи с Т1 или Т2 относятся к исследованным корпусам. Выборка не измеряет фактическую посещаемость.</p>
<h3>С3 · {bb}</h3>
<p>Баумана назвали 37 участников Л3, Кремль — 5, Кремлёвскую набережную — 3. На Баумана 4 участника сообщили о прямом избегании. Среди отмеченных причин — скопление людей, пешеходные барьеры и шум. Совпадение места по Л3 и Л4 не устанавливает причину. Указание на навязчивые экскурсии сохранено в трассировке Л4 под ID L4-AG67-118. Его адресат не определён. В Т4 на Баумана есть проверенные наблюдения туристов о скоплении людей.</p>
<h3>С4 · Пространственные условия</h3>
<p>Отбор С4 охватывает {checks[3]['Нанесено объектов']} объект и {summary['cells']} ячеек с сохранёнными идентификаторами сетки. В ячейке Чаши расчётный пеший подход к остановке составляет 5,45 минуты, к метро — 12,59 минуты. В ячейках прежнего и нового театров Камала пеший подход к наземным остановкам составляет 2,15 и 2,45 минуты, к метро — 5,77 и 17,24 минуты. Значения описывают расчёт из опорной точки ячейки.</p>
</section>
<section><h2>Как объединены источники</h2>
<p>Основной ключ — ID именованного объекта. Для разных ID использованы явно проверенные варианты названий. Геометрии сопоставлялись после проверки идентичности. Близость сама по себе не была основанием для объединения. У Кремлёвской набережной варианты Т1 и Л1–Л3 разнесены примерно на 432 м. Для карты взята проверенная ось Л1–Л3, совпадающая с Т2. Старо-Татарская слобода сохранена как территория без проверенного контура. Отдельные объекты внутри неё имеют собственные строки. Непривязанные ответы и районы целиком доступны в таблицах.</p>
<p>Т1 считает уникальные программы актуального снимка по каждому типу предложения. Архивные и внесезонные карточки исключены из этого среза. Т2 считает уникальные отзывы, где упомянуто место, с учётом проверенных поправок к 570 публикациям. Л1, AX, AY, BB и показатели Л4 используют уникальные ID анкет внутри каждого показателя. Для Л4 учитываются отдельно прямое избегание, неудобство или отрицательная оценка и явная связь с туризмом. Показатели Л4 на карте относятся только к фрагментам с проверенной геометрией. Т4 включает 21 подтверждённый фрагмент с объектной привязкой. Частоты Т4 показывают число уникальных отзывов с такими фрагментами. Категории Т3 не применялись.</p>
<div class="callout">Ноль означает отсутствие записи в охваченном показателе. Пустая ячейка означает, что для значения нет основания. Географическая неопределённость отмечена отдельными полями. Частоты по программам, отзывам и анкетам считаются в своих единицах.</div>
<p>Для С4 отобраны места с проверенной локальной геометрией и подтверждённым свидетельством в туристском блоке. Административные районы целиком оставлены в таблице. Точечное место связано с одной ячейкой. Для линии записана длина пересечения в метрах, для контура — площадь в м². Значения Л1–Л4 и Т1–Т4 принадлежат месту целиком. Таблица С4 связывает только геометрию и уже рассчитанные показатели ячеек. Сверены ID и границы всех 11 572 ячеек в П1–П4.</p>
</section>
<section><h2>Проверка охвата</h2>{quality}
<p class="muted">С1 охватывает объединение мест Т1, Т2 и Л1. Для С2 отбор ограничен рекомендациями AX и AY, для С3 — Л3, Л4 и подтверждёнными свидетельствами Т4. В С4 отбор начинается с совпадений туристского и локального блоков. Колонки «без пары» описывают сравниваемые наборы целиком. Записи по исключённым свидетельствам и единицы счёта вынесены в отдельные таблицы.</p>
<p>Из книги Л2.4 перенесено {summary['intersections']} строк пересечений. {qa_count} попарных пересечения с однозначным соответствием показателей и ID пересчитаны по анкетам и совпали. В сводке ниже сохранены объектные результаты. Исходные идентификаторы и ссылки на свидетельства находятся в CSV.</p>
{spot}
<ul>
<li><a href="Таблицы/Проверка_карт.csv">Охват и правила по картам</a></li>
<li><a href="Таблицы/Охват_свидетельств_по_источникам.csv">Свидетельства вне карт по источникам</a> и <a href="Таблицы/Свидетельства_вне_карт.csv">их локаторы</a></li>
<li><a href="Таблицы/Трассировка_свидетельств.csv">Трассировка до позиций программ, отзывов и анкет</a></li>
<li><a href="Таблицы/Сопоставление_объектов.csv">Таблица сопоставления объектов</a></li>
<li><a href="Таблицы/Пространственные_характеристики_по_ячейкам.csv">Пространственные характеристики</a> и <a href="Таблицы/Проверка_ключевых_мест.csv">сверка ключевых мест</a></li>
</ul></section>
<section><h2>Показатели пространственных условий</h2>
<ul><li><b>П1.</b> Поля <code>n_okn</code> и <code>n_culture</code> — число учтённых ОКН и учреждений культуры. <code>historic_pct</code>, <code>territories_pct</code>, <code>zones_pct</code> — доля ячейки в доступных контурах. Отсутствие нанесённого контура оставляет вопрос о правовом режиме открытым.</li>
<li><b>П2а.</b> <code>reach_5</code>, <code>reach_10</code>, <code>reach_15</code> — другие ячейки, достижимые по сети за соответствующее число минут. <code>has_anchor</code> отмечает наличие опоры. Поля <code>walk_from_*</code> — минуты от четырёх ранее рассчитанных стартов.</li>
<li><b>П2б.</b> <code>walk_stop_min</code>, <code>walk_metro_min</code> — пешие минуты до ближайшей остановки и входа в метро. <code>routes_10_n</code> — маршруты у остановок в пределах 10 минут пешком. Расчёт заканчивается у точки посадки.</li>
<li><b>П3.</b> <code>n_food</code>, <code>n_toilet</code>, <code>n_rest_pts</code> — число учтённых объектов питания, туалетов и точек отдыха. <code>n_categories</code> — сколько из трёх категорий отмечено в ячейке. Доступность туалетов и площадь отдыха отражены отдельными полями.</li>
<li><b>П4.</b> Длины барьеров сохранены в метрах, водное покрытие в процентах. Переходы, лестницы, мосты и другие типы сохранены отдельными полями. Наличие отмеченного перехода не определяет его удобство для разных групп.</li></ul></section>
<section><h2>Открытые вопросы</h2><p>Часть ответов указывает на районы и окрестности без границ, а часть названий не позволяет однозначно выбрать объект. Для таких записей сохраняется исходное свидетельство. Опрос характеризует его участников. По имеющимся ответам можно сопоставить названные места, но для оценки фактической загрузки, причин неудобства и доступности поездок нужны другие наблюдения.</p></section>
<section><h2>Источники</h2><ul>{source_items}</ul></section>
</main></body></html>'''
(out/'Отчёт_С1–С4.html').write_text(doc,encoding='utf-8')
