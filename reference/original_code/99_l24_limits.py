from html import escape
import json
from pathlib import Path
from urllib.parse import quote

ROOT=Path('outputs/NIR3_LOCAL_STAGE2_4')
d=json.loads(Path('work/l24_compiled.json').read_text('utf-8'))

def href(url,label):
    encoded=url if '://' in url else quote(url)
    return f'<a href="{escape(encoded,quote=True)}">{escape(label)}</a>'

def src(filename,label):
    return href(d['inputs']['tables']+'/'+quote(filename),label)

def table(cols,rows):
    head=''.join(f'<th scope="col">{escape(c)}</th>' for c in cols)
    body=''.join('<tr>'+''.join(f'<td class="{"n" if isinstance(v,int) else "s"}">{escape(str(v))}</td>' for v in r)+'</tr>' for r in rows)
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

css='''
:root{--ink:#24342c;--muted:#50655b;--line:#dae5dc;--green:#245447;--paper:#f5f7f3}*{box-sizing:border-box}
body{margin:0;background:var(--paper);font:16px/1.58 'Segoe UI',Arial,sans-serif;color:var(--ink)}header{background:var(--green);color:#fff;padding:34px 6vw 26px}header>div,main,footer{max-width:1100px;margin:auto}
h1{font-size:clamp(1.9rem,5vw,3.15rem);line-height:1.12;margin:.23em 0 .35em}h2{font-size:1.55rem;margin:0 0 9px}h3{margin:19px 0 8px}header p{color:#e8f0e9}
main{padding:4px 22px 22px}section{padding:22px 0;border-bottom:1px solid var(--line)}p{max-width:92ch;margin:.52em 0 .85em}.muted{font-size:.91rem;color:var(--muted)}
a{color:#255849;text-underline-offset:3px}.actions{display:flex;gap:10px 15px;flex-wrap:wrap}header a{background:#e6f1e9;border-radius:5px;padding:6px 11px;text-decoration:none;font-weight:650}
.table{overflow:auto;background:#fff;border:1px solid var(--line);border-radius:6px;margin:11px 0 16px}table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{padding:8px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}th{background:#e6efe8}tbody tr:nth-child(even){background:#f8faf7}tbody tr:last-child td{border:0}.n{text-align:right;font-variant-numeric:tabular-nums}
footer{padding:16px 22px 23px;color:var(--muted)}@media(max-width:700px){header{padding:26px 15px 22px}main{padding:2px 14px 18px}}
'''

