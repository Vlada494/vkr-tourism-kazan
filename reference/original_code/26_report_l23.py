"""Собирает локальный HTML-отчёт и черновик аналитического раздела."""
from html import escape
from urllib.parse import quote

from layouts import L3_TITLE,OUTPUT,TITLES

STYLE='''
:root{--paper:#f5f6f2;--ink:#25312c;--muted:#4d5e56;--line:#dce4dc;--brand:#205247}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.57 "Segoe UI",Arial,sans-serif}
header{background:#214335;color:#fff;padding:35px 5vw 29px}header p{color:#e9f1eb}header>div,main,nav>div,footer{max-width:1150px;margin:auto}
h1{font-size:clamp(2rem,5vw,3.4rem);line-height:1.1;letter-spacing:-.03em;margin:.2em 0 .4em}h2{font-size:clamp(1.5rem,3vw,2.1rem);margin:0 0 11px}h3{margin:20px 0 8px}
nav{padding:12px 5vw;background:#fff;border-bottom:1px solid var(--line)}nav>div,.actions{display:flex;gap:10px 20px;flex-wrap:wrap}
header a{background:#e7f1e9;color:#1b4033;border-radius:5px;padding:6px 12px;text-decoration:none;font-weight:650}a{color:var(--brand);text-underline-offset:3px}
main{padding:4px 22px 22px}section{padding:22px 0;border-bottom:1px solid var(--line)}p{max-width:94ch;margin:.55em 0 .85em}.muted{font-size:.92rem;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.card{background:#fff;border:1px solid var(--line);border-radius:6px;padding:12px}.card h3{font-size:1rem;margin:0 0 8px}.card img{width:100%;display:block;border:1px solid var(--line);margin-bottom:8px;aspect-ratio:420/297}
.table{overflow:auto;background:#fff;border:1px solid var(--line);border-radius:6px;margin:10px 0 16px}table{border-collapse:collapse;width:100%;font-size:.9rem}th,td{padding:8px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}th{background:#e6efe7}tbody tr:nth-child(even){background:#f8faf7}tbody tr:last-child td{border:0}.n{text-align:right;font-variant-numeric:tabular-nums}
blockquote{margin:9px 0 12px;padding:7px 14px;border-left:3px solid #89a89b;background:#eef3ee;max-width:86ch}summary{cursor:pointer;color:var(--brand);font-weight:650}footer{padding:18px 22px;color:var(--muted)}
@media(max-width:700px){.cards{grid-template-columns:1fr}main{padding:4px 14px 18px}header{padding:27px 16px}}
'''

def link(path,title):
    uri=path if '://' in path else quote(path,safe='/')
    return f'<a href="{escape(uri,quote=True)}">{escape(title)}</a>'

def table(headers,rows):
    head=''.join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body=''.join('<tr>'+''.join(f'<td class="{"n" if isinstance(v,int) else "s"}">{escape(str(v))}</td>' for v in r)+'</tr>' for r in rows)
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

def cards():
    out=[]
    for key in ('L1','L2','L3','L4'):
        p='02_Карты/'+OUTPUT[key]
        title=f'Л{key[-1]} · {TITLES[key]}'
        out.append(f'<article class="card"><h3>{escape(title)}</h3>'
            f'<a href="{quote(p+".pdf",safe="/")}"><img src="{quote(p+".png",safe="/")}" alt="{escape(title)}"></a>'
            f'<div class="actions">{link(p+".pdf","PDF · A3")}{link(p+".png","PNG · 300 dpi")}</div></article>')
    return ''.join(out)

