from pathlib import Path
import sys,json,csv,hashlib,zipfile,collections,re,shutil,io,os
ROOT=Path(__file__).resolve().parents[1];ED=ROOT/'05_Редактируемые_материалы';QA=ROOT/'06_Проверка';START=ROOT/'00_Открыть_сначала'
sys.path.insert(0,str(ED/'runtime'))
import fitz,openpyxl
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.colors import HexColor
from docx import Document
from docx.shared import Mm,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image,ImageOps,ImageDraw
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def rows(p):
 with Path(p).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def csvout(p,data):
 data=list(data)
 with Path(p).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
R=load(QA/'map_records.json');D=json.loads((ED/'sources/diagnosis_20261210.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'));T=load(ED/'sources/tourism_20261207.json');L=load(ED/'sources/residents_20261208.json');CHECK=load(QA/'Геометрическая_проверка.json');ST=rows(QA/'Сводка_зон.csv');CFG=load(ED/'palette_extents.json')
Q={q['id']:q for q in L['survey_questions']};current={r['actor']for r in Q['sample_groups']['records']if r['group']=='Нынешние'}
# Сверка первичной анкеты: только агрегаты покидают приватный каталог.
survey=next(Path(r'C:\Users\Vlada\Downloads').glob('2026-12-08 Опрос жителей Казани*.xlsx'))
wb=openpyxl.load_workbook(survey,read_only=True,data_only=True);v=list(wb.worksheets[0].values);data=[r for r in v[1:]if r[0]];raw={f'R{i:03d}':r for i,r in enumerate(data,1)}
matches={}
for key,col in [('known_places',30),('frequent_places',7)]:matches[key]=dict(checked=len(Q[key]['records']),mismatches=sum(str(raw[r['actor']][col]or'').strip()!=r['text'].strip()for r in Q[key]['records']))
surveycheck=dict(rows=len(data),current=sum(r[4]=='Да, живу в Казани'for r in data),earliest_start=min(str(r[1])for r in data),latest_creation=max(str(r[2])for r in data),matches=matches,sha256=hashlib.sha256(survey.read_bytes()).hexdigest())
dump(QA/'Первичная_анкета_сверка.json',surveycheck)
# Старая коммерческая таблица: одинаковая ссылка = подтверждённое пересечение записи.
oldfile=Path(r'C:\Users\Vlada\Desktop\вкр\Экскурсии коммерческие.xlsx');ww=openpyxl.load_workbook(oldfile,read_only=True,data_only=True);oo=[r for r in list(ww.worksheets[0].values)[1:]if r[0]]
def urlkey(s):return str(s).strip().rstrip('/').split('?')[0]
newprog={urlkey(p.get('url','')):i for i,p in T['programs'].items()if p.get('source')=='K'}
oldmatches=[dict(old_title=r[1],url=r[0],new_id=newprog.get(urlkey(r[0]),''),match='одинаковый URL'if urlkey(r[0])in newprog else'соответствие не установлено')for r in oo]
csvout(QA/'Старая_таблица_12_и_корпус_26.csv',oldmatches)
oldreport=dict(old_rows=len(oo),new_K_records=sum(p.get('source')=='K'for p in T['programs'].values()),matched_by_url=sum(bool(r['new_id'])for r in oldmatches),old_date='не установлена по содержанию таблицы',cause='Пересечение установлено по URL. Причина изменения отбора без исторического реестра критериев не установлена.')
dump(QA/'Сравнение_версий_корпусов.json',oldreport)
manifest=rows(QA/'manifest.csv')
for p,name,purpose,date in [(survey,'survey_20261208.xlsx','Первичная анкета; сверка состава и дословности','08.12.2026 (экспорт); последние временные отметки 06.12.2026'),(oldfile,'old_commercial_12.xlsx','Старая таблица 12 коммерческих экскурсий','дата не установлена')]:
 target=ED/'sources'/name;shutil.copy2(p,target);manifest.append(dict(source=name,purpose=purpose,relative_path=str(target.relative_to(ROOT)),data_date=date,scope='Казань',unit='анкета'if 'survey'in name else'предложение',version_choice='Проверена по содержанию; версия не объединяется молча',sha256=hashlib.sha256(p.read_bytes()).hexdigest(),original_path=str(p)))
