"""Формирует локальный HTML-отчёт из проверенных значений и макетов."""
from html import escape
from urllib.parse import quote

from layouts import L3_GROUP,L3_TITLE,OUTPUT,label_range
from spatial import REASONS,reason_for

PANELS={'L1':'Л1 · Повседневные места','AX':'Л2 · Первый визит','AY':'Л2 · Гость знаком с Казанью','BB':L3_GROUP}
STYLE="""
:root{--paper:#f6f6f2;--white:#fff;--ink:#27312b;--muted:#4f6057;--line:#dbe2da;--green:#205d46}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.56 'Segoe UI',Arial,sans-serif}
header{background:#214335;color:#fff;padding:39px 5vw 32px}header p{color:#e5f0e8}header>div,main,nav>div,footer{max-width:1160px;margin:auto}
h1{font-size:clamp(2rem,5vw,3.7rem);line-height:1.08;letter-spacing:-.035em;margin:.21em 0 .35em}h2{font-size:clamp(1.5rem,3vw,2.06rem);margin:0 0 12px;letter-spacing:-.022em}h3{margin:19px 0 8px}
.project{font-size:.85rem;font-weight:700;letter-spacing:.08em}nav{background:white;padding:12px 5vw;border-bottom:1px solid var(--line)}nav>div,.actions{display:flex;gap:12px 22px;flex-wrap:wrap}
header a{background:#e6f0e8;border-radius:5px;padding:7px 13px;color:#1b4033;text-decoration:none;font-weight:650}
main{padding:6px 24px 30px}section{padding:23px 0;border-bottom:1px solid var(--line)}a{color:var(--green);text-underline-offset:3px}p{max-width:92ch;margin:.5em 0 .9em}.muted{font-size:.91rem;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.card{background:white;border:1px solid var(--line);border-radius:7px;padding:12px}.card h3{margin:1px 0 7px;font-size:1rem}
.card img{width:100%;display:block;border:1px solid var(--line);margin:8px 0;aspect-ratio:420/297;object-fit:contain}
.table{overflow:auto;background:#fff;border:1px solid var(--line);border-radius:7px;margin:12px 0 16px}table{border-collapse:collapse;width:100%;font-size:.9rem}th,td{padding:8px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}th{background:#e5eee6}tbody tr:nth-child(even){background:#f8faf7}tbody tr:last-child td{border:0}.n{text-align:right;font-variant-numeric:tabular-nums}
footer{padding:16px 24px 26px;color:var(--muted)}summary{cursor:pointer;color:var(--green);font-weight:650}
@media(max-width:740px){.cards{grid-template-columns:1fr}main{padding:7px 15px 22px}header{padding:34px 18px 28px}}
"""

def href(path,label):
    return f'<a href="{quote(path,safe="/")}">{escape(label)}</a>'

def table(headers,rows):
    head=''.join(f'<th scope="col">{escape(x)}</th>' for x in headers)
    body=[]
    for row in rows:
        body.append('<tr>'+''.join(f'<td class="{"n" if isinstance(v,int) else "s"}">{escape(str(v))}</td>' for v in row)+'</tr>')
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'

def map_cards():
    cards=[]
    for key,title in zip(OUTPUT,('Л1 · Повседневные места','Л2 · Рекомендации гостям',f'Л3 · {L3_TITLE}')):
        path='02_Карты/'+OUTPUT[key]
        cards.append(f'<article class="card"><h3>{title}</h3><a href="{quote(path+".pdf",safe="/")}">'
                     f'<img src="{quote(path+".png",safe="/")}" alt="{title}"></a>'
                     f'<div class="actions">{href(path+".pdf","PDF · A3")}{href(path+".png","PNG · 300 dpi")}</div></article>')
    return ''.join(cards)

def create(root,data,rows,stats,intervals):
    survey=data['survey']
    bb=[r for r in rows if r['panel']=='BB']
    bb.sort(key=lambda r:(-r['n'],r['name']))
    count_ba=sum(r['n'] for r in survey['ba'][:2])
    count_bo=sum(r['n'] for r in survey['bo'][:2])
    count_bb=next(r['n'] for r in bb if r['place_id']=='baumana')
    answered_bb=survey['statuses']['Q_BB']['answered']
    answered_bc=survey['statuses']['Q_BC']['answered']
    coverage=[]
    people=[]
    exclusions=[]
    uncertain=[]
    for panel,label in PANELS.items():
        s=stats[panel]
        answered=data['panels'][panel]['answered']
        coverage.append([label,s['all_places'],s['shown_places'],s['unshown_places'],s['shown_evidence'],s['unshown_evidence'],s['context']])
        people.append([label,len(data['current']),answered,s['shown_people'],s['unshown_people'],answered-s['shown_people']])
        exclusions.append([label,*[f'{s["not_mapped"][r]["places"]} / {s["not_mapped"][r]["evidence"]}' for r in REASONS]])
        candidates=sorted((r for r in rows if r['panel']==panel and reason_for(r)==REASONS[0]),key=lambda r:(-r['n'],r['name']))
        uncertain.extend([label,r['name'],r['n']] for r in candidates[:3])
    outcomes=sorted(survey['bc'],key=lambda r:(-r['n'],r['code']))
    preference_rows=[[p['name'],p['reason'],row['cell']] for row in survey['bp'].values() for p in row['places']]
    legend=[('Л1',intervals['L1']),('Л2 · единая для двух панелей',intervals['L2']),('Л3',intervals['L3'])]
    geographic_examples={r['place_id']:r for r in rows}
    examples=[[geographic_examples[p]['name'],geographic_examples[p]['status'],geographic_examples[p]['geo_id'] or '—'] for p in
              ('L1_75a587a07fdf','L1_6e18812fba47','tukay_square','arsk_cemetery','itpark','german_switzerland',
               'L1_dd47752dfe56','profsoyuznaya','st_slaboda','admiral','riverport','blue_lakes')]
    html=f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>НИР-3 · Л2.2 · Карты Л1–Л3</title><style>{STYLE}</style></head><body>
