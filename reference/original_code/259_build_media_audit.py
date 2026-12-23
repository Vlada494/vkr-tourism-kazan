import json,re,csv,html,collections,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]; O=R/'outputs/Казань_проверка_СМИ'; O.mkdir(exist_ok=True)
P={p['id']:p for p in json.loads((R/'work/media_inventory.json').read_text(encoding='utf-8'))}
L=json.loads(Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\files-mentioned-by-the-user-2026\outputs\Карта_локального_слоя_Казани_зоны_2026-12-08\data.json').read_text(encoding='utf-8'))
Q={q['id']:q for q in L['survey_questions']}
# Keep every response; merge an explicit spelling duplicate, not different geographies.
P['L1_e8eed6b2e866']['evidence']+=P.pop('NEW_AVIA_TYPO')['evidence']
for r in Q['tourism_protected_places']['records']:
 if not(r['answered'] and r['applicable']):continue
 for pl in r['places']:
  pid=pl['id'];name=pl['name']
  if r['actor']=='R075':pid='outside_center_protect';name='Жилые улицы за пределами центра — без конкретных границ'
  p=P.setdefault(pid,dict(id=pid,name=name,conflict=False,local=False,local_candidate=False,mapped=False,evidence=[]))
  p['local_candidate']=True
  if not any(e.get('actor')==r['actor'] and e.get('question')=='tourism_protected_places' for e in p['evidence']):
   p['evidence'].append(dict(actor=r['actor'],group=r['group'],question='tourism_protected_places',quote=r['text'],kind='protect'))
# A specifically named northern station must not disappear under an unspecified-station label.
un=P['L1_9b7ec6c0e881']
ne=[e for e in un['evidence'] if 'северный вокзал' in e.get('quote','').lower()]
if ne:
 P['north_station']=dict(id='north_station',name='Северный вокзал — «Казань-2»',conflict=True,local=False,local_candidate=False,mapped=False,evidence=ne)
 un['evidence']=[e for e in un['evidence'] if e not in ne]
S={}
def source(sid,pub,date,url,title,summary,kind='СМИ; текст прочитан'):
 S[sid]=dict(id=sid,publisher=pub,date=date,url=url,title=title,summary=summary,verification=kind,accessed='10.12.2026')
source('M01','Казанские ведомости','07.11.2024','https://kazved.ru/news/v-kazani-na-ulice-baumana-zakryli-bar-iz-za-zalob-zitelei-na-sum-5876491','Закрытие бара на Баумана после жалобы на шум','Описаны обращение жильца, измерение ночного шума и временное закрытие бара. Подтверждён конкретный случай нарушения условий проживания; происхождение посетителей не установлено.')
source('M02','Вечерняя Казань','10.06.2024','https://www.evening-kazan.ru/gorodskaia-sreda/articles/ulica-baumana-v-kazani-stala-mestom-zazyval-cirkachey-i-marginalov','Проблемы уличных развлечений и навязчивых предложений на Баумана','Журналистский материал связывает жалобы жителей и гостей с навязчивыми уличными услугами. Отмечено и изменение ситуации после вмешательства властей.')
source('M03','АиФ-Казань','19.09.2022','https://kazan.aif.ru/society/iz-za_pretenziy_kazancev_v_parke_chernoe_ozero_otmenyat_krupnye_meropriyatiya','Изменение программы Чёрного озера после недовольства жителей','Сообщается о недовольстве жителей активной событийной программой и планах перейти к камерным форматам. Это исторический эпизод и объявленное решение, не доказательство неизменного конфликта сегодня.')
source('M04','116.ру','26.03.2025','https://116.ru/text/gorod/2025/03/26/75265700/','Закрытие перехода на Хлебозаводской','Жители описывают потерю привычного прохода к транспорту, школам и другим учреждениям. Приведён ответ районной администрации. Это конфликт доступности повседневных маршрутов, без установленной связи с туризмом.')
source('M05','БИЗНЕС Online','24.06.2025','https://www.business-gazeta.ru/article/675934','Обращения по поводу экранов на Кировской дамбе','Описаны обращения градозащитников и велосипедистов: экраны закрывают вид, а проход становится неудобным. Материал уточняет возможный механизм конфликта, которого нет в кратком ответе анкеты.')
source('M06','Inkazan','30.10.2026','https://inkazan.ru/news/2026-10-30/chopovtsy-i-druzhinniki-prosledyat-za-pyanymi-kazantsami-5720819','Патрулирование и ночное использование Профсоюзной','Описаны ночная концентрация людей, затруднения движения и громкая музыка. Объявлены меры патрулирования. Туристическое происхождение участников не установлено.')
source('M07','Казанские ведомости','21.03.2022','https://kazved.ru/news/to-cem-my-dysim-yadovitaya-xren-kak-zitelei-privolzskogo-raiona-travyat-mestnye-biznesmeny-5847296','Жалобы жителей Модельной на неприятные запахи','Приведены рассказы жителей Модельной и соседних улиц о запахах и обращениях в службы. Дополняет сведения о промышленной среде; не подтверждает всю субъективную оценку Закабанья.')
source('M08','Республика Татарстан','17.03.2025','https://rt-online.ru/news/kupil-kartoshku-i-v-amfiteatr-zhiteli-kazani-nedovolny-perezagruzkoj-starejshih-rynkov','Привычные покупки и реновация Московского рынка','Описаны желание сохранить доступные покупки и привычных продавцов, опасения изменения рынка, а также позиция его представителей. Это свидетельство значимости повседневной функции и нового предмета напряжения.')
source('M09','116.ру','20.10.2025','https://116.ru/text/gorod/2025/10/20/76082854/','Пересмотр озеленения Лядского сада после критики','Сообщается о реакции жителей и активистов и пересмотре проекта озеленения. Поддерживает вывод о ценности привычного облика и необходимости участия жителей; не устанавливает туристическую причину изменений.')
source('M10','Татар-информ','22.10.2025','https://www.tatar-inform.ru/news/meriya-kazani-prokommentirovala-vyrubku-derevev-v-russko-nemeckoi-sveicarii-6003934','Вырубка в Русско-Немецкой Швейцарии','Материал содержит сообщения экоактивистов и ответ мэрии о незаконной рубке. Поддерживает необходимость сохранения природного места; юридический режим каждого участка проверяется отдельно по документам.')
source('M11','Татар-информ','04.12.2023','https://www.tatar-inform.ru/news/utratili-cvet-i-prozracnost-kak-soxranit-golubye-ozera-v-tatarstane-5928123','Рекреационная нагрузка на Голубые озёра','Специалист КФУ связывает изменение состояния озёр с высокой рекреационной нагрузкой. Это экологический механизм чувствительности места; доля туристов среди всех отдыхающих не измерена.')
source('M12','Республика Татарстан','07.12.2026','https://rt-online.ru/news/mense-kupalshhikov-mense-nitratov-v-kazani-podveli-itogi-proekta-xraniteli-golubyx-ozer-552227','Итоги работы хранителей Голубых озёр','Со ссылкой на участников проекта сообщается об улучшении воды и сохраняющихся нарушениях режима. Более поздние сведения уточняют прежний диагноз: проблема менялась, а природоохранная работа продолжается.')
source('M13','KazanFirst','05.02.2024','https://kazanfirst.ru/articles/perestrojka-kak-park-chernoe-ozero-ozhivil-czentr-kazani-i-stal-mestom-pribyli','Повседневные занятия на Чёрном озере','Описаны прогулки, встречи, пикники, пробежки и культурные занятия. Материал поддерживает наличие разнообразных практик, но не измеряет долю горожан, считающих парк ценным.')
source('M14','Enter','Дата публикации не установлена','https://entermedia.io/city/kak-otsenivayut-obshhestvennye-prostranstva-kazani-urbanisty-media-i-gorozhane/','Отдельное исследование общественных пространств Казани','Пересказ исследования «Промрейтинга»: мнение жителей, медийность и экспертные критерии рассмотрены отдельно. Использован только как дополнительный контекст удобства восьми пространств. Дата и полная методика исходного опроса требуют уточнения; рейтинги не переносятся в нашу выборку.')
source('M15','АиФ-Казань','22.07.2026','https://kazan.aif.ru/society/details/-trete-mesto-gid-po-populyarnym-obshchestvennym-centram-kazani','Общественные центры для досуга и занятий','Гид описывает функции «Смены», Национальной библиотеки и «Урама». Подтверждает наличие занятий и инфраструктуры; редакционная рекомендация сама по себе не доказывает особую ценность для местных жителей.')
source('M16','Республика Татарстан','12.08.2025','https://rt-online.ru/news/ni-shika-ni-bleska-kazanczy-i-turisty-kritikuyut-sostoyanie-kremlevskoj-naberezhnoj-528321','Состояние Кремлёвской набережной','Журналистский осмотр и высказывания жителей касаются износа и содержания набережной. Есть пример прогулки с собакой. Эти сведения дополняют диагностику, но не подтверждают именно чрезмерное количество туристов.')
source('M17','Татар-информ','04.03.2026','https://www.tatar-inform.ru/news/4-mlrd-rublei-na-pervom-etape-cto-poyavitsya-v-etnoparke-v-admiralteiskoi-slobode-v-kazani-6019221','Проект этнопарка в Адмиралтейской слободе','В изложении авторов проекта описаны заброшенный участок и планы его преобразования. Это контекст состояния конкретной территории, а не независимое доказательство проблем всей слободы или завершённого благоустройства.')
source('M18','Enter','Дата публикации не установлена','https://entermedia.io/city/sovremennaya-infrastruktura-sobytijnaya-programma-i-ekologiya-kakoj-mozhet-stat-territoriya-u-rechnogo-porta/','Обсуждение развития территории речного порта','Дискуссия проведена совместно с девелопером: участники обсуждают бывшую промзону, доступность и планы. Используется как контекст и позиция заинтересованных участников, не как независимая оценка жителей.')
source('M19','KazanFirst','21.09.2026','https://kazanfirst.ru/articles/q-na-kulagina-i-unikod-na-tehnicheskoj-kak-zastraivayut-zhilyom-promzonu-v-privolzhskom-rajone','Жилая застройка на промышленной территории','Описаны сохраняющиеся производства и новая застройка в районе Технической. Дополняет характеристику промышленной среды; отмечено улучшение безопасности относительно прошлого, поэтому историческая репутация не равна нынешней опасности.')
source('M20','БИЗНЕС Online','14.08.2026','https://www.business-gazeta.ru/article/708958','Развитие прогулочного кольца набережной Кабана','Описаны прогулочная и велосипедная инфраструктура, развитие набережной и заявленные планы. Не даёт измерения чрезмерного туристического присутствия; планируемые работы не считаются автоматически выполненными.')
source('M21','АиФ-Казань','05.08.2026','https://kazan.aif.ru/society/pod-zapretom-gde-kupatsya-v-kazani-v-2026-spisok-razreshennyh-plyazhey','Качество воды на пляже «Локомотив»','Со ссылкой на Роспотребнадзор описано сезонное несоответствие качества воды. Это ограничение конкретного занятия — купания в указанный период, а не запрет прогулок или застройки всего гексагона.')
source('M22','Республика Татарстан','24.09.2026','https://rt-online.ru/news/iz-za-doroznyx-rabot-na-ulice-nikolaia-ersova-v-kazani-obrazovalas-ogromnaia-probka-548349','Пробка на Ершова и перекрытие Карла Маркса','Зафиксирован конкретный эпизод затора, связанный с дорожными работами, ДТП и перекрытием. Поддерживает наличие транспортных затруднений, но одна новость не доказывает постоянство пробок.')
source('M23','Казанские ведомости','27.02.2023','https://kazved.ru/news/ziteli-kazanskix-zk-vesna-i-svetlaya-dolina-pozalovalis-na-nevozmoznosti-vexat-v-gorod-5859900','Жалобы на выезд с Мамадышского тракта','Сообщается об обращениях жителей двух ЖК, пробках и интервалах автобусов. Это исторический контекст доступности конкретных жилых территорий; состояние всей магистрали сегодня не установлено.')
E={}
def entry(pid,sids,result,note):E[pid]=dict(source_ids=sids.split(),media_result=result,interpretation=note)
entry('baumana','M01 M02','Совпадение по механизму','Совпадают жалобы на шум и навязчивые услуги. Случай с баром относится к ночному досугу; туристическое происхождение его посетителей не установлено.')
entry('blacklake','M03 M13','Совпадение и изменение ситуации','Подтверждены разнообразные занятия и исторический эпизод недовольства программой. Объявлен переход к более спокойным форматам; актуальность конфликта нужно проверять отдельно.')
entry('profsoyuznaya','M06','Совпадение по механизму','Подтверждён механизм ночного шума и тесноты. Причина — ночное использование улицы, без разделения посетителей на жителей и туристов.')
entry('L1_f99df9184671','M04','Совпадение по механизму','Прямое совпадение: перекрытый привычный переход и вынужденный обход. Это доступность повседневных маршрутов, а не конфликт с туристами.')
entry('kirov_dam','M05','Уточнение механизма','В анкете причина не указана. Публикация добавляет отдельный конфликт вида и безопасности велопроезда; нельзя приписывать этот мотив респонденту.')
entry('modelnaya','M07 M19','Контекст и дополнение','Промышленная среда подтверждается; запахи — дополнительный случай из СМИ. Исходный ответ об эмоциональном восприятии не превращается в измерение загрязнения.')
entry('moscow_market','M08','Практики и новый предмет напряжения','Подтверждена повседневная торговая функция и описаны опасения её утраты при реновации. Этот конфликт найден в СМИ, а не добавлен задним числом в ответы анкеты.')
entry('lyadsky','M09','Значимость и изменение ситуации','Зафиксирована реакция на изменение привычного озеленения и пересмотр проекта. Это аргумент для участия жителей, не доказательство неприятия ими любого туризма.')
entry('german_switzerland','M10','Значимость и уязвимость','Сходятся запрос респондента сберечь природное место и сведения об общественной защите. Запреты для конкретного проекта требуют отдельной проверки режима территории.')
entry('blue_lakes','M11 M12','Нагрузка, сохранение и изменение ситуации','Есть экспертное описание рекреационной нагрузки и позднее сообщение об улучшении. Не следует фиксировать диагноз 2023 года как неизменное состояние 2026 года.')
entry('kremlin_bank','M16 M14','Практики и иная проблема','Материал об износе подтверждает прогулочное использование, но не служит подтверждением избыточного туристического потока из анкеты.')
entry('admiral','M17','Контекст территории','Есть описание заброшенного участка и проекта его изменения. Нельзя распространить состояние участка на всю слободу или считать проект уже реализованным.')
entry('riverport','M18','Контекст заинтересованных участников','Обсуждаются доступность и преобразование промышленной территории. Совместный материал с девелопером не доказывает массовую локальную ценность или согласие жителей.')
entry('L1_b1fa190608ab','M19','Контекст территории','Подтверждается сохраняющееся промышленное использование. Это не доказательство опасности всей улицы и не установленное влияние туризма.')
entry('lokomotiv','M21','Иной вид небезопасности','Санитарная ситуация 2026 года касается купания. Причина ощущения небезопасности в ответе не раскрыта, поэтому прямое совпадение мотива не установлено.')
for pid in ['L1_e7800561ab21','L1_3d70b1ca0880']:
 entry(pid,'M22','Эпизод транспортного затруднения','Есть пример затора на названной улице. Одна датированная новость не измеряет частоту пробок и не устанавливает их туристическую причину.')
entry('L1_2f690815aa21','M23','Контекст доступности','В анкете говорится об удалённости. Публикация добавляет исторический случай затруднённого выезда жителей конкретных ЖК; это не полное совпадение мотивов.')
for pid in ['gorkomet','gorky','uritsky','chempark','krylya','victorypark','ekiyat']:
 entry(pid,'M14','Контекст отдельного исследования','Есть отдельная оценка удобства пространства жителями; не мера его значимости.')
for pid in ['smena','library','uram']:
 entry(pid,'M15','Контекст практик','Описаны занятия и функции места; особая значимость для жителей этим не измерена.')
for pid in ['kaban','L1_dd47752dfe56']:
 entry(pid,'M20','Контекст практик','Описана прогулочная инфраструктура. Подтверждение именно чрезмерного туристического присутствия не установлено.')

# These records do not identify a mappable place or a public-space problem.
excluded={
'L1_fdeef2c05da0':'Обобщение спальных районов. Нет одной территории, которой можно приписать оценку.',
'L1_427970b4afde':'Границы центра не заданы. Фрагменты многосоставного ответа относятся к разным местам.',
'L1_5988f0cc6ada':'Не указан проспект. Нельзя автоматически выбрать проспект Победы.',
'QA_d040153eb9e6':'Назван тип проблемы, конкретные улицы не перечислены.',
'QA_beb277e661af':'Назван тип дорог, конкретные участки не перечислены.',
'QA_42be6c3a709c':'Описан тип среды, конкретные трассы не названы.',
'L1_1b165941d8bb':'Промзоны как тип территории; конкретные Портовая, Техническая и Модельная проверяются отдельно.',
'L1_dfc9fe746d04':'Отделение не названо; нельзя выбрать произвольный адрес.',
'QA_16823d945222':'Назван тип учреждений без конкретного места.',
'L1_954bffcf242b':'Личный опыт обращения за помощью; не раскрывается и не используется как характеристика общественного пространства.',
'QA_c168d6a83e3d':'Личное воспоминание, не конфликт использования городской среды. Адрес и обстоятельства исключены из показа.',
'L1_2cc648a7df83':'Обобщённая оценка религиозных объектов, конкретное место не названо.',
'QA_18717cba01c1':'Название недостаточно однозначно для выбора объекта.',
'QA_5a65face0a8f':'Новые жилые районы названы обобщённо, границы отсутствуют.',
'QA_890ac4f5ee27':'Назван тип переходов; переход у проспекта Победы проверяется отдельной строкой.',
'QA_f77b0ce23f1d':'Описан тип среды без конкретных дворов.',
'QA_14da51adbf03':'Автоматическая привязка требует ручной проверки смысла; не добавляет отдельный конфликтный район.',
'L1_20a606684f5a':'Слишком широкий участок между ориентирами; маршрут и границы не заданы.',
'L1_f2fde8bbe227':'Не указана набережная; нельзя автоматически выбрать Кремлёвскую.',
'L1_5b3f869a5097':'Личное переживание расставания; аэропорт находится вне городской территории анализа.',
'L1_ae65dbac40a8':'Неясно, сад «Эрмитаж» или музейный центр. Ответ о сохранении учтён без произвольного геокодирования.',
'L1_4feb02768202':'Ценен тип городской среды — деревянные улицы. Конкретные улицы не названы.',
'outside_center_protect':'Запрос сохранить повседневные жилые территории; конкретные улицы и границы отсутствуют.'
}
ambiguous={
'L1_5b7f000b8ee5':'Квартала — разговорное название без заданной границы. Поиск контекста возможен, заполнение всех гексагонов района — нет.',
'L1_8af07eb8770c':'«Кольцо» может означать площадь, ТРК или окружение. Не объединено автоматически с контуром здания.',
'QA_d63e642a9361':'Окрестности Кольца требуют уточнения; материал о самом ТРК не характеризует всю окрестность.',
'QA_9e93046f9aed':'Окрестности Южного не имеют отдельной границы; проверены вместе с ориентиром, без разнесения на произвольные ячейки.',
'L1_9b7ec6c0e881':'Неуточнённые вокзальные упоминания не объединены автоматически с Казанью-Пассажирской.',
'L1_cdaee1c32d93':'Неясно, улица или более широкий район Дубравной. Проверка проведена по названию.',
'L1_d567e00b8a1c':'Тукаевская может быть разговорным/историческим обозначением улицы Тукая. Исходное название сохранено.',
'L1_d3da0eb35dbf':'Окрестности старого театра Камала без границы; не равны самому зданию.',
'zakabanye':'Широкое Закабанье без заданной границы. Материал о Модельной не относится автоматически ко всему Закабанью.'
}
queries=[];raw_candidates=[]
first=[['Казань улица Баумана жители зазывалы шум жалобы','Казань Кремль туристы очереди многолюдно жалобы','Казань Кремлевская набережная жители шум прогулки','Казань Голубые озера туристы нагрузка жители сохранение']]
for f in sorted((R/'work/media_search').glob('batch*.txt')):
 s=f.read_text(encoding='utf-8');qs=[]
 if s.startswith('QUERIES '):
  try:qs=json.loads(s.splitlines()[0][8:])
  except Exception:pass
 elif f.name=='batch01.txt':qs=first[0]
 for q in qs:queries.append(dict(query=q,batch=f.name))
 for b in re.split(r'-{30,}',s):
  m=re.search(r'^([^\n]+?) \((https?://[^\s]+)\)\s*\n',b,re.M)
  if not m:continue
  title,url=m.groups()
  if '.pdf' in url or '/author/' in url or '/date/list' in url or '/text/tags/' in url:continue
  raw_candidates.append(dict(title=title,url=url,batch=f.name))
def norm(s):return re.sub(r'[^а-яa-z0-9 ]',' ',s.lower().replace('ё','е'))
special={
'L1_e8eed6b2e866':['авиастроительный','авиастроитель'], 'L1_17ce6553905d':['жилплощадка'],
'central_market':['центральный колхозный рынок'], 'gafuri_street':['мазита гафури'],
'L1_d567e00b8a1c':['тукаевская'], 'L1_75a2e5ae9018':['тукаевская','площадь тукая'],
'north_station':['северный вокзал'], 'station':['казань пассажирская'],
'L1_9b7ec6c0e881':['северный вокзал','казань пассажирская'],
'L1_3d70b1ca0880':['карла маркса'],'L1_f8fac8edee0a':['гвардейская'],
'L1_5b7f000b8ee5':['квартала'],'L1_cfb6a0ee57a9':['деревня универсиады'],
'L1_3be3d188d23e':['проспект победы'],'metro_prospect':['проспект победы'],
'L1_8af07eb8770c':['кольцо'],'QA_d63e642a9361':['кольцо'],
'QA_9e93046f9aed':['южный'],'zakabanye':['закабанье'],
'kamal_old':['старое здание театра камала'],'L1_d3da0eb35dbf':['старое здание театра камала'],
'kazan_mall':['казанмолл'],'blue_lakes':['голубые озера'],
'kaban':['кабан'],'L1_dd47752dfe56':['кабан'],
'tatarskaya_street':['улица татарстан'],'gorky':['горького'],
'library':['национальная библиотека'],'tukay_square':['площадь тукая'],
'metro_tukay':['площадь тукая'],'metro_amet':['метро аметьево'],
'metro_gorki':['метро горки'],'metro_yashlek':['метро яшлек','метро яшьлек'],
'lenin_dam':['ленинская дамба'],'millennium':['мост миллениум'],
'zero_km':['нулевой километр'],'chasha':['чаша'],'hermitage_garden':['сад эрмитаж'],
'smena':['смена'],'cherny_street':['чернышевского'],'pushkin_street':['пушкина'],
'sandetsky':['сад сандецкого'],'festival':['фестивальный бульвар'],
'L1_6e18812fba47':['московский район'],'L1_17e87ef3d4f4':['ново савиновский'],
}
stop={'улица','парк','сад','район','жилой','цпкио','им','у','дк','комплекс','тц','трк','метро','бывший','рт','центр','семьи','казан','казанский','казанская','казани','слобода','озеро','нижний','канал','города','городской','площадь','габдуллы','кукол','театр','прежнее','здание','набережная','церкви','храм','всех','театра','горожане','часть','не','уточнено'}
for p in P.values():
 pid=p['id'];ev=p['evidence']
 p['current_negative_actors']=sorted({e['actor']for e in ev if e.get('group')=='Нынешние' and e.get('question')in ['negative_places','avoided_places','tourism_locations']})
 p['protect_current_actors']=sorted({e['actor']for e in ev if e.get('question')=='tourism_protected_places' and e.get('group','Нынешние')=='Нынешние'})
 p.update(E.get(pid,dict(source_ids=[],media_result='Подходящее подтверждение не установлено',interpretation='В выполненном поиске не установлена публикация, подтверждающая именно смысл ответа. Это не опровергает личный опыт и не отменяет данные анкеты.')))
 terms=special.get(pid)
 if not terms:
  name=p['name'].split('—')[0].split('/')[0]
  terms=[w for w in norm(name).split()if len(w)>=4 and w not in stop]
 p['search_queries']=[q for q in queries if any(norm(t).strip() in norm(q['query'])for t in terms)] if pid not in excluded else []
 if pid in excluded:p.update(media_result='Не отдельный объект проверки',interpretation=excluded[pid])
 elif pid in ambiguous:p['interpretation']=ambiguous[pid]+' '+p['interpretation']
 p['spatial_caution']=ambiguous.get(pid,excluded.get(pid,''))
 p['search_status']='Проверен по названию/ориентиру' if p['search_queries'] else ('Не локализуется / исключён по смыслу' if pid in excluded else 'Нужно дополнить адресный поиск')
 # Remove duplicated copies of survey evidence created by the previous map join.
 seen=set();clean=[]
 for e in ev:
  if not e.get('actor','').startswith('R'):continue
  key=(e.get('actor'),e.get('question'),e.get('quote'))
  if key in seen:continue
  seen.add(key);e=dict(e)
  if pid in ['L1_954bffcf242b','QA_c168d6a83e3d']:e['quote']='[Личные обстоятельства исключены из показа]'
  e['question_title']=Q.get(e.get('question'),{}).get('title',e.get('question',''))
  clean.append(e)
 p['evidence']=clean
 # Article lookup is just a navigation aid; it does not create confirmation.
 p['candidate_urls']=list(dict.fromkeys(c['url']for c in raw_candidates if any(norm(t).strip() in norm(c['title']) for t in terms)))[:7] if pid not in excluded else []

rows=sorted(P.values(),key=lambda p:(not p['conflict'],p['name']))
for p in rows:
 if p['search_status']=='Нужно дополнить адресный поиск':print('MISSING',p['id'],p['name'])
out=dict(date='10.12.2026',places=rows,sources=list(S.values()),queries=queries,candidates=list({x['url']:x for x in raw_candidates}.values()))
(O/'Реестр_мест.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
with (O/'Реестр_мест.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';');w.writerow(['Идентификатор','Место','Есть негативные упоминания в исходных вопросах','Кандидат практик/ценности','Упомянувшие нынешние жители в негативных вопросах — не итоговая оценка конфликта','Пользователи места по прежнему реестру','Просьбы сберечь — нынешние жители','Результат СМИ','Интерпретация','Публикации','Поисковые запросы','Исходные ответы'])
 for p in rows:w.writerow([p['id'],p['name'],p['conflict'],p['local_candidate'],len(p['current_negative_actors']),p.get('practice_n',''),len(p['protect_current_actors']),p['media_result'],p['interpretation'],' | '.join(S[x]['url']for x in p['source_ids']),' | '.join(q['query']for q in p['search_queries']),' | '.join(e['actor']+': '+e.get('quote','')for e in p['evidence'])])
(O/'Источники.json').write_text(json.dumps(list(S.values()),ensure_ascii=False,indent=2),encoding='utf-8')
(O/'Журнал_поиска.json').write_text(json.dumps(queries,ensure_ascii=False,indent=2),encoding='utf-8')
print('COUNTS',len(rows),'negative',sum(p['conflict']for p in rows),'local_candidates',sum(p['local_candidate']for p in rows),'search_queries',len(queries),'verified_sources',len(S),'with_read_source',sum(bool(p['source_ids'])for p in rows),'excluded',len(excluded))

esc=html.escape
def link(sid):
 s=S[sid];return '<a href="'+esc(s['url'],quote=True)+'" target="_blank" rel="noopener">'+esc(sid+' · '+s['publisher']+' · '+s['date'])+'</a>'
cards=[]
for p in rows:
 refs='<br>'.join(link(x)for x in p['source_ids'])or 'Подтверждение не установлено'
 evidence=''.join('<li><b>'+esc(e['actor'])+'</b> · '+esc(e.get('group','Нынешние — по реестру карты'))+'<br><small>'+esc(e['question_title'])+'</small><p>'+esc(e.get('quote',''))+'</p></li>'for e in p['evidence'])
 search='<br>'.join(esc(q['query'])for q in p['search_queries'])or esc(p['search_status'])
 candidates=''.join('<li><a href="'+esc(u,quote=True)+'" target="_blank" rel="noopener">'+esc(u)+'</a></li>'for u in p['candidate_urls'])
 flags=('Негативные вопросы · 'if p['conflict']else'')+('Практики / ценность'if p['local_candidate']else'')
 cards.append('<tr data-conflict="'+str(int(p['conflict']))+'" data-local="'+str(int(p['local_candidate']))+'" data-verified="'+str(int(bool(p['source_ids'])))+'" data-search="'+esc(p['name']+' '+p['interpretation'],quote=True)+'"><td><b>'+esc(p['name'])+'</b><p class="muted">'+esc(flags)+'</p><small>Нынешние жители: '+str(len(p['current_negative_actors']))+' в негативных вопросах; '+str(p.get('practice_n','—'))+' в прежнем реестре практик; '+str(len(p['protect_current_actors']))+' просьб сберечь.</small><details><summary>Ответы и вопросы анкеты</summary><ul>'+evidence+'</ul></details></td><td><span class="tag">'+esc(p['media_result'])+'</span><p>'+esc(p['interpretation'])+'</p>'+refs+'</td><td><details><summary>Поиск и найденные кандидаты</summary><p>'+search+'</p><p><b>Ссылки ниже — только поисковые кандидаты. Они не признаны подтверждением без прочитанного подходящего текста.</b></p><ul>'+candidates+'</ul></details></td></tr>')
catalog=''.join('<article id="'+s['id']+'"><b>'+s['id']+' · '+esc(s['publisher'])+' · '+esc(s['date'])+'</b><h3><a href="'+esc(s['url'],quote=True)+'" target="_blank" rel="noopener">'+esc(s['title'])+'</a></h3><p>'+esc(s['summary'])+'</p></article>'for s in S.values())
stats=[('Мест и обобщённых записей',len(rows)),('Из негативных вопросов',sum(p['conflict']for p in rows)),('Практики и запросы сберечь',sum(p['local_candidate']for p in rows)),('Прочитанных источников в реестре',len(S))]
stathtml=''.join('<div><strong>'+str(n)+'</strong><span>'+t+'</span></div>'for t,n in stats)
page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Казань · Проверка опроса по СМИ</title><style>
:root{--ink:#24313a;--muted:#64716f;--ochre:#b28742;--paper:#f6f3eb}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,Segoe UI,sans-serif}main{max-width:1450px;margin:auto;padding:44px 30px}h1{font-size:clamp(28px,4vw,48px);line-height:1.13;max-width:1000px}h2{font-size:26px;margin-top:45px}h3{font-size:18px}a{color:#28696a;text-underline-offset:3px}p{margin:.65em 0}.lead{max-width:1050px;font-size:19px}.muted,small{color:var(--muted)}small{font-size:13px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin:30px 0}.stats div{padding:20px;background:#fff;border-top:3px solid var(--ochre)}strong{display:block;font-size:32px}.stats span{font-size:14px}.note{background:#eee5d2;border-left:4px solid var(--ochre);padding:18px 22px;max-width:1150px}.method{max-width:1100px}.toolbar{display:flex;flex-wrap:wrap;gap:14px;align-items:center;background:var(--paper);position:sticky;top:0;padding:16px 0;z-index:2}input[type=search],select{padding:11px 14px;border:1px solid #c9c8bf;border-radius:4px;background:white;font:inherit}input[type=search]{width:330px}table{border-collapse:collapse;width:100%;background:#fff;font-size:14px}th{text-align:left;background:#e6e9e3;padding:16px}td{vertical-align:top;padding:20px 16px;border-bottom:1px solid #dedfd6}td:first-child{width:37%}td:nth-child(2){width:48%}td:last-child{width:15%}td a{overflow-wrap:anywhere}summary{cursor:pointer;color:#66522d;margin-top:14px}details li{margin:12px 0}details p{font-size:13px}.tag{display:inline-block;background:#ece9dc;padding:4px 8px;font-size:12px;border-radius:3px}#catalog{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}article{padding:22px;background:#fff}article p{font-size:14px}article b{font-size:12px;color:var(--muted)}@media(max-width:800px){main{padding:24px 14px}.stats{grid-template-columns:repeat(2,1fr)}#catalog{grid-template-columns:1fr}td,th{padding:12px 8px}.tablewrap{overflow-x:auto}table{min-width:800px}}@media print{.toolbar{position:static}details{display:none}main{padding:0}body{font-size:11px}.tablewrap{overflow:visible}article{break-inside:avoid}a{color:inherit}}
</style><main><p class="muted">Пространственная диагностика туристского каркаса Казани · 10 декабря 2026</p><h1>Что подтверждают публикации о местах из опроса</h1><p class="lead">Поиск проведён до изменения правил и карты: проверены названные места из негативных вопросов, в том числе единичные, и места из слоя практик горожан. Дополнительно восстановлены пропущенные ответы о сохранении мест.</p><div class="stats">STATS</div>
<div class="note"><b>Это проверка содержания свидетельств, а не способ увеличить количество ответов.</b> Материал СМИ может уточнить механизм проблемы, показать ценность привычного использования или изменение ситуации. Он не превращает одного участника опроса в нескольких и не доказывает мнение всех жителей.</div>
<div class="method"><h2>Как читать результат</h2><p>В реестр включены все записи трёх вопросов: об избегаемых местах, неприятных эмоциях и чрезмерном количестве туристов. Это список для проверки, а не готовый перечень конфликтов. «Не нравится здание», «далеко от меня» и «туристы мешают пройти» — разные основания. Многосоставной ответ не приписывается целиком каждому упомянутому в нём месту.</p><p>Для локального слоя взяты все 54 места с хотя бы одним свидетельством в прежнем реестре практик, включая места ниже прежнего порога зоны. Дополнительно включены все прямо названные ответы на вопрос, что лучше не делать популярнее. Полный поиск всех возможных повседневных мест города не проводился: граница корпуса здесь — перечисленные данные.</p><p>Сохраняются ответы всех 78 участников с разделением на нынешних, бывших и никогда не живших в Казани. Для будущих долей нынешних жителей используется отдельная выборка 67 человек; показатель наличия упоминания в таблице не является долей конфликтующих жителей. Числа практик из прежнего реестра приведены для сверки и не являются новым пересчётом всей анкеты.</p><p>Поиск выполнен по названиям и механизмам жалоб в городских и региональных изданиях. Журнал запросов сохранён. Источники с прочитанным подходящим текстом отделены от поисковых кандидатов. Общие типы мест и личные обстоятельства не проверяются как самостоятельные городские объекты. Отсутствие найденной статьи не означает отсутствия практики или проблемы. Поиск не является исчерпывающим мониторингом всех публикаций.</p><p>При датированной статье фиксируется дата публикации; две страницы без установленной даты используются только как контекст. Более поздние сведения об изменениях сохранены рядом с историческими случаями. Дата отсечения — 10.12.2026. Сведения из перепечаток одного события не считаются независимыми случаями.</p>
<h2>Что меняется в методике</h2><ol><li><b>СМИ — отдельный признак проверки.</b> В карточке: что сказано в опросе → что найдено → совпадает ли механизм → дата → что из этого следует для решения.</li><li><b>Конфликт требует описанного противоречия.</b> Если поток, шум, перекрытие или изменение функции мешают конкретному использованию — фиксируем случай напряжения. Отдельно указываем, установлена ли связь с туристами. Неприязнь к облику или личное воспоминание сами по себе конфликт интересов не доказывают.</li><li><b>Практики и ценность показываем в одной зоне, но разными полями карточки.</b> Использование подтверждается ответами о частых посещениях, знакомых и часто используемых местах, маршрутах и досуге. Запрос сохранить место подтверждается прямой просьбой сберечь или конкретным свидетельством защиты привычного использования. Частое посещение само по себе не означает запрет новых туристских решений.</li><li><b>Проектный приоритет сохранения требует проверки последствий.</b> Прямой запрос жителя сохраняем даже при одном ответе. Отказ от усиления туристского использования — авторское проектное решение, которое нужно связать с уязвимой практикой и ожидаемым вмешательством, а не приписывать всем горожанам.</li><li><b>Ограничение всегда относится к действию.</b> Ограничение купания, шумных мероприятий, доступа или строительства — разные вещи. Публикация о них не заменяет проверку актуального режима и его точной границы.</li></ol><p>На этом этапе цвета и граница прежней карты не пересчитаны. Реестр подготовлен для следующего пересмотра правил; числовые пороги 1 и 2 упоминания не объявляются научно подтверждёнными результатами медийного поиска.</p></div>
<h2>Реестр мест</h2><p>Включены и совпадения, и контекст, и случаи без подходящего подтверждения. Сектора на будущей карте не должны показывать количество статей.</p><div class="toolbar"><input id="search" type="search" placeholder="Найти место или проблему"><select id="scope"><option value="all">Все записи</option><option value="conflict">Негативные вопросы</option><option value="local">Практики и ценность</option><option value="verified">Есть прочитанный источник</option><option value="none">Нет прочитанного подходящего источника</option></select><span id="count"></span></div><div class="tablewrap"><table><thead><tr><th>Место и данные анкеты</th><th>Результат проверки и его пределы</th><th>Протокол поиска</th></tr></thead><tbody>ROWS</tbody></table></div>
<h2>Прочитанные источники, включённые в выводы</h2><p>Названия ниже сокращены для навигации. В реестре стоят прямые ссылки на публикации. Изложения выполнены своими словами.</p><div id="catalog">CATALOG</div><h2>Файлы для дальнейшей работы</h2><p><a href="Реестр_мест.csv">Таблица CSV</a> · <a href="Реестр_мест.json">Полные данные JSON</a> · <a href="Журнал_поиска.json">Журнал запросов</a> · <a href="Источники.json">Каталог источников</a></p><p class="muted">Реестр хранит исходные ответы для внутренней исследовательской проверки. Коды участников не являются новыми наблюдениями при повторении в нескольких строках.</p></main><script>
function filter(){const q=document.querySelector('#search').value.toLocaleLowerCase('ru');const scope=document.querySelector('#scope').value;let n=0;document.querySelectorAll('tbody tr').forEach(r=>{const d=r.dataset;const match=scope==='all'||scope==='conflict'&&d.conflict==='1'||scope==='local'&&d.local==='1'||scope==='verified'&&d.verified==='1'||scope==='none'&&d.verified==='0';r.hidden=!(match&&d.search.toLocaleLowerCase('ru').includes(q));if(!r.hidden)n++});document.querySelector('#count').textContent='Показано: '+n}document.querySelector('#search').addEventListener('input',filter);document.querySelector('#scope').addEventListener('change',filter);filter();
</script></html>'''
page=page.replace('STATS',stathtml).replace('ROWS',''.join(cards)).replace('CATALOG',catalog)
(O/'Проверка_СМИ.html').write_text(page,encoding='utf-8')
with zipfile.ZipFile(R/'outputs/Казань_проверка_СМИ.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in O.iterdir():
  if f.is_file():z.write(f,f.name)
