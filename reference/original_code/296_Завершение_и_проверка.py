import json,csv,hashlib,zipfile,shutil,html,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'geo-lib'))
from shapely.geometry import shape
from shapely.ops import transform,unary_union
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];O=R/'outputs/Казань_практики_горожан';OLD=R/'outputs/Переклассификация_Казань_пять_зон';D=json.loads((O/'data.js').read_text(encoding='utf-8')[len('window.RESIDENT_ZONES='):-1]);fs=D['hexes']['features'];objs=D['objects']
assert len(fs)==len({f['properties']['hex_id']for f in fs})
assert sum(f['properties']['in_framework']for f in fs)==352
assert D['boundary']==json.loads((OLD/'Граница_туристского_каркаса.geojson').read_text(encoding='utf-8'))
for o in objs.values():
 v=o['resident_v6'];assert len(v['practice_actors'])==len(set(v['practice_actors']))==v['practice_n'];assert len(v['tension_actors'])==len(set(v['tension_actors']))==v['tension_n'];assert v['review_N']is None;assert abs(v['practice_share']-v['practice_n']/67)<1e-10
assert objs['baumana']['resident_v6']['tension_n']==40
assert len(objs['baumana']['resident_v6']['interference_actors'])==11
assert objs['kremlin']['resident_v6']['tension_n']==6
assert objs['water_riviera']['resident_v6']['review_n']==3
assert sum(o['types_v6']['local']for o in objs.values())==18
tm=Transformer.from_crs(4326,32639,always_xy=True).transform
for f in fs:
 p=f['properties'];assert not(p['local_priority']and p['zone_status']['potential']in ['confirmed','preliminary_chain'])
 for key in ['zone_parts','confirmed_parts','default_parts']:
  parts=p[key]
  if not parts:continue
  area=transform(tm,shape(f['geometry'])).area;gg=[transform(tm,shape(x['geometry']))for x in parts]
  assert abs(unary_union(gg).area-area)<.01
  assert all(abs(g.area-area/len(gg))<.01 for g in gg)
metrics=dict(food='Питание до 10 минут',wc='Открытый туалет до 10 минут',rest='Место отдыха до 10 минут',stop='Остановка до 10 минут',local='Выраженные практики горожан')
rows=[]
for kind,label in D['meta']['labels'].items():
 group=[f['properties']for f in fs if f['properties']['zone_status'][kind]=='confirmed'];ids={p['hex_id']for p in group}
 other=[f['properties']for f in fs if f['properties']['hex_id']not in ids and any(f['properties']['zone_status'][k]=='confirmed'for k in D['meta']['labels']if k!=kind)]
 unique={i for p in group for i in p['object_ids']if kind in ['influence','local','conflict']and objs[i]['types_v6'][kind]}
 for metric,mname in metrics.items():
  def get(p):return p['local_priority']if metric=='local'else p.get('service_availability',{}).get(metric)
  vals=[get(p)for p in group];ov=[get(p)for p in other];n=sum(v is True for v in vals);N=sum(v is not None for v in vals);M=len(vals)-N;on=sum(v is True for v in ov);oN=sum(v is not None for v in ov)
  rows.append(dict(zone=label,feature=mname,n=n,N=N,M=M,share=n/N if N else None,other_n=on,other_N=oN,other_M=len(ov)-oN,difference_pp=(n/N-on/oN)*100 if N and oN else None,unique_contributing_objects=len(unique)if kind in ['influence','local','conflict']else None,defining_feature=(metric=='local'and kind=='local')or(metric=='stop'and kind=='potential')))