manifest=list({r['source']:r for r in manifest}.values());csvout(QA/'manifest.csv',manifest)
# Содержательная проверка двух сообщений: только приватные ID в журнале.
cases=[]
for pid,rid in [('L1_e7800561ab21','R078'),('L1_47c8ccfc2bd8','R050')]:
 o=D['objects'][pid];vv=o['resident_v6'];actors=set(vv['practice_actors'])|set(vv.get('city_conflict_actors',[]));hs=o['hexes'];over=[h for h in hs if {'influence','local'}<=set(next(f['properties']['zone_types']for f in D['hexes']['features']if f['properties']['hex_id']==h))]
 cases.append(dict(place_id=pid,check_actor=rid,mapped_cells=len(hs),overlap_cells=len(over),actor_in_practice=rid in set(vv['practice_actors']),own_tourist_basis=bool(o['O']or o['K']or o['U']),precision=o['precision'],interpretation='Одно сообщение может быть отнесено к нескольким ячейкам; это не независимые участники и не общий объект туристского и местного основания.'))
dump(QA/'Проверка_Ершова_Нариманова.json',cases)
# Из исходного кода следует: строгая туристская база K>0 И U>0, официальные программы не самостоятельный порог.
method='''ПРОВЕРКА МЕТОДИКИ И РАСХОЖДЕНИЙ

Зафиксированы две разные даты: туристские данные 07.12.2026 (meta.data_date), диагностика 10.12.2026 (meta.date), анкета — экспорт 08.12.2026. Снимок OSM 03.11.2026. Материалы задач и Кингисеппа 11.12 сохранены отдельно. Дата создания данного комплекта — 11.12.2026.

Исходный каркас: в build_and_boundary.py туристские ячейки выбраны по K>0 AND U>0. В and_walk15_map.py отбираются рёбра минимального остовного леса сетевых расстояний длиной не более 1125 м = 15 мин при 75 м/мин. Связующей считается нетуристская ячейка с пересечением отобранного пути длиной более 0,01 м. Изолированные исходные туристские ячейки сохраняются. Это расчётная связь, не наблюдаемый маршрут экскурсии. Внутренние пустоты не заполняются.

Сетка сохранена по исходным ID; заново не создавалась. EPSG:32639, метры, порядок координат longitude/latitude при преобразовании. Фактический вертикальный размер ячейки около 250 м, горизонтальный около 288,675 м, площадь около 54126,59 м²; 250 м здесь не длина стороны. Средняя сторона около 144,34 м. Для Кингисеппа отдельно используется EPSG:32635.

Граница 352 ячеек совпала с исходным контуром: симметрическая разность 0 м². Площадь 19,052589 км², 19 компонентов. Все ячейки валидны, повторов ID нет. Геометрия R02 и R05 в обзорных картах одна и та же; окна сохранены в palette_extents.json. Максимальная ошибка доли исходного сектора менее 2e-10. Исходный макет начинает сектора с востока против часовой стрелки; этот принцип сохранён, поскольку проверен по коду rezone_residents.py. Порядок категорий соответствует легенде. В строгом варианте изменённые ячейки переразбиты на равные площади.

Роли и признаки: все 289 туристских ячеек имеют первый признак; ещё 5 связующих имеют его. Поэтому 294 внутри — 289 туристских и 5 существующих связующих, а не 5 новых ячеек. Все 63 связующие имеют потенциал; туристские — 0. Вне каркаса 31 ячейка первого признака и 111 потенциала. Совпадение двух чисел 63 в этой версии подтверждено по ID, а не принято по равенству чисел.

В исходной версии 925 ячеек = 352 + 573. 854 отнесения к зонам соответствуют 550 уникальным ячейкам; без признаков 375. Внутри — 615 отнесений, 352 уникальные ячейки, без признаков 0. Вне — 239 отнесений, 198 уникальных, без признаков 375. Эти 375 означают отсутствие кода в обработанной базе, а не отсутствие практик или полноту обследования. Неизвестные входы, часы и совместимость выделены в crosswalk. «Вне выборки» — всё вне исходного набора; это не территория с нулевым результатом. Полностью отделить «проверено и не выявлено» от «недостаточно первичных данных» для всех пяти признаков невозможно.

Все десять попарных пересечений, распределения 0–5, комбинации и объединения рассчитаны отдельно по исходной и строгой версиям; см. CSV рядом. Потенциал внутри 63/352 = 17,9 %, вне 111/573 = 19,4 %. Это сравнение двух ограниченных наборов, не всей территории Казани.

196 ячеек туристских и местных оснований: 180 внутри и 16 вне. По именованным местам — 59 после семи проверенных синонимов с одинаковой геометрией. Остальные ID не объединялись по близости. Знак места представляет исходную геометрию, а не точку ответа участника.

Помехи: исходная формула types_v6.conflict включает tension_n или review_n; одно ощущение многолюдности могло быть достаточным. В уточнённом варианте отдельно проверены тексты interference, visitor_interference и new_conflicts. Сохранены конкретная помеха или документированное противоречие, включая исторические случаи с датами; многолюдность без последствия и опасения изменений рынка исключены. Получены 14 именованных мест и 56 ячеек вместо исходных 100. Это ручное смысловое уточнение по явно указанным механизмам, не доказательство туристской причины. Неоднозначные случаи и источники приведены в Спорные_записи.csv и Проверка_свидетельств_помех.csv. Исходная репродукция находится только в 07_На_проверку и исключена из основного DOCX и публичного ZIP. Существующая карта задач не пересчитана: её исходный критерий шире, поэтому A09 — иллюстрация предыдущей редакции, не результат строгой диагностики.

Баумана: 40/67 упоминаний избытка, 11/67 ответов в исходной группе помех; все 11 входят в 40. Явное затруднение прохода в анкете описывают два человека, а не все 11. Даты и точные отрезки чаще не указаны. В одном сообщении есть час пик / туристический сезон / массовые события; это альтернативные контексты, не единая установленная причина. Цитаты частных участников не публикуются, поскольку разрешение на цитирование не установлено. Общая линия улицы остаётся только ориентиром.

Ответ о пользовании набережной Кабана не превращается в запрос на сохранение только из-за частоты посещения. Кировская набережная и Кировская дамба не отождествляются: публикация о дамбе использована самостоятельно; исходная спорная привязка требует подтверждения. Из геометрии не извлекались домашние адреса или индивидуальные траектории.

Сеть: 75 м/мин; сервисы — 10 минут, короткие цепочки — 15 минут. Кандидат прохода через одну ячейку проверяется в пределах 10 минут: это иное правило, чем 15-минутная цепочка. На линии LINK_03 1029 м и 13,7 мин от узла основного компонента к узлу обособленного фрагмента у парка Урицкого. Реальные концы сохранены. Путь не удостоверяет вход в парк, тротуар, разрешение прохода или безбарьерность. Источник walk_stop_min унаследован; отдельная полная реплика его алгоритма не выполнена. Ни круговых изохрон, ни прямых между перечнями остановок не построено.

Корпуса: 33/26/570 и аспектная разметка 250/175/57 подтверждены по метаданным и реестрам выбранной версии. Ранее упомянутые 630 отзывов найдены в авторском тексте, но сопоставимый построчный исторический реестр 630 в выбранных источниках не установлен; причина различия 630 и 570 не доказана. 12 коммерческих предложений найдены в исходной Excel-таблице; точное пересечение по URL приведено отдельно. Время цен и рейтингов в старой таблице не назначалось по времени изменения файла. Корпусы нельзя трактовать как поток, спрос или число посещений.

Интервью: шесть текстов в первичном комплекте; связь с анкетами не полностью установлена. Визуальные ментальные карты — семь изображений, не семь независимых участников. A03 показывает только безопасно кодированные именованные места. Ментальная знакомость не добавляется автоматически к ценности или использованию. Независимая авторская проверка аспектного кодирования отзывов не выполнена; это отражено в A01.
'''
(QA/'Методика_и_расхождения.txt').write_text(method,encoding='utf-8')
# Таблицы для основного текста; только агрегаты и перефразированные выводы.
doc=Document(START/'Рисунки_для_НИР3.docx')
body=doc.element.body;children=list(body)
for ix,el in enumerate(children):
 if 'Улица Баумана: основания выводов'in ''.join(el.itertext()):
  for node in children[max(0,ix-1):]:
   if node.tag!=qn('w:sectPr'):body.remove(node)
  break
