import json,pathlib,collections,csv,hashlib,re,statistics,itertools
R=pathlib.Path.cwd();O=R/'outputs/Сравнительный_анализ_каркаса_2026-12-10';O.mkdir(exist_ok=True)
SRC=pathlib.Path(r'C:\Users\Vlada\Documents\Codex\2026-12-08\new-chat\outputs\Казань_зоны_после_проверки/data.js')
D=json.loads(SRC.read_text(encoding='utf-8').split('=',1)[1].rstrip(';\n'))
F={f['properties']['hex_id']:f for f in D['hexes']['features']};P={h:f['properties']for h,f in F.items()}
Z={'influence':'Туристское использование','local':'Значимые места горожан','conflict':'Конфликты и помехи','potential':'Потенциал','restriction':'Ограничения'}
S={'food':'Питание','wc':'Открытый туалет','rest':'Место отдыха','stop':'Остановка'}
def dump(name,a): (O/name).write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf-8')
def writecsv(name,rows,keys=None):
 rows=list(rows);keys=keys or list(rows[0])
 with (O/name).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
  for row in rows:w.writerow({k:json.dumps(row.get(k),ensure_ascii=False)if isinstance(row.get(k),(dict,list))else row.get(k)for k in keys})
def status(hs):
 a={P[h]['in_framework']for h in hs if h in P}
 return 'mixed'if len(a)>1 else'inside'if a=={True}else'outside'if a=={False}else'unmapped'
def services(ps):
 return {k:dict(yes=sum(p.get('service_availability',{}).get(k)is True for p in ps),no=sum(p.get('service_availability',{}).get(k)is False for p in ps),unknown=sum(p.get('service_availability',{}).get(k)is None for p in ps))for k in S}
def groupstats(ps):
 return dict(n=len(ps),zone_cells={z:sum(z in p['zone_types']for p in ps)for z in Z},services=services(ps),
    both_tourist_local=sum({'influence','local'}<=set(p['zone_types'])for p in ps),both_tourist_local_conflict=sum({'influence','local','conflict'}<=set(p['zone_types'])for p in ps),
    all_four_services=sum(all(p.get('service_availability',{}).get(k)is True for k in S)for p in ps),
    missing_entry=sum(p.get('entry_confirmed')is None for p in ps),missing_hours=sum(p.get('opening_hours_confirmed')is None for p in ps),missing_compatibility=sum(p.get('local_compatibility')is None for p in ps),
    source_ids=[p['hex_id']for p in ps])
groups={'inside':groupstats([p for p in P.values()if p['in_framework']]),'outside':groupstats([p for p in P.values()if not p['in_framework']])}
groups['outside_potential']=groupstats([p for p in P.values()if not p['in_framework']and'potential'in p['zone_types']])
groups['outside_resource_15']=groupstats([p for p in P.values()if not p['in_framework']and any(D['resources'][r]['frame_min']is not None and D['resources'][r]['frame_min']<=15 for r in p.get('resource_ids',[]))])
groups['inside_connector']=groupstats([p for p in P.values()if p['in_framework']and p.get('connector_role')is True])
zone_rows=[dict(indicator=label,inside_n=groups['inside']['zone_cells'][z],inside_N=352,outside_n=groups['outside']['zone_cells'][z],outside_N=573)for z,label in Z.items()]
service_rows=[]
for k,label in S.items():
 row={'indicator':label}
 for side in ['inside','outside']:
  v=groups[side]['services'][k];N=v['yes']+v['no'];row.update({side+'_yes':v['yes'],side+'_no':v['no'],side+'_unknown':v['unknown'],side+'_known_N':N,side+'_known_percent':round(100*v['yes']/N,1)if N else None})
 row['difference_known_pp']=round(row['inside_known_percent']-row['outside_known_percent'],1);service_rows.append(row)