def analytical_text(data,groups,coverage,bb,categories):
    bauman={g['role']:g['n'] for g in groups if g['pid']=='baumana'}
    cn={(r['role'],r['reason']):r['n'] for r in categories}
    quality={r['code']:r['n'] for r in data['quality']}
    return [
        'Локальный слой Казани',
        'В опросе о восприятии Казани основная группа включала 63 нынешних жителя. Ответы собраны в сентябре и октябре 2026 года. Карты Л1–Л4 показывают названные участниками места, оценки и практики. Для каждой карты использован свой вопрос или набор вопросов.',
        'В ответах о повседневной жизни чаще всего названы улица Баумана и Чёрное озеро (по 14 участников), набережная Кабана (12), KazanMall (11) и парк Горького (9). Вне исторического центра участники также называли парк Урицкого, парк Победы и Горкинско-Ометьевский лес. Отметки о районах относятся к названию района в ответе. Конкретный маршрут или охват повседневной жизни внутри района по ним установить нельзя.',
        'В рекомендациях гостям при первом знакомстве с Казанью чаще всего встречаются Казанский Кремль (35), улица Баумана (15) и Кремлёвская набережная (9). Среди нанесённых рекомендаций для гостя, уже знакомого с городом, выделяются Храм всех религий (5), Горкинско-Ометьевский лес, Лядской сад и Русско-Немецкая Швейцария (по 4). Голубые озёра назвали пять человек. Они учтены в таблице за пределами городской рамки анализа. Различия описывают ответы на два сценария рекомендации.',
        f'В общем вопросе о местах скопления туристов 46 из 63 ответили «да» или «скорее да». Уточнение дали {bb["answered"]} человек. Чаще всего называли улицу Баумана (37), Казанский Кремль (5) и Кремлёвскую набережную (3). На Л3 представлены {bb["shown_people"]} участников. Озеро Нижний Кабан и набережная Кабана имеют самостоятельные ID и по одному упоминанию. Озеро представлено контуром водной поверхности, набережная — пешеходными участками. Ответы отражают восприятие участников и не измеряют присутствие людей на месте.',
        f'В вопросе о ценимых качествах на первых местах красота ({quality["AI"]}), возможность гулять пешком ({quality["AR"]}) и спокойствие ({quality["AJ"]}). Важны и возможность посидеть ({quality["AO"]}), удобство поездки ({quality["AQ"]}), уют и атмосфера (по {quality["AK"]}). Наличие парка или сквера и наличие водоёма или набережной отметили по {quality["AN"]} человек. Вопрос допускал множественный выбор и относился к названным местам досуга в целом. Прямые связи выделены по тексту. Например, R004 назвал Ометьевский лес и отдельно пояснил, что ребёнку нравится там гулять (AH5 и AV5).',
        f'В ответах AG и AW встречаются замечания о застройке и благоустройстве ({cn["E","Застройка и благоустройство"]} участников), восприятии среды ({cn["E","Неприятное восприятие среды"]}) и ощущении небезопасности ({cn["E","Ощущение небезопасности"]}). Отдельно отмечены транспорт, трудности пешего движения, шум, запахи и личные ассоциации. На Л4 улицу Баумана прямо избегают {bauman["A"]} участника. Ещё {bauman["E"]} дали отрицательную оценку или назвали неудобство без подтверждённого избегания. На Хлебозаводской два ответа одного участника (AG33 и AW33) описывают препятствие возле железной дороги и обход. На карте это один участник у названной улицы. На проспекте Победы отдельно учитываются упоминания улицы, станции метро и перехода с недостаточно точной привязкой. Общее замечание о навязчивых экскурсиях (AG67) относится к названным в одной фразе окрестностям Кольца и улице Баумана.',
        'Интервью поясняют механизмы отдельных оценок. I03 описывает долгий подход к остановке и необходимость переходить широкую дорогу (S03, P004). В другом фрагменте того же интервью Чёрное озеро и подходы связаны с тишиной, возможностью посидеть и выпить кофе. I04 описывает дискомфорт рядом с дорогой и отдельно отмечает обособленный пешеходный путь (S02, P145). Оценки улицы Баумана различаются. I02 говорит, что не любит эту улицу (S15, P029). I04 тоже отмечает скопление людей и при этом называет улицу местом встречи с друзьями (S02, P168). Для Кремлёвской набережной I04 называет туристов и скопление людей (S02, P160). I06 рассказывает, что в будни встречала мало людей в центре, и предлагает гостю прогуляться вдоль благоустроенных берегов Кабана (S05, P004). Интервью служат качественным материалом и анализируются отдельно от частот анкеты.',
        f'На Л4 нанесено {coverage["places"]} разных мест, связанных с ответами {coverage["participants"]} участников. Для {coverage["unlocated"]} аналитических фрагментов географию или адресата оценки нельзя установить с достаточной уверенностью. Районы целиком и место вне городского охвата учтены отдельно. Несколько мест и причин в одном ответе не равны нескольким участникам. Опрос не даёт оснований распространять результаты на всех жителей Казани, оценивать физическое состояние улиц или рассчитывать интенсивность туристских потоков.',
    ]