with (O/'Сравнение_характеристик_зон.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows(rows)
def fr(n,N,M):return f'{n} из {N} — '+(f'{100*n/N:.1f}%'if N else'неизвестно')+f'; ещё {M} неизвестно'
section='<h2>Сопоставление зон по дополнительным признакам</h2><p>Только основные зоны. Сравнение — с другими выделенными основными зонами, исключая пересечения с рассматриваемой зоной. Доли описывают используемые реестры и модель сети; отсутствие записи не доказывает физического отсутствия сервиса. Разное покрытие требует осторожности; причинность не устанавливается. Признаки определения не выдаются за самостоятельные находки.</p><div class="scroll"><table><thead><tr>'+''.join('<th>'+s+'</th>'for s in ['Зона','Признак','Результат','Другие зоны','Разница, п.п.','Уникальные объекты-основания','Входит в определение'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>'for x in [r['zone'],r['feature'],fr(r['n'],r['N'],r['M']),fr(r['other_n'],r['other_N'],r['other_M']),'неизвестно'if r['difference_pp']is None else f"{r['difference_pp']:.1f}",r['unique_contributing_objects']if r['unique_contributing_objects']is not None else'пространственный признак','Да'if r['defining_feature']else'Нет'])+'</tr>'for r in rows)+'</tbody></table></div><p><a href="Сравнение_характеристик_зон.csv">Таблица сравнения</a></p>'
report=O/'Методика.html';s=report.read_text(encoding='utf-8')
if '<h2>Сопоставление зон по дополнительным признакам'not in s:s=s.replace('<h2>Чувствительность правил</h2>',section+'<h2>Чувствительность правил</h2>')
report.write_text(s,encoding='utf-8')
app=O/'app.js';app.write_text(app.read_text(encoding='utf-8').replace('ячеек с проверенными объектными данными','ячеек в расчётном наборе'),encoding='utf-8')
standalone=(O/'index.html').read_text(encoding='utf-8').replace('<link rel="stylesheet" href="vendor/leaflet.css">','<style>'+(O/'vendor/leaflet.css').read_text(encoding='utf-8')+'</style>').replace('<link rel="stylesheet" href="style.css">','<style>'+(O/'style.css').read_text(encoding='utf-8')+'</style>')
for name in ['vendor/leaflet.js','data.js','app.js']:standalone=standalone.replace('<script src="'+name+'"></script>','<script>'+(O/name).read_text(encoding='utf-8').replace('</script','<\\/script')+'</script>')
(O/'Казань_практики_горожан.html').write_text(standalone,encoding='utf-8')
check=json.loads((O/'Проверка.json').read_text(encoding='utf-8'));check.update(browser_search_baumana_verified=True,browser_lyadsky_verified=True,browser_modes_and_layers_verified=True,browser_console_errors=[],unique_respondents_verified=True,old_boundary_exact=True,equal_sector_area_and_union_verified=True,local_potential_priority_verified=True)
(O/'Проверка.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,O/'Завершение_и_проверка.py')
(O/'00_Как_читать.txt').write_text('Открыть Казань_практики_горожан.html либо index.html. Все правила и источники — Методика.html.\nГраница из 352 ячеек сохранена. Охра — выраженные повседневные практики по опросу; любимые качества не приписаны автоматически. Проектный режим охры: не усиливать туристский поток, сохранять существующее использование. Это не запрет посещения и не единогласная позиция жителей.\nЦветные сектора равны по площади и не являются процентами. Единичные сигналы — пунктиром. Числа в легенде зависят от режима цепочек: основных кандидатов потенциала 122, с короткими цепочками 140, со всеми предварительными цепочками 335. Ограничения: 57 основных водных ячеек и 9 предварительных сетевых сигналов.\nПроценты опроса — доли упоминаний среди участников, не распространённость помех среди пользователей места. Отзывы и интервью не сложены с анкетами.\nСценарии исполнялись в work: rezone_residents.py, publish_residents.py, finish_residents.py. Здесь сохранены их снимки с русскими именами. Для воспроизведения нужны исходные пути, указанные в коде, и Python shapely/numpy/pyproj в work/geo-lib. После повторной генерации данных приложение app.js сохраняется; публикация собирается отдельно. Исходные данные и прежняя карта не изменены.\n',encoding='utf-8')
manifest={str(f.relative_to(O)):hashlib.sha256(f.read_bytes()).hexdigest()for f in O.rglob('*')if f.is_file()and f.name!='Контрольные_суммы.json'}
(O/'Контрольные_суммы.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
archive=R/'outputs/Казань_практики_горожан_комплект.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED)as z:
 for f in O.rglob('*'):
  if f.is_file():z.write(f,Path(O.name)/f.relative_to(O))
with zipfile.ZipFile(archive)as z:assert z.testzip()is None
print(json.dumps(dict(checks='passed',cells=len(fs),archive=str(archive),bytes=archive.stat().st_size),ensure_ascii=False))