# Merge only seven evident synonyms with identical geometry; never merge different functions merely because their geometry coincides.
ALIASES={'KZN_OFF_0d455f7e5ffd':'oldbeliever','KZN_OFF_1438b06e7c93':'opera','KZN_OFF_1bf81adec018':'circus','KZN_OFF_246ed889b4cf':'tukay_museum','KZN_OFF_37451f5c0cf0':'paraskeva','KZN_OFF_4e7a1b0cb279':'sandetsky','KZN_OFF_641b987b9feb':'chakchak'}
for a,b in ALIASES.items():assert D['objects'][a]['geometry']==D['objects'][b]['geometry']
buckets=collections.defaultdict(list)
for pid,o in D['objects'].items():buckets[ALIASES.get(pid,pid)].append(o)
objects={}
for pid,os in buckets.items():
 root=D['objects'][pid];hs=sorted({h for o in os for h in o.get('hexes',[])if h in P});r={}
 for key in ['practice_actors','value_actors','protect_actors','burden_actors','interference_actors','review_conflict_ids']:
  r[key]=sorted({a for o in os for a in o['resident_v6'].get(key,[])})
 for key in ['evidence','interviews','new_conflicts']:
  vals={json.dumps(v,ensure_ascii=False,sort_keys=True):v for o in os for v in o['resident_v6'].get(key,[])};r[key]=list(vals.values())
 z={z:any(o['types_v6'].get(z,False)for o in os)for z in ['influence','local','conflict']}
 ps=[P[h]for h in hs];a=dict(id=pid,name=root['name'],source_ids=[o['id']for o in os],cohort=status(hs),hex_ids=hs,types=z,practice_n=len(r['practice_actors']),practice_actors=r['practice_actors'],burden_n=len(r['burden_actors']),burden_actors=r['burden_actors'],interference_n=len(r['interference_actors']),services=services(ps),
    all_context_cells_food_and_rest=bool(ps)and all(p.get('service_availability',{}).get('food')is True and p.get('service_availability',{}).get('rest')is True for p in ps),
    precision=root.get('precision'),geometry_source=root.get('geometry_source'),source_urls=sorted({c.get('url')for c in r['new_conflicts']if c.get('url')}),
    mechanisms=sorted({c.get('mechanism')for c in r['new_conflicts']if c.get('mechanism')}),evidence=r)
 objects[pid]=a
object_cohorts={}
for side in ['inside','outside','mixed','unmapped']:
 os=[o for o in objects.values()if o['cohort']==side]
 object_cohorts[side]=dict(n=len(os),tourist=sum(o['types']['influence']for o in os),local=sum(o['types']['local']for o in os),conflict=sum(o['types']['conflict']for o in os),tourist_local=sum(o['types']['influence']and o['types']['local']for o in os),tourist_local_conflict=sum(all(o['types'][z]for z in ['influence','local','conflict'])for o in os),ids=[o['id']for o in os])
inside_local=[o for o in objects.values()if o['cohort']=='inside'and o['types']['local']and o['types']['influence']]
inside_lc=[o for o in inside_local if o['types']['conflict']]
conflicts=[o for o in objects.values()if o['types']['conflict']]
tourburden=[o for o in conflicts if o['burden_n']>0]
fullyserved=[o for o in inside_lc if o['all_context_cells_food_and_rest']]
conflict_context=sorted({h for o in inside_lc for h in o['hex_ids']})
# A flag in one hexagon is not evidence that every object there is itself conflicted.
eco=[]
for pid,o in objects.items():
 if not o['types']['conflict']:
  hs=[h for h in o['hex_ids']if'conflict'in P[h]['zone_types']]
  if hs:eco.append(dict(id=pid,name=o['name'],hex_ids=hs,source_conflict_objects=sorted({D['objects'][i]['name']for h in hs for i in P[h].get('conflict_object_ids',[])})))
ridhex=collections.defaultdict(list)
for hid,p in P.items():
 for rid in p.get('resource_ids',[]):ridhex[rid].append(hid)
resources={}
for rid,r in D['resources'].items():
 text=((r.get('name')or'')+' '+(r.get('address')or'')).lower();flags=[]
 if re.search(r'утрачен|снес[её]н|воссоздан|место захоронения неизвестно',text):flags.append('В исходной записи есть указание на утрату, воссоздание или неопределённое место; статус требует проверки')
 if (r.get('name')or'').strip()=='Объект реестра':flags.append('Не установлено название объекта')
 addr=(r.get('address')or'').lower().replace('ё','е')
 if 'кладбищ'in addr and 'ново'in addr:ag='Ново-Татарское кладбище'
 elif 'кладбищ'in addr and 'арск'in addr:ag='Арское кладбище'
 elif addr:
  ag=re.sub(r'республика\s*татарстан|репсублика\s*татарстан|казань|г\.|ул\.|улица|д\.', ' ',addr);ag=re.sub(r'[^а-яa-z0-9/]+',' ',ag).strip()
 else:ag=rid
 a=dict(r,hex_ids=ridhex[rid],quality_flags=flags,not_flagged=not flags,address_group=ag);resources[rid]=a
