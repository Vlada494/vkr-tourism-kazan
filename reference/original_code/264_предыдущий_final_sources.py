from pathlib import Path
import json,sys,zipfile,io,csv
ROOT=Path(__file__).resolve().parents[1];ED=ROOT/'05_Редактируемые_материалы';QA=ROOT/'06_Проверка';START=ROOT/'00_Открыть_сначала'
sys.path.insert(0,str(ED/'runtime'))
from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.enum.section import WD_ORIENT
R=json.loads((QA/'map_records.json').read_text(encoding='utf-8'))
sources={
 'R01':'Официальный туристский портал Казани (go.kzn.ru), Tripster, Яндекс Афиша; Отзовик, IRecommend, Туристер. Туристская база 07.12.2026; авторская обработка 11.12.2026.',
 'R02':'Официальный туристский портал Казани, Tripster, Яндекс Афиша и корпус отзывов; исходный расчёт каркаса 07.12.2026, версия диагностики 10.12.2026. Авторская обработка 11.12.2026.',
 'R03':'Анкетирование жителей Казани, экспорт 08.12.2026; кодированные первичные свидетельства использования и прямой ценности. Авторская обработка 11.12.2026.',
 'R04':'Реестр Комитета РТ по охране объектов культурного наследия; пространственный реестр Казани 08.12.2026; сеть OSM, снимок 03.11.2026. Авторский расчёт связей 10.12.2026; экспорт 11.12.2026.',
 'R05':'Туристские корпуса 07.12.2026; анкета жителей 08.12.2026; датированные публикации СМИ 2022–2026; пространственный реестр и OSM 03.11.2026. Авторская диагностика 10.12 и уточнение 11.12.2026.',
 'R06':'Общий реестр мест туристских корпусов и анкеты жителей Казани; версии 07–10.12.2026. Проверка синонимов и авторская обработка 11.12.2026.'}
for r in R:
 key=r['code'][:3]
 if key in sources:r['source']=sources[key]
 if r['code'].startswith('A01'):r['source']='Отзывы на Отзовике, IRecommend и Туристере: частичная разметка 250 высказываний из 175 отзывов; независимая авторская проверка не выполнена. Дата выгрузки разметки не установлена.'
 if r['code'].startswith(('A02','A03','A08')):r['source']='Анкетирование жителей Казани, экспорт 08.12.2026; интервью и кодированные ментальные карты из первичного комплекта. Авторская обработка 11.12.2026.'
(QA/'map_records.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
# Обновление источников и только изменённых встроенных изображений в готовом документе.
doc=Document(START/'Рисунки_для_НИР3.docx');main=sorted([r for r in R if r['main']],key=lambda r:r['code']);j=0
for p in doc.paragraphs:
 if p.text.startswith('Источник:')and j<len(main):
  p.text='Источник: '+main[j]['source'];j+=1
  for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(9)
for name in ['Heading 1','Heading 2']:
 doc.styles[name].font.name='Times New Roman';doc.styles[name].font.color.rgb=RGBColor(0,0,0)
doc.save(START/'Рисунки_для_НИР3.docx')
path=START/'Рисунки_для_НИР3.docx';buf=io.BytesIO()
with zipfile.ZipFile(path)as zin,zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED)as zout:
 for item in zin.infolist():
  content=zin.read(item.filename)
  if item.filename=='word/media/image4.png':content=(ROOT/'01_Word/R04_Kazan_conditions.png').read_bytes()
  if item.filename=='word/media/image5.png':content=(ROOT/'01_Word/R05_Kazan_diagnosis.png').read_bytes()
  zout.writestr(item,content)
path.write_bytes(buf.getvalue())
notes=['# Подписи и источники','Дата создания: 11.12.2026. Числа относятся к зафиксированным версиям источников.']
for r in R:notes.extend(['',f'## {r["code"]} — {r["title"]}',f'Параграф: {r["paragraph"]}. Статус: {r["status"]}.',r['caption'],'Источник: '+r['source'],f'Файл: {r["png"]}'])
(START/'Подписи_и_источники.md').write_text('\n'.join(notes),encoding='utf-8')
# Настоящая сравнительная таблица по двум местам в отдельном Word.
two=Document();s=two.sections[0];s.orientation=WD_ORIENT.LANDSCAPE;s.page_width=Mm(297);s.page_height=Mm(210);s.left_margin=Mm(15);s.right_margin=Mm(15);s.top_margin=Mm(12);s.bottom_margin=Mm(12)
two.styles['Normal'].font.name='Times New Roman';two.styles['Normal'].font.size=Pt(10)
two.styles['Heading 1'].font.name='Times New Roman';two.styles['Heading 1'].font.color.rgb=RGBColor(0,0,0);two.styles['Heading 1'].font.size=Pt(14)
two.add_heading('Совпадение по месту и совпадение в ячейке',level=1)
table=two.add_table(rows=1,cols=6);table.style='Table Grid';table.autofit=False
heads=['Место','Туристское основание','Практика или оценка жителя','Пространственные условия','Обоснованный вывод','Что уточнить']
for c,t,w in zip(table.rows[0].cells,heads,[33,43,47,45,55,44]):c.text=t;c.width=Mm(w)
with (QA/'Два_места_обезличенно.csv').open(encoding='utf-8-sig',newline='')as f:
 for r in csv.DictReader(f):
  vals=[r['place'],r['tourist_basis'].replace('по общему ID kremlin','по одному именованному ансамблю'),r['resident_basis'],r['conditions'],r['conclusion'],r['needs']]
  for c,t,w in zip(table.add_row().cells,vals,[33,43,47,45,55,44]):c.text=t;c.width=Mm(w)
two.add_paragraph('Источник: туристские корпуса Казани и анкета жителей, версии 07–10.12.2026; авторская проверка 11.12.2026. Индивидуальные маршруты и идентификаторы участников не показаны.')
two.core_properties.author='';two.core_properties.last_modified_by='';two.save(START/'Проверка_двух_мест.docx')
print('Sources and two-place table updated')
