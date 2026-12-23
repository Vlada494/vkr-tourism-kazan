from pathlib import Path
import json,csv,hashlib,sys
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'06_Проверка';ED=ROOT/'05_Редактируемые_материалы'
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def writecsv(p,rr):
 with Path(p).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
def readcsv(p):
 with Path(p).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
rr=readcsv(QA/'Два_места_обезличенно.csv')
rr[1]=dict(place='Улица Николая Ершова: проверка несовпадения',tourist_basis='У улицы нет собственных туристских записей; в её привязанных ячейках первый признак не зафиксирован',resident_basis='Сведения об использовании улицы привязаны к 16 ячейкам; число ячеек не равно числу участников',conditions='Именованная улица; точный отрезок ответа не указан',conclusion='В выбранной версии 16 привязанных ячеек и 0 туристско-местных пересечений; контрольные 7 не подтверждены',needs='Сверить редакцию привязки и точный участок; не восстанавливать траекторию')
writecsv(QA/'Два_места_обезличенно.csv',rr)
cw=readcsv(QA/'crosswalk.csv')
if 'zone_status'in cw[0]:
 for r in cw:r['original_zone_status']=r.pop('zone_status')
 writecsv(QA/'crosswalk.csv',cw)
resources=json.loads((ED/'sources/diagnosis_20261210.js').read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
flags=[]
for i,r in resources['resources'].items():
 text=((r.get('name')or'')+' '+(r.get('address')or'')).lower();keys=[k for k in ['утрачен','снесён','снесен','воссоздан','место захоронения неизвестно']if k in text]
 if keys:flags.append(dict(id=i,name=r['name'],status_terms='; '.join(keys),decision='Утрата и неопределённое место исключаются из карты; воссоздание не доказывает подлинности исторического объекта и требует отдельной проверки'))
if flags:writecsv(QA/'Состояние_ресурсов.csv',flags)
note='\nДополнительная проверка контрольных примеров: в выбранной версии у Ершова 16 ячеек, у Нариманова 6; туристско-местные пересечения среди них 0/0. Контрольные 7 и 4 не подтверждены. Это расхождение версии/единицы требует первичного исторического crosswalk; причина без него не назначается. У «Урама» прямое использование подтверждено одним нынешним жителем; упоминание улицы за парком в рекомендациях не приравнено к использованию парка.\n'
p=QA/'Методика_и_расхождения.txt';text=p.read_text(encoding='utf-8')
if 'Дополнительная проверка контрольных примеров'not in text:p.write_text(text+note,encoding='utf-8')
review=dict(date='11.12.2026',style=dict(colors=load(ED/'palette_extents.json')['colors'],opacity=.62,transparency_percent=38,reason='Прямое уточнение пользователя: светлее, чище, пастельнее; видимая подложка'),visual_scope=dict(word='Все 7 страниц основного Word просмотрены в полном рендере; таблица двух мест просмотрена отдельно',main_maps='R01–R06 просмотрены при рабочей ширине; R05 центр проверен крупно',atlas='Страницы атласа просмотрены на контактных листах; отдельные локальные листы дополнительно крупно',catalog='Все страницы просмотрены на контактном листе',screen='R05 просмотрен при 1280×720 после отдельной компоновки 16:9',grayscale='Просмотрена; часть цветов близка по светлоте, основная карта требует цветной печати'),limits=['Полномасштабный визуальный просмотр каждой отдельной резервной панели при 100% не заявляется.','Полевые проверки не выполнялись.','Ручное смысловое уточнение помех не является независимой авторской валидацией всего корпуса.'],corrected=['Обрезанные подписи ориентиров','Слишком узкий фрагмент центра','Тесные подписи локальных масштабных линеек','Английские коды в легенде задач','Излишний охват пустой сетки Кингисеппа','Слишком мелкая компоновка презентационной версии','Непрозрачные заливки и приглушённые цвета по замечанию пользователя'],data_unchanged_by_style_revision=True)
(QA/'Визуальная_проверка.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
(QA/'Стиль_последнее_уточнение.json').write_text(json.dumps(review['style'],ensure_ascii=False,indent=2),encoding='utf-8')
print('Final audit saved; unconfirmed controls explicitly recorded')