def resstats(rs):
 vals=[r['frame_min']for r in rs if r['frame_min']is not None]
 return dict(n=len(rs),known_n=len(vals),unknown_n=len(rs)-len(vals),within_10=sum(t<=10 for t in vals),within_15=sum(t<=15 for t in vals),within_20=sum(t<=20 for t in vals),within_30=sum(t<=30 for t in vals),over_30=sum(t>30 for t in vals),median_min=round(statistics.median(vals),2)if vals else None,
   near_15_by_type=dict(collections.Counter(r['type']for r in rs if r['frame_min']is not None and r['frame_min']<=15)),ids=[r['id']for r in rs])
rawres=resstats(list(resources.values()));filtered=resstats([r for r in resources.values()if r['not_flagged']])
clean_near_ids={rid for rid,r in resources.items()if r['not_flagged']and r['frame_min']is not None and r['frame_min']<=15}
groups['outside_resource_15_without_flags']=groupstats([p for p in P.values()if not p['in_framework']and any(rid in clean_near_ids for rid in p.get('resource_ids',[]))])
resource_types={t:resstats([r for r in resources.values()if r['type']==t])for t in ['okn','forming','culture']}
ags=collections.defaultdict(list)
for r in resources.values():
 if r['not_flagged']:ags[r['address_group']].append(r)
address_groups=[dict(id=k,record_ids=[r['id']for r in rs],n=len(rs),within15=any(r['frame_min']is not None and r['frame_min']<=15 for r in rs),heritage_only=all(r['type']in ['okn','forming']for r in rs))for k,rs in ags.items()]
chains=[f['properties']for f in D['chains']['features']];short=[c for c in chains if c['walk_min']<=15];long=[c for c in chains if c['walk_min']>15]
wc_unknown=[p for p in P.values()if p.get('service_availability',{}).get('wc')is None]
wc_known_unknown_access=[p for p in wc_unknown if p.get('wc_access_unknown_nearby')is True]
conditions=dict(inside_local_n=len(inside_local),inside_local_conflict_n=len(inside_lc),inside_local_no_conflict_n=len(inside_local)-len(inside_lc),inside_local_conflict_all_food_rest_n=len(fullyserved),inside_local_conflict_all_food_rest_ids=[o['id']for o in fullyserved],inside_local_conflict_ids=[o['id']for o in inside_lc],inside_local_no_conflict_ids=[o['id']for o in inside_local if not o['types']['conflict']],
 conflict_place_n=len(conflicts),conflict_place_with_tourist_burden_n=len(tourburden),conflict_place_without_tourist_burden_n=len(conflicts)-len(tourburden),conflict_ids=[o['id']for o in conflicts],conflict_with_burden_ids=[o['id']for o in tourburden],
 wc_total_yes=sum(p.get('service_availability',{}).get('wc')is True for p in P.values()),wc_total_no=sum(p.get('service_availability',{}).get('wc')is False for p in P.values()),wc_total_unknown=len(wc_unknown),wc_unknown_access_nearby=len(wc_known_unknown_access),
 ecological_error_candidate_objects=len(eco),short_chain_n=len(short),long_chain_n=len(long))
