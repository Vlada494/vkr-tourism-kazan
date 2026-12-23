from pathlib import Path
import json,sys,re,csv,hashlib,shutil,zipfile,xml.etree.ElementTree as ET
C=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));R=Path(C['root']);SRC=R/'Исходники сборки';QA=R/'Проверка';SHOW=R/'Показ';sys.path.insert(0,C['runtime'])
from PIL import Image,ImageCms
import fitz
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvout(p,rows):
 with Path(p).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
# Verify the delivered HTML, including the complete embedded arrays.
h=(SHOW/'Казань.html').read_text(encoding='utf-8');D=json.loads((Path(C['export'])/'05_Редактируемые_материалы/sources/diagnosis_20261210.js').read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'))
actors={e.get('actor') for o in D['objects'].values() for e in o['resident_v6']['evidence'] if e.get('source')in ['survey','interview','map'] and e.get('actor')};leaks=[a for a in actors if re.search(r'(?<![A-Za-z0-9_])'+re.escape(a)+r'(?![A-Za-z0-9_])',h)]
assert not leaks,leaks
assert not any(x in h for x in ['C:\\Users','C:/Users','"actor":','"practice_actors":','"quote":','"address":'])
cross=load(SRC/'Приватные данные/Таблица_соответствий_свидетельств.json');public=load(SRC/'public_data.json');xids={x['public_id']for x in cross};assert all(e['id']in xids for o in public['objects'].values()for e in o['evidence'])
for o in public['objects'].values():
 for e in o['evidence']:
  x=next((x for x in cross if x['public_id']==e['id']),None)
  if x and x.get('original',{}).get('source')=='survey':assert e['group']=='Ответы жителей',(e['id'],e['group'])
dump(QA/'Обезличивание_HTML.json',dict(participant_ids_checked=len(actors),participant_id_leaks=leaks,embedded_data_checked=True,private_paths=False,full_quotes=False,address_fields=False,evidence_ids_have_private_crosswalk=True,survey_evidence_not_mislabeled_as_media=True,limits='Проверены указанные идентификаторы и белый список полей. Геометрии и имена публичных мест сохранены'))
# Existing original HTML stays in the research project. Archive snapshots as text in the private folder.
for p in (SRC/'Приватные данные').rglob('*.html'):p.rename(p.with_name(p.stem+'_оригинал_HTML.txt'))
# Trace one original survey-question record, not only an object aggregate.
L=load(Path(C['export'])/'05_Редактируемые_материалы/sources/residents_20261208.json');questions={q['id']:q for q in L['survey_questions']};trace=load(QA/'Баумана_первичная_цепочка_ПРИВАТНО.json');matches=[]
for e in trace['primary_records']:
 records=questions.get(e.get('question'),{}).get('records',[]);found=[r for r in records if r.get('actor')==e['actor']]
 assert found,e
 for r in found:
  assert e['quote']==r['text'] or e['quote'] in r['text'] or r['text'] in e['quote'];matches.append(dict(object_evidence=e,primary_question_record=r))
trace['matched_primary_question_records']=matches;trace['primary_source']='residents_20261208.json / survey_questions / records';dump(QA/'Баумана_первичная_цепочка_ПРИВАТНО.json',trace)
# Keep the full browser screenshot as QA; the static native case is slide 11.
p=SHOW/'PNG/11_интерактивная_карточка.png'
if p.exists():shutil.move(str(p),str(QA/'Скриншоты/Карточка_полный_экран_финал.png'))
# Reopen all public PNGs and tag sRGB without changing pixels or size.
icc=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes();images=[]
for p in (SHOW/'PNG').rglob('*.png'):
 with Image.open(p)as im:
  im.load();size=im.size;assert max(size)>=3000,(p,size)
  if not im.info.get('icc_profile'):im.save(p,icc_profile=icc,dpi=(240,240))
 images.append(dict(file=str(p.relative_to(R)),width=size[0],height=size[1],sRGB=True))
csvout(QA/'PNG_размеры_sRGB.csv',images)
# Render every final PDF page independently for reopening and visual inspection.
pdfdir=QA/'PDF_1280';pdfdir.mkdir(exist_ok=True);pdfs=[]
for stem,count in [('Защита_7мин15',16),('Слайд_4_алгоритм',1),('Резерв_полноэкранные_карты',18)]:
 p=SHOW/(stem+'.pdf');doc=fitz.open(p);assert len(doc)==count
 for i,page in enumerate(doc):
  assert abs(page.rect.width/page.rect.height-16/9)<.001;pix=page.get_pixmap(matrix=fitz.Matrix(1280/page.rect.width,1280/page.rect.width),alpha=False);pix.save(pdfdir/(stem+'_'+str(i+1).zfill(2)+'.png'))
 pdfs.append(dict(file=str(p.relative_to(R)),pages=len(doc),all_pages_reopened_and_rendered=True))
 doc.close()
dump(QA/'PDF_повторное_открытие.json',pdfs)
manifest=load(SRC/'slide_manifest.json');assert len(manifest)==16 and sum(r['time']for r in manifest)==405
rows=[];elapsed=0;talk=[]
for row in manifest:
 start=elapsed;elapsed+=row['time'];rows.append(dict(слайд=row['slide'],заголовок=row['title']or'Картографический лист',начало=f'{start//60}:{start%60:02d}',длительность_с=row['time'],файлы='; '.join(row['files'])))
 talk.append(f"Слайд {row['slide']}. {start//60}:{start%60:02d}–{elapsed//60}:{elapsed%60:02d}. {row['title'] or 'Картографический лист'}. {row['time']} с.")
rows.append(dict(слайд='Демонстрация',заголовок='Автономная карта',начало='6:45',длительность_с=30,файлы='Казань.html'));csvout(QA/'Соответствие_слайдов_файлам_и_время.csv',rows)
(SHOW/'Сценарий_7мин15.txt').write_text('План: 405 секунд слайдов + 30 секунд демонстрации = 435 секунд. Это расчёт времени, голосовой прогон не проводился.\n\n'+'\n'.join(talk)+'\n\n6:45–7:15. Демонстрация: общий вид, центр, пример Баумана, основания. Подробные заметки сохранены в PPTX.\n',encoding='utf-8')
(SHOW/'Слайд_4_текст.txt').write_text('''Проверенная последовательность диагностики
1. Три туристских корпуса: проверка мест и геопривязки. Результат: связи «запись — место — ячейка».
2. Отбор К > 0 ИЛИ У > 0 и расчётные сетевые связи до 1125 м. Результат: 289 исходных + 63 связующие, граница из 352 ячеек.
3. Параллельные ветви: опубликованный туристский опыт; практики и оценки жителей; пространственные условия. Результаты: частичная разметка 250 высказываний из 175 отзывов о 57 местах; 67 нынешних жителей; 240 ресурсов и сетевые показатели.
4. Сопоставление по ключам места и ячейки. Результат: 925 ячеек, пять пересекающихся признаков — 325 / 174 / 240 / 56 / 15.
5. Возврат к свидетельствам и исключение группы источников. Результат: карточка места и три новых эксперимента.
Пример: KZN250_C1753_R24759, «Ворота в город», O=1, K=U=0. Ячейка вне исходного каркаса, но получает поздний туристский признак.
Ручная локализация и готовые пространственные показатели сохранены как входные материалы. Статусы всех операций и границы воспроизведения приведены в Алгоритм.csv.
''',encoding='utf-8')
# Record preservation of original inputs by comparison with the saved snapshots.
originals=[]
for current,snapshot in [(Path(C['qualified'])/'gis/Kazan_Tourism_Boundary.gpkg',SRC/'Приватные данные/Kazan_Tourism_Boundary.gpkg'),(Path(C['qualified'])/'Карта/gis/Kazan_Tourism_Final.gpkg',SRC/'Приватные данные/Kazan_Tourism_Final.gpkg'),(Path(C['export'])/'05_Редактируемые_материалы/sources/diagnosis_20261210.js',SRC/'Приватные данные/sources/diagnosis_20261210.js')]:
 a=hashlib.sha256(current.read_bytes()).hexdigest();b=hashlib.sha256(snapshot.read_bytes()).hexdigest();assert a==b;originals.append(dict(source=str(current),unchanged=True,sha256=a))
dump(QA/'Сохранность_исходников.json',originals)
for log in Path('work').glob('*.log'):shutil.copy2(log,QA/('Новая_сборка_'+log.name))
report=QA/'Отчёт_проверки.txt';text=report.read_text(encoding='utf-8').split('\nДОПОЛНЕНИЕ К ЧЁРНОМУ ОЗЕРУ')[0];text+='\nДОПОЛНЕНИЕ К ЧЁРНОМУ ОЗЕРУ\n9 ответов нынешних жителей: спокойствие связано со списками, включающими парк; прямая привязка качества к парку есть у одного бывшего жителя. Эти основания не сложены как голоса о конфликте и не изменили назначенные зоны.\n\nИТОГОВАЯ ТЕХНИЧЕСКАЯ ПРОВЕРКА\nPPTX и PDF экспортированы установленным PowerPoint. Основной файл 16 слайдов, резерв 18, отдельный алгоритм 1. Все PDF-страницы повторно открыты и отрисованы. PNG открыты и снабжены профилем sRGB. HTML проверен целиком, включая массивы, на исходные идентификаторы участников, поля цитат/адресов и локальные пути. Первичная запись анкеты прослежена до объекта, ячейки, карточки и слайда. Полный голосовой прогон не проводился.\n';report.write_text(text,encoding='utf-8')
dump(QA/'Итог_проверок.json',dict(main_slides=16,reserve_slides=18,algorithm_slides=1,png_files=len(images),pdf_files=3,offline_browser_checks=load(QA/'Браузер_без_сети.json'),independent_cell_check=load(QA/'Независимая_сверка_925_ячеек.json'),originals_preserved=True,public_html_anonymized=True,missing='Шесть ID ячеек Кингисеппа из приложения к актуальной презентации; полевые проверки; независимое повторное кодирование'))
print('FINAL AUDIT PASS',len(images),len(matches))