<header><div><div class="project">НИР-3 · ЭТАП Л2.2</div><h1>Локальный слой Казани</h1>
<p>Повседневные места, рекомендации гостям и места скопления туристов по оценкам жителей. Опрос, сентябрь — октябрь 2026 года. Основная группа — 63 нынешних жителя Казани.</p>
<div class="actions">{href('01_QGIS/Казань_НИР3_Л1–Л3.qgz','Проект QGIS')}{href('03_Таблицы/01_Значения.csv','Значения и источники')}{href('03_Таблицы/02_Не_показано.csv','Непоказанные места')}</div></div></header>
<nav aria-label="Разделы"><div><a href="#maps">Карты</a><a href="#l3">Что показывает Л3</a><a href="#coverage">Охват</a><a href="#geo">Геометрия и методика</a></div></nav>
<main>
<section id="maps"><h2>Карты Л1–Л3</h2><div class="cards">{map_cards()}</div></section>
<section id="l3"><h2>Скопление туристов и пожелания о популяризации</h2>
<h3>Где, по мнению участников, туристов слишком много</h3>
<p><strong>{count_ba} из 63</strong> ответили «да» или «скорее да» на общий вопрос BA. На уточнение BB ответили {answered_bb} из {count_ba} участников этой ветки. Чаще всего они называли улицу Баумана ({count_bb} из 63), затем Казанский Кремль (5) и Кремлёвскую набережную (3). Остальные нанесённые места имеют по одному упоминанию. Ответ «центр» дали 3 человека без указания его границ.</p>
<p class="muted">В BB одно отдельное высказывание о туристской функции улицы Баумана сохранено с исходной ролью в QA. Его исключили из подсчёта упоминаний о скоплении туристов. {href('03_Таблицы/10_Л3_Проверка_смысла_BB.csv','Трассировка решения')}</p>
<details><summary>Все места и формулировки BB</summary>{table(['Место / формулировка','Участников','Решение'],[[r['name'],r['n'],r['status']] for r in bb])}</details>
<h3>Что, по мнению участников, может мешать</h3>
<p>Чаще всего выбраны чрезмерная людность (39), шум (32), потеря уюта (30) и трудности с прогулками и отдыхом (26). Вариант «Жителям это не мешает» отметили 12 участников. На вопрос ответил {answered_bc} человек. Можно было выбрать несколько вариантов, поэтому доли рассчитываются от {answered_bc} и могут в сумме превышать 100%.</p>
{table(['Возможное последствие','Участников','Доля ответивших'],[[r['label'].replace('менее уютными','менее уютным'),r['n'],f"{100*r['n']/answered_bc:.1f}%".replace('.',',')] for r in outcomes])}
<p class="muted">Свободных ответов BN не было. Диаграмма на листе Л3 относится к гипотетической ситуации в формулировке вопроса. {href('03_Таблицы/07_Л3_Варианты_ответов.csv','Распределения BA, BC–BN и BO')}</p>
<h3>Какие места участники предпочли бы не популяризировать</h3>
<p><strong>{count_bo} из 63</strong> ответили «да» или «скорее да» (BO). Получено {len(survey['bp'])} содержательных уточнений (BP), четыре ответа пустые, один состоит из технического символа. Из пяти уточнений два содержат явные причины. Шесть строк ниже соответствуют пяти участникам, поскольку один участник назвал два места.</p>
{table(['Место или тип мест','Пояснение участника','Ячейка S01'],preference_rows)}
<p>{href('03_Таблицы/08_Л3_Пожелания_и_причины.csv','Таблица с исходными формулировками и ID свидетельств')}</p>
<p>Три блока отвечают на разные вопросы. В BB участники называют места, где, по их мнению, туристов слишком много. BC–BN описывает предполагаемые последствия в общем виде, BO–BP фиксирует пожелания относительно популяризации. У блоков разные условия ответа и единицы анализа. Единый индекс потребовал бы приписать местам последствия и пожелания, для которых опрос такой связи не устанавливает.</p>
</section>
<section id="coverage"><h2>Полнота пространственного отображения</h2>
{table(['Панель','Мест / типов в QA','Нанесено мест','Вне карты','Свидетельств нанесено','Свидетельств вне карты','Контекст без ID места'],coverage)}
{table(['Панель','Участников в группе','Ответили','Есть место на карте','Нет мест на карте в группе','Ответили, но мест на карте нет'],people)}
<p class="muted">Участник считается один раз в каждой панели. В Л3 из {len(data['current'])-answered_bb} участников без содержательного BB один оставил поле пустым, для остальных уточнение было неприменимо. Свидетельство — строка с отдельным ID. Контекстные строки могут относиться к ответам с уже нанесёнными местами. {href('03_Таблицы/09_Охват_по_анкетам.csv','Охват и списки ID анкет')}</p>
<h3>Причины исключения</h3>
<p class="muted">В ячейках — число мест или типов ответов и число свидетельств. Неоднозначные названия и ответы без границ относятся к первой причине. Для именованных территорий с установленной идентичностью, но без надёжного контура, используется вторая.</p>
{table(['Панель',*REASONS],exclusions)}
<h3>Частые географически неопределённые ответы</h3>
{table(['Панель','Формулировка','Участников'],uncertain)}
</section>
<section id="geo"><h2>Геометрия и методика</h2>
<p>Для Л1 и Л2 сохранены рамки, масштабы и подложка. В Л2.2 добавлены семь именованных внутригородских районов, площадь Тукая, Арское кладбище и ИТ-парк имени Башира Рамеева. Районы показаны пунктирными контурами на обзорах. Контуры OpenStreetMap сверены по названию и общему положению с картой-схемой районов. Их внешняя граница местами выходит за границу из исходного проекта. Для ИТ-парка сохранены два ID QA из разных показателей, оба указывают на один контур. <a href="https://rais.tatarstan.ru/file/laws/laws/laws_470641.pdf">Карта-схема районов</a> · <a href="https://www.openstreetmap.org/way/572416599">Контур площади Тукая</a> · <a href="https://cemetery.kzn.ru/cemeteries/8">Арское кладбище</a> · <a href="https://go.kzn.ru/places/it-park-imeni-basira-rameeva">ИТ-парк</a></p>
<p>При проверке Профсоюзной улицы в исходном слое нашлись сегменты двух одноимённых улиц. Ответы AH2, AH10, AH60, AX74 и BB68 связывают названную улицу с историческим центром. На Л1–Л3 сохранены 12 её исходных сегментов. Четыре сегмента улицы в Вознесенском исключены, частоты не менялись. Остальные ранее нанесённые геометрии совпадают с Л2.1. <a href="https://go.kzn.ru/articles/ot-saliapina-do-kota-kazanskogo-znakovye-mesta-ulicy-baumana">Улица в историческом центре</a> · <a href="https://kzn.ru/meriya/administratsii-rayonov/sovetskiy/territorialnye-obshchestvennye-samoupravleniya/">Улицы Вознесенского</a></p>
<p>Для Русско-Немецкой Швейцарии сохранён полигон именованного урочища из Л2.1. Он используется как картографический контур места. Охранная зона описана в отдельном документе. Набережная Кабана показана пешеходными участками вдоль Нижнего Кабана. Для Старо-Татарской и Адмиралтейской слобод надёжные контуры в смысле ответов пока не установлены. Для Речного порта подтверждён адрес речного вокзала, а для названного в опросе порта требуется отдельная граница. Голубые озёра находятся за пределами городского охвата. <a href="https://www.openstreetmap.org/relation/18117598">Контур урочища</a> · <a href="https://rais.tatarstan.ru/file/laws/laws/laws_362741.pdf">Охранная зона</a> · <a href="https://go.kzn.ru/places/staro-tatarskaia-sloboda">Старо-Татарская слобода</a> · <a href="https://xn----utbjjici.xn--p1ai/contacts/">Речной вокзал</a></p>
{table(['Место','Решение','ID геометрии'],examples)}
<p>Для Л1 использовано объединение H+AE+AH. На Л2 частоты AX и AY рассчитаны раздельно. На Л3 частота каждого места взята из BB. В каждом показателе одна анкета учитывается один раз на место. Для интервалов Л1–Л2 сохранены исходные группы цветов, а границы проведены в серединах разрывов между наблюдёнными частотами. В Л3 использованы естественные разрывы с таким же правилом непрерывности.</p>
{table(['Карта','Непрерывные классы'],[[k,', '.join(label_range(*p) for p in v)] for k,v in legend])}
<p>Частота относится к объекту целиком. Исходные геометрия и hex_id сетки 250 м сохранены. Данные отражают ответы участников исследования, а фактическая загруженность и репрезентативность для всех жителей требуют отдельного измерения. {href('03_Таблицы/03_Соответствие_геометрии.csv','Источники геометрии')} · {href('03_Таблицы/04_Трассировка_свидетельств.csv','ID свидетельств и ячейки')} · {href('04_Код/Воспроизводимость.txt','Воспроизводимость')}</p>
</section></main><footer>НИР-3 · Казань · Л2.2</footer></body></html>"""
    (root/'Л2.2_Отчёт.html').write_text(html,encoding='utf-8')
