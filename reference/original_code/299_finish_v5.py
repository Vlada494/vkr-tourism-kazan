import json,csv,html,shutil,hashlib,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
O=R/'outputs/Переклассификация_Казань_пять_зон'
D=json.loads((O/'data.js').read_text(encoding='utf-8')[len('window.RECLASS_DATA='):-1])
objects=D['objects'];rows=[]
for kind,label in D['meta']['labels'].items():
 for mode in ['confirmed','mapped']:
  fs=[f['properties'] for f in D['hexes']['features'] if f['properties']['zone_status'][kind] in (['confirmed'] if mode=='confirmed' else ['confirmed','preliminary','preliminary_chain','repeated_signal'])]
  for metric in ['practice_recorded','tourist_and_practice_same_object']:
   ids=set();n=0
   for p in fs:
    qualifying={i for i in p['object_ids'] if objects[i]['use_n']>0 and (metric=='practice_recorded' or (objects[i]['classification']['A'] is True and objects[i]['classification']['B'] is True))}
    n+=bool(qualifying);ids.update(qualifying)
   others=[f['properties'] for f in D['hexes']['features'] if f['properties'] not in fs and any(f['properties']['zone_status'][k] in (['confirmed'] if mode=='confirmed' else ['confirmed','preliminary','preliminary_chain','repeated_signal']) for k in D['meta']['labels'] if k!=kind)]
   on=sum(any(objects[i]['use_n']>0 and (metric=='practice_recorded' or (objects[i]['classification']['A'] is True and objects[i]['classification']['B'] is True)) for i in p['object_ids']) for p in others)
   N=len(fs);otherN=len(others)
   rows.append(dict(type=label,status='Основной' if mode=='confirmed' else 'С предварительными',metric='Повседневное использование зафиксировано в корпусе' if metric=='practice_recorded' else 'Туристские блоки А и Б и повседневное использование одного объекта',n=n,N=N,M=0,share=n/N if N else None,other_n=on,other_N=otherN,other_M=0,difference_pp=(n/N-on/otherN)*100 if N and otherN else None,unique_objects=len(ids),object_ids=sorted(ids)))
with (O/'Совмещение_туристского_и_местного_использования.csv').open('w',encoding='utf-8-sig',newline='') as stream:
 writer=csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter=';');writer.writeheader();writer.writerows(rows)
headers=['Тип','Статус','Признак в корпусе','n / N; M','Другие типы n / N; M','Разница, п.п.','Уникальных объектов']
def frac(n,N):return f'{n} / {N} — '+(f'{100*n/N:.1f}%' if N else 'неизвестно')+'; M=0'
cells=[[r['type'],r['status'],r['metric'],frac(r['n'],r['N']),frac(r['other_n'],r['other_N']),'неизвестно' if r['difference_pp'] is None else f"{r['difference_pp']:.1f}",r['unique_objects']] for r in rows]
section='<h2>Совмещение туристского использования и местных практик</h2><p>Это дополнительные описательные показатели зарегистрированных упоминаний, а не новый критерий назначения зон. Повседневное использование: хотя бы один нынешний житель назвал объект в пригодном вопросе. Совмещение на одном объекте: одновременно выполнены туристские блоки А и Б и зафиксировано повседневное использование. Блок В неизвестен, поэтому это не подтверждение полного туристского влияния. Ноль означает отсутствие соответствующего упоминания в обработанном корпусе, а не отсутствие практик в действительности. M=0 относится только к проверке наличия записи; полнота охвата самих практик неизвестна. Сигнал большого ансамбля повторяется в его ячейках: число уникальных объектов приведено отдельно. Другие типы сравниваются в том же режиме, с исключением пересечений.</p><div class="scroll"><table><thead><tr>'+''.join('<th>'+html.escape(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in cells)+'</tbody></table></div><p><a href="Совмещение_туристского_и_местного_использования.csv">Таблица и ID объектов</a></p>'
report=O/'Анализ.html';s=report.read_text(encoding='utf-8')
if '<h2>Совмещение туристского использования' not in s:s=s.replace('<h2>Повторяющиеся потребности в ремоделировании</h2>',section+'<h2>Повторяющиеся потребности в ремоделировании</h2>')
s=s.replace('20.299999999999983','20,3').replace('5.399999999999999','5,4');report.write_text(s,encoding='utf-8')
check=O/'Проверка.json';p=json.loads(check.read_text(encoding='utf-8'));p.update(browser_map_loaded=True,browser_confirmed_filter_verified=True,browser_search_and_object_criteria_verified=True,browser_resource_readiness_verified=True,browser_links_and_signals_verified=True,browser_console_errors=[],practice_overlap_table=True);check.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(__file__,O/'Воспроизводимость/finish_v5.py')
old=R/'outputs/Казань_пять_зон_2026-12-10/Казань_пять_зон.html';assert hashlib.sha256(old.read_bytes()).hexdigest()==p['old_map_copy_sha256']
manifest={str(f.relative_to(O)):hashlib.sha256(f.read_bytes()).hexdigest() for f in O.rglob('*') if f.is_file() and f.name!='Контрольные_суммы.json'}
(O/'Контрольные_суммы.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
bundle=R/'outputs/Переклассификация_Казань_полный_комплект.zip'
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
 for f in O.rglob('*'):
  if f.is_file():z.write(f,Path(O.name)/f.relative_to(O))
with zipfile.ZipFile(bundle) as z:assert z.testzip() is None
print(json.dumps(dict(bundle=str(bundle),bytes=bundle.stat().st_size,practice_overlap=rows,boundary_cells=D['meta']['existing_cells']),ensure_ascii=False))