def create(root,data,groups,coverage,kaban,bb,categories,old):
    draft=analytical_text(data,groups,coverage,bb,categories)
    draft_name='Л2.3_Аналитический_текст.txt'
    (root/draft_name).write_text('\n\n'.join(draft)+'\n',encoding='utf-8-sig')
    status=coverage['by_status']
    coverage_rows=[[name,n] for name,n in status.items()]
    quality=sorted(data['quality'],key=lambda r:(-r['n'],r['code']))
    q_rows=[[r['name'],r['n'],f'{r["n"]/63:.1%}'.replace('.',',')] for r in quality]
    prior_rows=[]
    for key,label in [('L1','Л1 · Повседневные места'),('AX','Л2 · Первый визит'),('AY','Л2 · Гость знаком с Казанью'),('BB','Л3 · Места скопления туристов')]:
        s=old['stats'][key]
        prior_rows.append([label,s['shown_places'],s['unshown_places'],s['shown_people']])
    mapped=sorted(groups,key=lambda g:(-g['n'],g['name'],g['role']))
    geo_table=table(['Место','Представление','Контрольная мера','Точность и ограничение'],
                    [[r['place'],r['kind'],r['measure'],r['precision']] for r in kaban])
    overlap_table=table(['ID анкеты','Ячейки S01','Подтверждённые отметки'],
                        [[r['id'],', '.join(r['cells']),' · '.join(r['variants'])] for r in data['overlaps']])
    interview=''.join(f'<blockquote>«{escape(r["quote"])}»<br><span class="muted">{escape(r["participant"])} · '
        f'{escape(r["source_id"])} · {escape(r["para"])} {escape(r["time"])} · {link(r["source"],"Открыть расшифровку")}</span></blockquote>' for r in data['interviews'])
    excerpts=[]
    for cells in ('AG33','AW33','AG41','AW68','AG50','AG61','AG65','AG67'):
        selected=[r for r in data['reviews'] if r['cell']==cells and (r['causes'] or r['role']=='A')]
        if not selected:
            continue
        r=selected[-1] if cells=='AG67' else selected[0]
        excerpts.append(f'<blockquote>«{escape(r["quote"])}»<br><span class="muted">{escape(r["id"])} · {link(r["source"],"S01 "+cells)}</span></blockquote>')
    q='<ul>'+''.join(f'<li><strong>{k}</strong> · {escape(data["questions"][k].strip())}</li>' for k in ('AG','AH','AI','AW'))+'</ul>'
    html=f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>НИР-3 · Л2.3 · Локальный слой Казани</title><style>{STYLE}</style></head><body>