doc.add_page_break();doc.add_heading('Улица Баумана: основания выводов',level=1)
doc.add_paragraph('Для § 3.2. Точный участок в большинстве ответов не указан; карта улицы сохранена в резерве. Единица счёта — анкета нынешнего жителя, N = 67.')
tab=doc.add_table(rows=1,cols=3);tab.style='Table Grid'
for c,t in zip(tab.rows[0].cells,['Основание','Результат','Предел вывода']):c.text=t
for a,b,c in [('Ощущение избытка туристов','40 из 67','Не измеряет поток и само по себе не доказывает конкретной помехи.'),('Исходная группа ответов о помехах','11 из 67; все входят в группу 40','Содержит разные основания: шум, грязь, навязчивые услуги, избегание, многолюдность.'),('Явное затруднение прохода','2 ответа в анкете','Точные сужения, потоки и очереди не локализованы.'),('Занятие и время','Повседневное передвижение / избегание; в одном сообщении назван час пик, сезон или событие','Общее занятие всех 11 и единый момент помехи не установлены.'),('Связь с туризмом','В части ответов названы туристы и навязчивые экскурсии','Происхождение людей и причинная роль туризма не подтверждены независимо.')]:
 row=tab.add_row().cells
 for cell,t in zip(row,[a,b,c]):cell.text=t
