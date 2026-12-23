from pathlib import Path
import json
c=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=Path(c['root']);p=r/'Исходники сборки/public_data.json';d=json.loads(p.read_text(encoding='utf-8'));D=json.loads((Path(c['export'])/'05_Редактируемые_материалы/sources/diagnosis_20261210.js').read_text(encoding='utf-8-sig').split('=',1)[1].rstrip(';\n'))
import sys;sys.path.insert(0,c['runtime'])
from shapely.geometry import shape
from shapely.ops import transform
from pyproj import Transformer
tr=Transformer.from_crs(4326,32639,always_xy=True).transform
for i in ['kremlin','blacklake','baumana','uritsky','chasha','allreligions']:
 g=transform(tr,shape(D['objects'][i]['geometry'])).representative_point();d['objects'][i]['labelpoint']=[g.x,-g.y]
p.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')

from pathlib import Path
import json
c=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=Path(c['root']);p=r/'Исходники сборки/public_data.json';d=json.loads(p.read_text(encoding='utf-8'));cross=json.loads((r/'Исходники сборки/Приватные данные/Таблица_соответствий_свидетельств.json').read_text(encoding='utf-8'));lookup={x['public_id']:x for x in cross};terms=[('сложно ходить','затруднение прохода'),('тяжело передвигаться','затруднение прохода'),('не протолкнуться','затруднение прохода'),('очеред','очередь'),('гряз','загрязнение'),('шум','шум'),('громк','громкий звук'),('духот','духота'),('хлорк','запах хлора')]
for i,o in d['objects'].items():
 for e in o['evidence']:
  raw=lookup[e['id']].get('original',{});source=raw.get('source')
  if raw.get('mechanism'):
   if source=='survey':e.update(group='Ответы жителей',source='Анкета',date='Выгрузка 08.12.2026; дата события не установлена',kind='interference',text='Обезличенный пересказ разметки: '+raw['mechanism']+'. Точное время и место события требуют проверки.')
   e['strict_basis']=bool(o['types']['conflict'])
  elif raw.get('kind') in ['interference','visitor_interference']:
   hits=sorted(set(label for term,label in terms if term in raw.get('quote','').lower()));e['strict_basis']=bool(hits)
   e['keywords']='Группа помех'+(': '+', '.join(hits) if hits else '')
   e['text']='Обезличенный пересказ: '+(', '.join(hits)+'. Есть конкретное последствие в исходном тексте.' if hits else 'ответ отнесён к исходной группе помех. Конкретное последствие по строгому словарю не установлено, само по себе это не основание строгой зоны.')
  elif raw.get('kind')=='burden':e['strict_basis']=False;e['text']='Пересказ кода: восприятие избытка людей. Само по себе не назначает зону помех в уточнённой редакции.'
p.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')

from pathlib import Path
import json
c=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=Path(c['root']);p=r/'Исходники сборки/public_data.json';d=json.loads(p.read_text(encoding='utf-8'));L=json.loads((Path(c['export'])/'05_Редактируемые_материалы/sources/residents_20261208.json').read_text(encoding='utf-8-sig'));cp=r/'Исходники сборки/Приватные данные/Таблица_соответствий_свидетельств.json';cross=json.loads(cp.read_text(encoding='utf-8'));o=d['objects']['blacklake'];extra=[]
for row in L['calm_answers']:
 if 'blacklake' not in row.get('mapped_places',[]):continue
 direct='blacklake' in row.get('direct_places',[])
 if row['group']!='Нынешние' and not direct:continue
 eid='КО-'+str(len(extra)+1).zfill(3);extra.append(row)
 o['evidence'].append(dict(id=eid,group='Ответы жителей',kind='calm_context',keywords='Спокойствие / уют: '+('прямая привязка'if direct else'контекст списка'),source='Анкета; группа: '+row['group'],date='Выгрузка 08.12.2026',text='Обезличенный пересказ разметки: '+('качества «спокойно / уютно» относятся к отдельно названному парку. Группа: бывшие жители.'if direct else'в списке мест назван парк, а качества ответа включают спокойствие. Без прямой связи качества с каждым местом списка. Не самостоятельное подтверждение качества всего парка.')))
 cross.append(dict(public_id=eid,place_id='blacklake',original=row))
current=sum(row['group']=='Нынешние'for row in extra);direct=sum('blacklake'in row.get('direct_places',[])for row in extra)
o['special']=f'14 нынешних жителей называют использование парка. Спокойствие: {current} ответов нынешних жителей в контексте списка; {direct} прямая привязка в ответе бывшего жителя. СМИ 19.09.2022: замечания к активной событийной программе. Туристская причина не установлена.'
p.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8');cp.write_text(json.dumps(cross,ensure_ascii=False,indent=2),encoding='utf-8');(r/'Проверка/Чёрное_озеро_тихий_отдых_ПРИВАТНО.json').write_text(json.dumps(dict(current_context=current,direct_former=direct,records=extra,media_date='19.09.2022',tourism_cause_proven=False),ensure_ascii=False,indent=2),encoding='utf-8')