<header><div><strong>НИР-3 · ЭТАП Л2.3</strong><h1>Локальный слой Казани</h1>
<p>Повседневные места, рекомендации, места скопления туристов, ценимые качества и причины избегания. Опрос за сентябрь и октябрь 2026 года, основная группа n = 63.</p>
<div class="actions">{link('01_QGIS/Казань_НИР3_Л1–Л4.qgz','Проект QGIS')}{link('03_Таблицы/11_Л4_Значения_и_геометрии.csv','Значения Л4')}{link(draft_name,'Текст для НИР-3')}</div></div></header>
<nav><div><a href="#maps">Карты</a><a href="#check">Л1–Л3</a><a href="#l4">Л4 и охват</a><a href="#interviews">Интервью</a><a href="#draft">Текст для НИР-3</a></div></nav>
<main>
<section id="maps"><h2>Карты Л1–Л4</h2><div class="cards">{cards()}</div></section>
<section id="check"><h2>Уточнения к Л1–Л3</h2>
<p>На Л1 и Л2 контуры названных районов показаны нейтральным пунктиром. Числа у районов относятся к их упоминаниям. {link('03_Таблицы/19_Л1_Л2_Упоминания_районов.csv','Таблица упоминаний районов')}</p>
{table(['Карта или панель','Мест на карте','Мест / типов вне карты','Участников с местом на карте'],prior_rows)}
<h3>{escape(L3_TITLE)}</h3>
<p>На уточняющий вопрос ответили {bb['answered']} человек. Показано {bb['shown_places']} различных мест, ещё {bb['unshown_places']} сохранены в таблице. На карте представлены {bb['shown_people']} уникальных участников. Цветовая шкала подписана наблюдаемыми частотами ({', '.join(map(str,bb['values']))}). {link('03_Таблицы/01_Значения.csv','Таблица значений Л1–Л3')}</p>
{geo_table}
<p>Озеро и набережная различены также по графике. Для озера использована светлая площадная заливка. Набережная показана более выраженной линией дорожек. Площадь и длина рассчитаны по геометрии, сохранённой в проекте. {link('https://www.openstreetmap.org/relation/3974315','Водная поверхность Нижнего Кабана в OpenStreetMap')} · {link('https://parkikazani.ru/park/naberezhnaya-ozera-kaban/','Дирекция парков Казани')} · {link('03_Таблицы/16_Л3_Проверки.csv','Проверки и все ID OSM')}</p>
<p>В вопросе о предполагаемых неудобствах два участника одновременно выбрали «Жителям это не мешает» и отдельные возможные неудобства. Отметки подтверждены в исходных анкетах и сохранены в распределении Л3.</p>
{overlap_table}
</section>
<section id="l4"><h2>Ценимые качества, неудобства и избегание</h2>
<details><summary>Полные формулировки вопросов</summary>{q}</details>
<h3>Ценимые качества мест</h3>
<p>Все 63 участника отметили хотя бы один вариант AI–AU. Доля рассчитана от 63 ответивших. Вариант «Другое» выбран дважды. В AV названы прогулка, которая нравится ребёнку, и совпадение возможностей участников встречи. Отметки AI–AU не распределены по объектам AH. Для R004 связь прогулки с Ометьевским лесом подтверждается единственным местом в AH5 и пояснением в AV5.</p>
{table(['Вариант','Участников','Доля ответивших'],q_rows)}
<p>{link('03_Таблицы/14_Л4_Ценимые_качества.csv','Распределение и ID анкет')} · {link('03_Таблицы/15_Место_занятие_качество_неудобство.csv','Место, занятие, качество, неудобство и источник')}</p>
<h3>Как различены оценки и действия</h3>
<p>Прямым избеганием считались явные указания на намерение не ходить или не ездить. Отрицательная оценка включает неудобство, субъективное впечатление и названное место в ответе на AW. Простое перечисление в AG, незнакомство и отсутствие потребности сохранены как контекст, если нет прямой оценки или намерения избегать. Формулировки со связью причины сразу с несколькими местами сохранены целиком, когда нельзя подтвердить отдельную привязку. Общие ответы о предполагаемых неудобствах из Л3 сюда не перенесены.</p>
<p>Прямое избегание описали пять участников. Четверо назвали улицу Баумана. Один участник указал платные дороги без конкретного участка. При наличии избегания и оценки у одного участника по одному месту он учитывается в группе избегания. В таблице сохранены оба фрагмента. Оценки условий и безопасности отражают опыт и впечатления участников. Для состояния дороги, перехода или освещения требуется отдельная проверка на месте.</p>
{table(['Место','Роль на карте','Участников'],[[g['name'],'Прямое избегание' if g['role']=='A' else 'Отрицательная оценка / неудобство',g['n']] for g in mapped])}
<details><summary>Категории причин и число уникальных участников</summary>{table(['Роль','Категория','Участников'],[['Избегание' if r['role']=='A' else 'Оценка / неудобство',r['reason'],r['n']] for r in categories])}<p class="muted">Включены причины с установленной и неустановленной географией. Участники учитываются по одному разу в каждой категории. Категории могут пересекаться.</p></details>
<details><summary>Сверенные фрагменты исходных анкет</summary>{''.join(excerpts)}</details>
<h3>Полнота привязки Л4</h3>
<p>На AG ответили 63 человека, на AW — 62. Проверено {coverage['reviewed_cells']} содержательных ответов и выделено {len(data['reviews'])} фрагментов. Один ответ мог содержать несколько мест, общую причину или контекст. На карте {coverage['places']} различных мест и {coverage['participants']} уникальных участников, представленных {coverage['mapped_rows']} фрагментами из {coverage['mapped_cells']} ответов. У {coverage['unlocated']} аналитических фрагментов из {coverage['unlocated_cells']} ответов не установлена надёжная локализация. Районы целиком и записи вне охвата выделены отдельно.</p>
{table(['Решение','Фрагментов'],coverage_rows)}
<p>Контуры и точки взяты из проверенного проекта или подтверждены источниками. Для пляжа «Локомотив» использован именованный полигон OpenStreetMap. Для метро «Проспект Победы» использована опорная точка станции. Ответ о переходе у проспекта Победы хранится отдельно до установления его точной геометрии. Частоты относятся к названным объектам. Сетка 250 м сохранена в проекте как справочная. {link('https://www.openstreetmap.org/relation/3868277','Контур пляжа')} · {link('https://visit-tatarstan.com/places/camping/plyazh-lokomotiv/','Карточка пляжа')} · {link('https://kazanmetro.ru/metro/','Казанский метрополитен')}</p>
<p>{link('03_Таблицы/11_Л4_Значения_и_геометрии.csv','Значения и источники геометрии')} · {link('03_Таблицы/12_Л4_Свидетельства_AG_AW.csv','Все фрагменты и решения')} · {link('03_Таблицы/13_Л4_Ответы_AG_AW.csv','Ответы, исходные ID и ячейки')} · {link('03_Таблицы/17_Л4_Частоты_причин.csv','Частоты причин')}</p>
</section>
<section id="interviews"><h2>Что поясняют интервью</h2>
<p>Приведены реплики с проверенным авторством. Они помогают понять различия в опыте подхода к остановкам, прогулок и посещения центра. Частоты опроса рассчитаны по анкетам.</p>
{interview}<p>{link('03_Таблицы/18_Л4_Фрагменты_интервью.csv','ID фрагментов, абзацы и ссылки на расшифровки')}</p></section>
<section id="draft"><h2>Предварительный аналитический раздел</h2>
{''.join(f'<p>{escape(p)}</p>' for p in draft[1:])}
<p>{link(draft_name,'Скачать текст')} · {link('04_Код/Воспроизводимость.txt','Порядок воспроизведения')}</p></section>
</main><footer>НИР-3 · Казань · Л2.3</footer></body></html>'''
    (root/'Л2.3_Отчёт.html').write_text(html,encoding='utf-8')