conditions['tourist_burden_ranking']=[dict(id=o['id'],name=o['name'],respondent_n=o['burden_n'])for o in sorted(tourburden,key=lambda x:(-x['burden_n'],x['name']))]
conditions['tourist_burden_places_two_or_more']=sum(o['burden_n']>=2 for o in conflicts)
conditions['practice_threshold_control']=[dict(min_practice_n=n,places=sum(o['practice_n']>=n for o in inside_local),conflict_places=sum(o['practice_n']>=n for o in inside_lc),conflict_places_all_food_rest=sum(o['practice_n']>=n for o in fullyserved))for n in [1,2,3,5]]
quality=dict(raw_object_records=len(D['objects']),object_records_after_seven_alias_merges=len(objects),aliases=ALIASES,
   summary_fields_recomputed=True,old_summary_excluded=True,old_sensitivity_excluded=True,
   resource_quality_flagged_n=sum(bool(r['quality_flags'])for r in resources.values()),resource_status_flagged_n=sum(any('утрат'in s for s in r['quality_flags'])for r in resources.values()),unnamed_resource_n=sum(r['name']=='Объект реестра'for r in resources.values()),
   assumptions=['352 исходные ячейки каркаса; 573 внешние ячейки выборки, не вся внешняя территория Казани.', 'Когорта места определена по его исходным привязанным ячейкам: полностью внутри, полностью снаружи, смешанная, без привязки.', 'Объединены семь очевидных синонимов с одинаковой геометрией. Разные функции одного комплекса не слиты автоматически; статистическая независимость карточек не предполагается.', 'Гексагоны пространственно связаны; проценты — описательные показатели базы, без тестов значимости и причинных выводов.', 'Сервис true означает найденный по модели открытый сервис в принятом охвате; false — не найден в реестре/сети; null — неизвестно. Время от входов и безбарьерность не подтверждены.', 'Внешние ресурсы в исходном отборе исключали пересекающие геометрическую границу каркаса; внутренние и внешние каталоги сформированы по разным правилам.', 'Существование объекта и общедоступность не следуют из отсутствия явного флага качества.', 'Порог 10–15 минут авторский. Цепочки — связи между представительными узлами компонентов, не готовые экскурсионные маршруты.'])
caseids=['gorky','gorkomet','library','uram','baumana','blacklake','profsoyuznaya','moscow_market','lyadsky','german_switzerland','yuzhny','kirov_dam','modelnaya','L1_f99df9184671']
cases={pid:objects[pid]for pid in caseids}
resourcecaseids=['okn:3','okn:70','okn:71','okn:74','okn:76','okn:380','culture:5','culture:89','okn:416']
resourcecases={rid:resources[rid]for rid in resourcecaseids}
result=dict(meta=dict(date='2026-12-10',source=str(SRC),sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),claim_scope='Подтверждённые описательные сочетания и расчётные результаты в существующей базе; не причинные закономерности и не репрезентативные оценки всей Казани.'),groups=groups,zone_comparison=zone_rows,service_comparison=service_rows,object_cohorts=object_cohorts,conditions=conditions,resources_raw=rawres,resources_without_explicit_flags=filtered,resource_types=resource_types,address_group_n=len(address_groups),address_group_near15_n=sum(g['within15']for g in address_groups),chains=chains,quality=quality)
dump('Расчёты_сравнения.json',result);dump('Места_и_свидетельства.json',objects);dump('Внешние_ресурсы_с_проверкой_качества.json',resources);dump('Адресные_группы_ресурсов.json',address_groups);dump('Проверка_переноса_конфликта_ячейки_на_объект.json',eco);dump('Разобранные_примеры.json',dict(places=cases,resources=resourcecases,media_sources=D['media_sources']))
writecsv('Сравнение_слоёв.csv',zone_rows);writecsv('Сравнение_сервисов.csv',service_rows)
writecsv('Места_внутри_снаружи.csv',[{k:o[k]for k in ['id','name','cohort','source_ids','hex_ids','types','practice_n','burden_n','interference_n','all_context_cells_food_and_rest','mechanisms','precision']}for o in objects.values()])
writecsv('Внешние_ресурсы.csv',[{k:r[k]for k in ['id','type','name','address','frame_min','hex_ids','address_group','quality_flags']}for r in resources.values()])
writecsv('Связи_между_компонентами.csv',[dict(id=c['id'],names=c['names'],walk_min=c['walk_min'],within15=c['walk_min']<=15,length_m=c['length_m'])for c in chains])
dump('Цепочки_исходная_геометрия.geojson',D['chains'])
print(json.dumps(dict(groups={k:{'n':v['n'],'zones':v['zone_cells'],'services':v['services']}for k,v in groups.items()},cohorts={k:{kk:vv for kk,vv in v.items()if kk!='ids'}for k,v in object_cohorts.items()},conditions=conditions,resources_raw={k:v for k,v in rawres.items()if k!='ids'},filtered={k:v for k,v in filtered.items()if k!='ids'},address_groups=len(address_groups),near_address_groups=sum(g['within15']for g in address_groups),quality={k:v for k,v in quality.items()if k not in ['aliases','assumptions']}),ensure_ascii=False,indent=2))