audit=d['audit']
coverage=[[r['code']+' · '+r['name'],r['answered'],r['substantive'],r['shown'],r['missing'],r['people'],r['evidence'],r['missing_evidence'],r['context']] for r in audit]
reason_order=list(audit[0]['reasons'])
reason_rows=[[r['code']]+[f"{r['reasons'][k]['places']} / {r['reasons'][k]['evidence']}" for k in reason_order] for r in audit]
l4=d['l4']
a=d['assertions']
document=f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Л2.4 · Ограничения локального анализа</title><style>{css}</style></head><body>
<header><div><strong>НИР-3 · Л2.4</strong><h1>Ограничения локального анализа</h1>
<p>Согласование показателей и причины, по которым часть ответов осталась за пределами карт Л1–Л4.</p>
<div class="actions">{href('НИР-3_Раздел_4.2.docx','Раздел 4.2')}{href('Л2.4_Свод_и_пересечения.xlsx','Свод и пересечения')}</div></div></header>
<main>
<section><h2>Охват карт Л1–Л3</h2>
<p>Основная группа — 63 нынешних жителя. В таблице «место / тип» означает ID из базы QA. Свидетельство — строка с отдельным ID. Несколько свидетельств одного человека по одному месту дают одного участника. Подсчёты проверены по анкетам и ячейкам. {href(d['inputs']['qa'],'Проверенная книга QA')} · {href(d['inputs']['source'],'Исходная книга S01')}</p>
{table(['Показатель','Ответили','Содержательные ответы','Мест на карте','Мест / типов вне карты','Участников на карте','Свидетельств на карте','Свидетельств вне карты','Контекст без ID места'],coverage)}
<p>Отметка BB «Баумана» засчитывается при указании места в контексте чрезмерного скопления туристов. Реплика о туристской функции улицы в BB73 сохранена в проверке смысла и не включена в частоту 37. Набережная Кабана и Нижний Кабан сохранены как разные объекты. {src('10_Л3_Проверка_смысла_BB.csv','Проверка BB73')} · {src('16_Л3_Проверки.csv','Проверка геометрии и исходных отметок')}</p>
<h3>Почему часть ответов осталась вне карты</h3>
<p class="muted">В ячейках указаны число мест или типов ответов и число связанных свидетельств.</p>
{table(['Показатель',*reason_order],reason_rows)}
<p>Ответ «центр» с незаданными границами дали 36 человек в Л1. В AX 18 участников назвали набережную без уточнения. Старо-Татарская слобода включена в свод по названию, но её проверенный контур отсутствует. Голубые озёра сохранены в своде как именованное место за городским охватом. Формулировки с неопределёнными границами приведены в таблицах этапа Л2.3 и исключены из пересечений по конкретным местам. {src('02_Не_показано.csv','Полный список непоказанных мест и типов')} · {src('05_Контекст_без_ID_места.csv','Контекстные записи')}</p>
</section>
<section><h2>Охват Л4</h2>
<p>В AG ответили 63 человека, в AW — 62. Из 94 содержательных ответов выделено 149 проверенных фрагментов. Л4 показывает 33 фрагмента по 16 местам и 21 участнику. В 64 фрагментах из 49 ответов место или границы оценки остались неопределёнными либо отсутствует проверенная геометрия. Целые районы, записи вне городского охвата и контекст вынесены отдельно.</p>
{table(['Решение','Фрагментов'],[[k,n] for k,n in l4['by_status'].items()])}
<p>Оценка участка не переносится на соседние объекты. Например, станция метро «Проспект Победы», одноимённый проспект и ответ о неуточнённом переходе проверены как разные случаи. Записи о возможных последствиях скопления туристов из Л3 не использовались как причины на Л4. {src('12_Л4_Свидетельства_AG_AW.csv','Фрагменты и решения по привязке')} · {src('13_Л4_Ответы_AG_AW.csv','Ответы и точные локаторы')}</p>
</section>
<section><h2>Как читать свод и пересечения</h2>
<p>Для Л1 найдено {a['l1_pair_n']} уникальных пар «участник — место». В 70 парах есть упоминания из двух вопросов, в 12 — из трёх. Эти повторения относятся к {a['l1_people_repeated']} участникам. 501 строка свидетельств относится к 499 парам с учётом вопроса и 405 парам без повторов по вопросам.</p>
<p>Свод включает {len(d['places'])} именованных мест с минимум тремя участниками по одному показателю или с упоминаниями в двух и более показателях. Сохранены именованные места без геометрии и за городским охватом. Два ID ИТ-парка имени Башира Рамеева согласованы по одному объекту OSM. В Л4 исключены случаи с неустановленным адресатом оценки. При прямом избегании и оценке того же места одним человеком эта пара относится к избеганию. Оба фрагмента остаются в трассировке. {src('03_Соответствие_геометрии.csv','Проверенные соответствия объектов')}</p>
<p>Таблица пересечений содержит попарные проверки для ненулевых исходных групп и найденные тройные сочетания. Для вопроса о рекомендации хотя бы одному типу гостя отдельно проверено объединение ID AX и AY с BB. Два сценария сохранены в своде раздельно. Нулевое пересечение описывает проверенные ответы. Оно не устанавливает отсутствие практики.</p>
<p>Из 21 фрагмента шести интервью часть относится к прежнему опыту, часть к практике по времени разговора, часть к предложениям гостям. Авторство и время указаны у каждого фрагмента. Для I01 и отдельных фрагментов I02 доступен конспект интервьюера. Они обозначены как записи, а не дословная речь участника. Локальные ссылки ведут к файлам на этом компьютере. Для проверки при переносе комплекта нужны те же исходные файлы и указанные локаторы.</p>
</section>
</main><footer>НИР-3 · Казань · Л2.4</footer></body></html>'''
(ROOT/'Л2.4_Ограничения.html').write_text(document,encoding='utf-8')