doc.add_paragraph('Нужно уточнить на месте: конкретный участок, занятие человека, время, характер препятствия и альтернативные причины. Публикация «Казанских ведомостей» от 07.11.2024 подтверждает отдельный исторический случай ночного шума, без установления туристского происхождения посетителей.')
doc.add_paragraph('Источники: анкета жителей Казани, экспорт 08.12.2026; первичная разметка ответов; «Казанские ведомости», 07.11.2024. Авторская проверка 11.12.2026.')
doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.save(START/'Рисунки_для_НИР3.docx')
two=Document();s=two.sections[0];s.page_width=Mm(210);s.page_height=Mm(297);s.left_margin=Mm(20);s.right_margin=Mm(20)
two.styles['Normal'].font.name='Times New Roman';two.styles['Normal'].font.size=Pt(11)
two.add_heading('Проверка совпадений по конкретным местам',level=1)
for row in rows(QA/'Два_места_обезличенно.csv'):
 two.add_heading(row['place'],level=2)
 for key,title in [('tourist_basis','Туристское основание'),('resident_basis','Практика или оценка жителя'),('conditions','Пространственные условия'),('conclusion','Обоснованный вывод'),('needs','Что уточнить')]:two.add_paragraph(title+': '+row[key]+'.')
two.core_properties.author='';two.core_properties.last_modified_by='';two.save(START/'Проверка_двух_мест.docx')
pdfmetrics.registerFont(TTFont('Arial',r'C:\Windows\Fonts\arial.ttf'));pdfmetrics.registerFont(TTFont('ArialBold',r'C:\Windows\Fonts\arialbd.ttf'))
mm=72/25.4
def paragraph(c,text,x,y,w,size=10,bold=False):
 p=Paragraph(text.replace('&','&amp;').replace('\n','<br/>'),ParagraphStyle('p',fontName='ArialBold'if bold else'Arial',fontSize=size,leading=size*1.25,textColor=HexColor('#263D43')));ww,hh=p.wrap(w,1000);p.drawOn(c,x,y-hh);return hh
def newpage_pdf(title,source,w=210*mm,h=297*mm):
 buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(w,h));c.setAuthor('');paragraph(c,title,20*mm,h-15*mm,w-40*mm,12,True);paragraph(c,source,20*mm,35*mm,w-40*mm,8);c.save();buf.seek(0);return fitz.open(stream=buf.read(),filetype='pdf')
# Самостоятельные печатные листы: векторная карта + редактируемый текстовый колонтитул.
atlas=fitz.open();printpaths=[]
for r in R:
 if r['status'].startswith('На проверку')or r['code'].startswith('R07'):continue
 src=fitz.open(ROOT/r['pdf']);title=r['title']
 sheet=newpage_pdf(title,'Данные: '+('10–11.12.2026, Кингисепп.'if r['code'].startswith('A11')else'07–10.12.2026, Казань.')+'\nСоздание листа и авторская обработка: 11.12.2026.\n'+r['source'])
 page=sheet[0];page.show_pdf_page(fitz.Rect(25*mm,35*mm,185*mm,260*mm),src,0,keep_proportion=True)
 out=ROOT/'02_Печать'/(r['code']+'.pdf');sheet.save(out,garbage=4,deflate=True);atlas.insert_pdf(sheet);printpaths.append(str(out.relative_to(ROOT)));sheet.close();src.close()
atlas.save(ROOT/'02_Печать/Атлас_НИР3.pdf',garbage=4,deflate=True)
# A3 для главной карты, векторная вставка.
r=next(r for r in R if r['code']=='R05_Kazan_diagnosis');s=newpage_pdf(r['title'],'Строгая редакция помех. Данные разных дат 2022–2026; экспорт 11.12.2026.\n© OpenStreetMap contributors · https://www.openstreetmap.org/copyright',297*mm,420*mm);src=fitz.open(ROOT/r['pdf']);s[0].show_pdf_page(fitz.Rect(20*mm,30*mm,277*mm,380*mm),src,0);s.save(ROOT/'02_Печать/R05_Kazan_diagnosis_A3.pdf');s.close();src.close()
# Каталог: сначала семь основных рисунков, затем резервные группы.
bycode={r['code']:r for r in R};groups=[('R01','R01_Kazan_sources'),('R02','R02_Kazan_frame'),('R03','R03_Kazan_residents'),('R04','R04_Kazan_conditions'),('R05','R05_Kazan_diagnosis'),('R06','R06_Kazan_overlap'),('R07','R07_Baumana')]
catalog=fitz.open()
for start in range(0,len(groups),2):
 buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(210*mm,297*mm));c.setAuthor('');paragraph(c,'Каталог основных рисунков',15*mm,285*mm,180*mm,13,True)
 for j,(code,key)in enumerate(groups[start:start+2]):
  r=bycode[key];top=(268-j*127)*mm;paragraph(c,code+' · § '+r['paragraph']+'\n'+r['title'],110*mm,top,85*mm,10,True);paragraph(c,r['status']+'. '+r['caption'],110*mm,top-32*mm,85*mm,8)
  im=Image.open(ROOT/r['png']);iw,ih=im.size;ww=90*mm;hh=min(110*mm,ww*ih/iw);c.drawImage(str(ROOT/r['png']),15*mm,top-hh,ww,hh,preserveAspectRatio=True,anchor='c')
 c.save();part=fitz.open(stream=buf.getvalue(),filetype='pdf');catalog.insert_pdf(part)
reserve=[]
for code in ['A01','A02','A03','A04','A05','A06','A07','A08','A09','A10','A11','S01']:
 found=[r for r in R if r['code'].startswith(code)];reserve.append((code,found))
for start in range(0,len(reserve),4):
 buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(210*mm,297*mm));c.setAuthor('');paragraph(c,'Дополнительные листы и резерв',15*mm,285*mm,180*mm,13,True)
 for j,(code,rr)in enumerate(reserve[start:start+4]):
  top=(265-j*64)*mm
  if rr:
   r=rr[0];paragraph(c,code+' · § '+r['paragraph']+' · '+str(len(rr))+' файл(а)\n'+r['title'],84*mm,top,110*mm,9,True);paragraph(c,r['status']+'. '+r['caption'],84*mm,top-18*mm,110*mm,8);c.drawImage(str(ROOT/r['png']),15*mm,top-52*mm,64*mm,52*mm,preserveAspectRatio=True,anchor='c')
  else:paragraph(c,code+' — на проверку. Существующие разборы Профсоюзной и «Аэромоста» сохранены отдельно. Геометрия всех элементов и редакция не прошли повторную проверку; новые точки не дорисованы.',15*mm,top,180*mm,10)
 c.save();part=fitz.open(stream=buf.getvalue(),filetype='pdf');catalog.insert_pdf(part)
catalog.save(START/'Каталог_карт.pdf',garbage=4,deflate=True)
# Превью каждого листа и всех страниц PDF для реальной визуальной проверки.
render=QA/'render';render.mkdir(exist_ok=True)
for filename in [START/'Каталог_карт.pdf',ROOT/'02_Печать/Атлас_НИР3.pdf']:
 pdf=fitz.open(filename)
 for j,p in enumerate(pdf):p.get_pixmap(matrix=fitz.Matrix(1,1)).save(render/(filename.stem+'_'+str(j+1).zfill(2)+'.png'))
 for start in range(0,len(pdf),9):
  thumbs=[]
  for j in range(start,min(start+9,len(pdf))):
   im=Image.open(render/(filename.stem+'_'+str(j+1).zfill(2)+'.png')).convert('RGB');im.thumbnail((330,465));tile=Image.new('RGB',(350,490),'white');tile.paste(im,((350-im.width)//2,10));ImageDraw.Draw(tile).text((12,473),str(j+1),fill='black');thumbs.append(tile)
  contact=Image.new('RGB',(1050,490*((len(thumbs)+2)//3)),'#DDDDDD')
  for j,im in enumerate(thumbs):contact.paste(im,((j%3)*350,(j//3)*490))
  contact.save(render/(filename.stem+'_contact_'+str(start//9+1)+'.png'))
print('ASSEMBLED',len(R),'maps; atlas',len(atlas),'pages; catalog',len(catalog),'pages; old commercial matches',oldreport,flush=True)
