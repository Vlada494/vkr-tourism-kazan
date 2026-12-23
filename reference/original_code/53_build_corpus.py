"""Reproducible assembly of the curated Kazan corpus; Python standard library only.

Prepared records come from prepare_candidates.py. Editorial decisions are explicit
JSON files, not inferred from sentiment, text length, author names or an AI score.
"""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, gzip, hashlib, html, json, re, shutil, sys, unicodedata

VERSION='nir3-kazan-tourist-2026-10-29-v1'
STATUSES={'included':'Включён','excluded':'Исключён','reserve':'Резерв','duplicate':'Дубль'}

def digest(v): return hashlib.sha256(v if isinstance(v,bytes) else v.encode('utf-8')).hexdigest()
def normal(v): return re.sub(r'\s+',' ',unicodedata.normalize('NFC',v)).strip()
def read_json(path):
    p=Path(path)
    return json.loads(gzip.decompress(p.read_bytes()).decode('utf-8') if p.suffix=='.gz' else p.read_text(encoding='utf-8'))
def write_json(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def write_gzip_json(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(gzip.compress(json.dumps(value,ensure_ascii=False).encode('utf-8'),mtime=0))
def words(v): return re.findall(r'[\w]+',v,flags=re.UNICODE)
def shingles(v,n):
    tokens=re.findall(r'[а-яёa-z0-9]+',v.casefold())
    return {' '.join(tokens[i:i+n]) for i in range(max(0,len(tokens)-n+1))}

def decision_registry(rows,folder,progress):
    byid={r['id']:r for r in rows}; decisions={}; notes=defaultdict(list)
    reviewed=set(progress['detailed_review_ids'])
    for file in sorted(folder.glob('detail_decisions_*.json')):
        content=read_json(file)
        items=[(rid,{'status':'included','code':'context_review_accept','reason':'При расширенной проверке сохранён собственный опыт поездки или посещения городского объекта.'}) for rid in content.get('include',[])]
        for key,status in [('exclude','excluded'),('reserve','reserve'),('duplicates','duplicate')]:
            items.extend((rid,{'status':status,**d}) for rid,d in content.get(key,{}).items())
        for rid,d in items:
            if rid in decisions: raise ValueError('Conflicting editorial decisions: '+rid)
            if rid not in byid:raise ValueError('Unknown record '+rid)
            decisions[rid]={**d,'decision_file':file.name}
        for rid,n in content.get('notes',{}).items():notes[rid].append(n)
    if reviewed!=set(decisions):raise ValueError('Detailed review coverage mismatch '+str(reviewed^set(decisions)))
    for r in rows:
        rid=r['id']
        if rid not in decisions:
            decisions[rid]={'status':'included','code':'context_card_accept','reason':'По индивидуальной контекстной карточке и правилам полного текста сохранён опыт посещения Казани или городского объекта; оснований исключения по принятому протоколу не выделено.','decision_file':None}
        decisions[rid]['review_method']='Расширенный контекст или полный текст' if rid in reviewed else 'Индивидуальная контекстная карточка и правила полного текста'
        decisions[rid]['notes']=notes[rid]
    groups=read_json(folder/'duplicate_decisions.json')
    for group in groups:
        rid=group['duplicate_id'];canonical=group['canonical_id']
        if decisions[canonical]['status']!='included':raise ValueError('Canonical is not included '+canonical)
        if decisions[rid]['status'] not in ('included','duplicate'):raise ValueError('Duplicate conflicts with content decision '+rid)
        decisions[rid].update(status='duplicate',code=group['kind'],reason=group['reason'],canonical_id=canonical)
        metrics={}
        for n in (3,6):
            a=shingles(byid[rid]['clean_text'],n);b=shingles(byid[canonical]['clean_text'],n)
            inter=len(a&b)
            metrics[f'{n}_word_shingles']={'jaccard':round(inter/len(a|b),6) if a|b else 0,'shorter_containment':round(inter/min(len(a),len(b)),6) if a and b else 0}
        group['metrics']=metrics
        group['sources']=[{k:byid[i].get(k) for k in ('id','site','url','title','author','publication_date')} for i in (canonical,rid)]
    return decisions,groups

def metadata(r,d,aliases,html_hash):
    record={k:r.get(k) for k in ('id','site','url','canonical_url','title','author','rating','material_type','publication_date','publication_date_raw','visit_date','visit_date_raw','visit_season','geography_raw','text_scope','text_segments_n','author_captions_n','fetched_at_utc','extracted_at_utc','fetch_method','html_capture','collection_version','is_new_collection','source_list_url','review_id')}
    record.update(corpus_version=VERSION,text_file=f"texts/{r['site']}/{r['id']}.txt",source_html_file='audit/source_snapshot/'+r['html_file'].replace('\\','/'),raw_text_sha256=r['text_sha256'],source_html_gzip_sha256=html_hash,clean_text_sha256=r['clean_sha256'],normalized_clean_sha256=r['normalized_clean_sha256'],characters=len(r['clean_text']),words=len(words(r['clean_text'])),selection=d,alternate_sources=aliases,author_residence_verification='Не проверялась независимо; принимается только явно описанный в тексте контекст.',visit_context_examples=r['visit_evidence'],geography_review_note='Главный предмет — Казань или городской объект. Упоминания других городов, загородных экскурсий и истории экспонатов нельзя автоматически геокодировать как Казань.',other_place_mentions=r.get('outside_mentions',[]),cleaning_actions=['Восстановлены абзацы, нормализованы Unicode и пробелы']+r['cleaning_actions'])
    return record

def report_html(summary,rows,decisions,groups):
    data=[{'id':r['id'],'site':r['site'],'title':r['title'],'author':r.get('author'),'url':r['url'],'publication_date':r.get('publication_date'),'text':r['clean_text'],'chars':r['clean_chars'],**decisions[r['id']]} for r in rows]
    payload=json.dumps(data,ensure_ascii=False).replace('<','\\u003c')
    site_rows=''.join('<tr><td>'+s+'</td>'+''.join('<td>'+str(summary['by_site'][s].get(k,0))+'</td>' for k in ('candidates','included','excluded','reserve','duplicate'))+'</tr>' for s in ('irecommend','otzovik','tourister'))
    dup_rows=''.join('<li>'+html.escape(g['reason'])+'<br>'+''.join('<a href="'+html.escape(s['url'],quote=True)+'" target="_blank" rel="noreferrer">'+html.escape(s['site']+' · '+s['id'])+'</a> ' for s in g['sources'])+'</li>' for g in groups)
    text='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Итоговый туристский корпус · Казань</title>
<style>body{font:16px/1.55 system-ui,sans-serif;background:#f4f6f8;color:#17242d;margin:0}main{max-width:1120px;margin:auto;padding:28px}h1{font-size:30px;line-height:1.2}h2{font-size:23px}.kpis{display:flex;gap:12px;flex-wrap:wrap}.kpi,article,section{background:white;border:1px solid #dce2e6;border-radius:10px;padding:18px;margin-bottom:16px}.kpi{flex:1;min-width:130px}.num{display:block;font-size:30px;font-weight:700}.muted{color:#52636e}a{color:#115e8b}table{border-collapse:collapse;width:100%;overflow:auto;display:block}td,th{padding:9px 14px;border-bottom:1px solid #dce2e6;text-align:left}select,input,button{font:inherit;padding:9px;border:1px solid #b6c4cc;border-radius:5px}input{flex:1;min-width:200px}.filters{display:flex;gap:10px;flex-wrap:wrap;margin:15px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:16px/1.65 Georgia,serif;max-width:100%}small{font-size:13px}.tag{background:#e9f0f4;padding:3px 8px;border-radius:4px}details{margin-top:12px}summary{cursor:pointer}#pager{display:flex;align-items:center;gap:12px;margin:16px 0}li{margin:14px 0}.warn{border-left:4px solid #a66d20;padding-left:14px}@media(max-width:650px){main{padding:14px}h1{font-size:24px}.kpi{min-width:110px}}</style>
<main><div class="muted">НИР-3 · Казань · 29 октября 2026</div><h1>Итоговый корпус туристских отзывов</h1><p>Отбор из 617 кандидатов новой коллекции. Единица корпуса — публикация; она не равна отдельному туристу или поездке.</p>
<div class="kpis"><div class="kpi"><span class="num">@INCLUDED@</span>в основном корпусе</div><div class="kpi"><span class="num">@EXCLUDED@</span>исключены по содержанию</div><div class="kpi"><span class="num">@RESERVE@</span>сохранены в резерве</div><div class="kpi"><span class="num">@DUPLICATE@</span>повторные версии</div></div>
<section><h2>Состав</h2><table><tr><th>Источник</th><th>Кандидаты</th><th>Включены</th><th>Исключены</th><th>Резерв</th><th>Дубли</th></tr>@SITE_ROWS@</table><p>Объём очищенного основного корпуса: @CHARS@ знаков; @WORDS@ слов по простому разделению на буквенно-цифровые последовательности.</p><p>В основной корпус вошли описания состоявшихся поездок и собственных посещений Казани или её городских объектов. Служебная цель поездки допускается, если отдельно описаны прогулки и туристский досуг. Отрицательные оценки, краткость и опечатки сами по себе не служат причиной исключения.</p></section>
<section><h2>Как проверялся корпус</h2><p>Все 617 полных текстов обработаны правилами; индивидуально просмотрены контекстные карточки всех кандидатов. Для @DETAIL@ неоднозначных материалов дополнительно изучены расширенные фрагменты или полный текст. Отдельно сопоставлены совпадающие и похожие публикации. Это не сплошное ручное чтение всех полных текстов и не независимая проверка личности автора.</p><p>Отделены повседневные оценки жителей, справочные и исторические материалы без выделенного личного посещения, а также тексты преимущественно об отдельных загородных направлениях. Неоднозначные, но полезные наблюдения сохранены в резерве. Прежняя жизнь в Казани не исключает конкретную последующую поездку.</p><p>Удалены служебные элементы, повторные технические подписи к изображениям и проверенные блоки ссылок на другие публикации; восстановлены абзацы и нормализованы пробелы. Авторская орфография, оценки, исторические справки и содержательные подписи сохранены. Исходные тексты и HTML доступны в аудиторском снимке.</p><p class="warn">Туристский характер определяется по текстовому контексту. Где место проживания автора не указано, оно остаётся неустановленным. Упоминания иных городов, загородных экскурсий и географии музейных экспонатов требуют проверки при пространственном кодировании. Корпус предназначен для анализа опубликованного опыта посещения; это не репрезентативная выборка всех туристов.</p></section>
<section><details><summary><strong>Четыре группы дублей и выбранные версии</strong></summary><ul>@DUP_ROWS@</ul></details><p>Точный поиск использует нормализацию регистра и пробелов. Для похожих версий сравнивались сочетания из трёх и шести слов, затем контекст, редкие формулировки, даты и маршрут. Похожие названия объектов и одинаковый автор без совпадающего текста не являются достаточным основанием удаления.</p></section>
<section><h2>Реестр всех 617 решений</h2><p>По умолчанию показан основной корпус. Можно выбрать резерв, исключённые материалы и повторные версии, увидеть причину решения и прочитать очищенный текст.</p><div class="filters"><input id="q" placeholder="Поиск по названию, автору, тексту и причине" aria-label="Поиск"><select id="status" aria-label="Статус"><option value="included">Основной корпус</option><option value="reserve">Резерв</option><option value="excluded">Исключённые</option><option value="duplicate">Дубли</option><option value="all">Все кандидаты</option></select><select id="site" aria-label="Источник"><option value="all">Все сайты</option><option>irecommend</option><option>otzovik</option><option>tourister</option></select></div><div id="count" class="muted" aria-live="polite"></div></section><div id="items"></div><div id="pager"><button id="prev">← Назад</button><span id="page"></span><button id="next">Далее →</button></div>
<section><h2>Файлы корпуса</h2><p><code>corpus.jsonl</code> содержит только основной корпус, одна публикация на строку. <code>texts/</code> — те же тексты по сайтам. <code>registry.json</code> — метаданные. В <code>audit/selection_log.json</code> записаны все 617 решений, в <code>audit/reserve.jsonl</code> — резерв, в <code>audit/duplicate_groups.json</code> — связи версий. <code>README_корпус.txt</code> описывает метод и воспроизведение. Исходная коллекция 1067 публикаций сохранена отдельно и не изменена.</p></section></main>
<script id="data" type="application/json">@DATA@</script><script>
const rows=JSON.parse(document.getElementById('data').textContent);let page=0,filtered=[];const limit=25;const labels={included:'Основной корпус',excluded:'Исключён',reserve:'Резерв',duplicate:'Дубль'};const el=id=>document.getElementById(id);const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function render(){const q=el('q').value.toLocaleLowerCase('ru'),st=el('status').value,site=el('site').value;filtered=rows.filter(r=>(st==='all'||r.status===st)&&(site==='all'||r.site===site)&&(!q||[r.id,r.title,r.author,r.text,r.reason,...r.notes].join(' ').toLocaleLowerCase('ru').includes(q)));const pages=Math.max(1,Math.ceil(filtered.length/limit));page=Math.min(page,pages-1);el('count').textContent=`Найдено: ${filtered.length}`;el('items').innerHTML=filtered.slice(page*limit,(page+1)*limit).map(r=>`<article><small class="tag">${esc(labels[r.status])} · ${esc(r.site)} · ${r.id}</small><h2>${esc(r.title)}</h2><p class="muted">${esc(r.author||'Автор не извлечён')} · публикация: ${esc(r.publication_date||'не указана')} · ${r.chars.toLocaleString('ru-RU')} знаков</p><p>${esc(r.reason)}</p>${r.notes.length?'<p>'+r.notes.map(esc).join('<br>')+'</p>':''}${r.canonical_id?'<p>Сохранённая версия: '+esc(r.canonical_id)+'</p>':''}<a href="${esc(r.url)}" target="_blank" rel="noreferrer">Открыть источник</a><details><summary>Прочитать текст</summary><pre>${esc(r.text)}</pre></details></article>`).join('');el('page').textContent=`${page+1} / ${pages}`;el('prev').disabled=page===0;el('next').disabled=page>=pages-1;}
['q','status','site'].forEach(id=>el(id).addEventListener(id==='q'?'input':'change',()=>{page=0;render()}));el('prev').onclick=()=>{page--;render();el('items').scrollIntoView()};el('next').onclick=()=>{page++;render();el('items').scrollIntoView()};render();</script></html>'''
    mapping={'INCLUDED':summary['counts']['included'],'EXCLUDED':summary['counts']['excluded'],'RESERVE':summary['counts']['reserve'],'DUPLICATE':summary['counts']['duplicate'],'CHARS':f"{summary['included_characters']:,}".replace(',',' '),'WORDS':f"{summary['included_words']:,}".replace(',',' '),'DETAIL':summary['review']['expanded_cases'],'SITE_ROWS':site_rows,'DUP_ROWS':dup_rows,'DATA':payload}
    for k,v in mapping.items():text=text.replace('@'+k+'@',str(v))
    return text

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True);p.add_argument('--decisions',type=Path,required=True);p.add_argument('--raw-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();rows=read_json(args.prepared);out=args.output.resolve()
    if out.exists():raise FileExistsError('Refusing to overwrite existing folder: '+str(out))
    if len(rows)!=617 or len({r['id'] for r in rows})!=617:raise ValueError('Expected 617 distinct candidates')
    progress=read_json(args.decisions/'context_review_progress.json')
    if progress['reviewed_card_batches']!=list(range(1,17)) or progress.get('recover_truncated_card_numbers'):raise ValueError('Context review incomplete')
    decisions,groups=decision_registry(rows,args.decisions,progress)
    # Check all input text and HTML snapshots before creating the deliverable.
    source_checks=[]
    for r in rows:
        expected=digest(r['text'])
        if expected!=r['text_sha256']:raise ValueError('Original text registry mismatch '+r['id'])
        original=args.raw_root/r['text_file'];raw=original.read_bytes() if original.is_file() else r['text'].encode('utf-8')
        # Collector TXT files may have Windows CRLF and a final newline; the
        # registry hash refers to the extracted text field before file writing.
        disk_text=raw.decode('utf-8').replace('\r\n','\n').rstrip('\n')
        if disk_text!=r['text'].replace('\r\n','\n').rstrip('\n'):raise ValueError('Original TXT source content mismatch '+r['id'])
        html_file=args.raw_root/r['html_file'];compressed=html_file.read_bytes();gzip.decompress(compressed)
        if digest(r['clean_text'])!=r['clean_sha256']:raise ValueError('Prepared text hash mismatch '+r['id'])
        source_checks.append({'id':r['id'],'original_text_sha256':expected,'original_txt_file_sha256':digest(raw) if original.is_file() else None,'source_text_checked_from':'TXT file, CRLF and final newline normalized for content comparison' if original.is_file() else 'snapshot JSON text field','source_html_gzip_sha256':digest(compressed),'html_file':r['html_file']})
    out.mkdir(parents=True)
    html_hash={r['id']:r['source_html_gzip_sha256'] for r in source_checks}
    aliases=defaultdict(list)
    for group in groups:
        alternate=next(r for r in rows if r['id']==group['duplicate_id'])
        aliases[group['canonical_id']].append({k:alternate.get(k) for k in ('id','site','url','author','publication_date','title')})
    included=[];reserve=[];log=[];cleaning=[]
    for r in rows:
        rid=r['id'];d=decisions[rid];meta=metadata(r,d,aliases[rid],html_hash[rid])
        record={**meta,'text':r['clean_text']}
        # All source HTML lives in audit, never in the folder of analysis texts.
        dest=out/'audit/source_snapshot'/r['html_file'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(args.raw_root/r['html_file'],dest)
        log.append({'id':rid,'site':r['site'],'title':r['title'],'url':r['url'],'characters':r['clean_chars'],**d,'source_html_file':meta['source_html_file']})
        cleaning.append({'id':rid,'raw_text_sha256':r['text_sha256'],'clean_text_sha256':r['clean_sha256'],'normalized_content_changed':normal(r['text'])!=normal(r['clean_text']),'actions':meta['cleaning_actions'],'removed_examples':r['removed_service_examples']})
        if d['status']=='included':
            included.append(record)
            dest=out/meta['text_file'];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(r['clean_text'],encoding='utf-8',newline='\n')
        elif d['status']=='reserve':
            record['text_file']=None;reserve.append(record)
    def jsonl(path,items):
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('w',encoding='utf-8',newline='\n') as f:
            for r in items:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    jsonl(out/'corpus.jsonl',included);jsonl(out/'audit/reserve.jsonl',reserve)
    write_json(out/'registry.json',[{k:v for k,v in r.items() if k!='text'} for r in included])
    write_json(out/'audit/selection_log.json',log);write_json(out/'audit/duplicate_groups.json',groups);write_json(out/'audit/cleaning_log.json',cleaning);write_json(out/'audit/source_integrity.json',source_checks)
    counts=Counter(d['status'] for d in decisions.values())
    bysite={s:{'candidates':sum(r['site']==s for r in rows),**dict(Counter(decisions[r['id']]['status'] for r in rows if r['site']==s))} for s in ('irecommend','otzovik','tourister')}
    summary={'version':VERSION,'created_date':'2026-10-29','geographic_focus':'Казань и городские объекты, по принятому текстовому протоколу отбора','input_candidates':len(rows),'counts':dict(counts),'by_site':bysite,'included_material_types':dict(Counter(r['material_type'] for r in included)),'included_characters':sum(r['characters'] for r in included),'included_words':sum(r['words'] for r in included),'included_publication_years':dict(sorted(Counter(str(r['publication_date'])[:4] for r in included if r['publication_date']).items())),'review':{'full_text_rule_processing':617,'individual_context_cards':617,'expanded_cases':len(progress['detailed_review_ids']),'duplicate_groups':len(groups),'author_identity_independently_verified':False,'all_full_texts_manually_read':False},'cleaning':{'all_candidates_content_changed':sum(x['normalized_content_changed'] for x in cleaning),'included_content_changed':sum(x['normalized_content_changed'] for x in cleaning if decisions[x['id']]['status']=='included')},'exclusion_reason_codes':dict(Counter(d['code'] for d in decisions.values() if d['status']=='excluded')),'reserve_reason_codes':dict(Counter(d['code'] for d in decisions.values() if d['status']=='reserve')),'unit':'Публикация после объединения подтверждённых повторных версий; не число уникальных туристов или поездок.'}
    write_json(out/'summary.json',summary)
    (out/'Отчёт_об_итоговом_корпусе.html').write_text(report_html(summary,rows,decisions,groups),encoding='utf-8')
    readme=f'''ИТОГОВЫЙ КОРПУС ТУРИСТСКИХ ОТЗЫВОВ О КАЗАНИ
Версия: {VERSION}. Дата: 29 октября 2026 года.

РЕЗУЛЬТАТ
Исходные кандидаты: 617 (240 iRecommend, 313 Otzovik, 64 Tourister).
Основной корпус: {counts['included']} публикаций.
Исключены по содержанию: {counts['excluded']}; резерв: {counts['reserve']}; дубли: {counts['duplicate']}.
Баланс: {counts['included']} + {counts['excluded']} + {counts['reserve']} + {counts['duplicate']} = 617.
Объём основного корпуса: {summary['included_characters']} знаков, {summary['included_words']} слов (простые буквенно-цифровые последовательности).
По сайтам: {json.dumps(bysite,ensure_ascii=False)}

ЧТО АНАЛИЗИРОВАТЬ
corpus.jsonl — только основной корпус, UTF-8, одна публикация и метаданные на строку.
texts/<сайт>/<id>.txt — те же очищенные тексты, без технических заголовков.
registry.json — метаданные основного корпуса, относительные пути и SHA-256.
Отчёт_об_итоговом_корпусе.html — самостоятельный реестр с поиском, всеми 617 решениями и текстами; открывается без интернета.
audit/reserve.jsonl — полезные неоднозначные материалы, НЕ включены в основной корпус.
audit/selection_log.json — решение и основание для каждого из 617 кандидатов.
audit/duplicate_groups.json — четыре группы дублей, сохранённые версии, ссылки, метрики.
audit/cleaning_log.json — изменения и контрольные суммы для всех кандидатов.
audit/source_snapshot/ — исходные HTML кандидатов в gzip; это аудиторские источники, НЕ дополнительные единицы анализа.
audit/input_candidates.json.gz — исходные тексты и метаданные 617 кандидатов до текущей очистки.
audit/prepared_617.json.gz — промежуточные очищенные записи со служебными признаками.
audit/decisions/ — явные редакторские решения и описание охвата проверки.
audit/quality_checks.json и audit/source_integrity.json — результаты проверки целостности.

КРИТЕРИИ ОТБОРА
Сохраняется опубликованный собственный опыт поездки в Казань или посещения городского объекта с пространственными наблюдениями/оценками. Допускается временный посетитель в служебной поездке, если отдельно описан туристский досуг. Само по себе отсутствие ночёвки не исключает материал.
Исключаются повседневные оценки постоянного жителя без выделенного нового визита, справочные/исторические тексты без собственного посещения и публикации преимущественно об отдельном загородном направлении. Прежняя жизнь или учёба в Казани не исключает конкретный последующий визит.
Неоднозначные локальные, учебные, ретроспективные и периферийные случаи сохранены в резерве. Негативная оценка, краткость, ошибки и стиль не являются самостоятельным основанием исключения. Генерация текста и истинность личности автора не устанавливались.

КАК ПРОВЕРЯЛИ
Обработаны все 617 полных текстов. Индивидуально просмотрены все 617 контекстных карточек; для {len(progress['detailed_review_ids'])} неоднозначных материалов изучены расширенные контексты или полный текст. Это не сплошное ручное чтение всех полных публикаций. Использованы исходные HTML; браузерные проверки пользователей и профилей не выполнялись.
Точные дубли найдены по SHA-256 текста после нормализации пробелов и регистра. Похожие версии проверялись по сочетаниям из трёх и шести слов, редким совпадающим эпизодам, датам, маршруту и прямым ссылкам. Метрики служат сигналом для сопоставления, а не самостоятельным доказательством дублирования. Сохранена одна полная версия, альтернативные URL есть в её метаданных. Подтверждены четыре группы; по одной лишней записи в каждой.

ОЧИСТКА
Текст повторно извлечён из сохранённых HTML с восстановлением абзацев. Удалены интерфейсные элементы Tourister, повторная техническая подпись iRecommend «Россия. Татарстан. Казань», проверенные заключительные блоки ссылок на другие публикации, отдельные пунктуационные разделители. Unicode приведён к NFC, удалены невидимые разделители, нормализованы пробелы.
Содержательные подписи, оценки, авторская орфография и исторические справки сохранены. Пересказ, исправление фактов и стилистическое переписывание не выполнялись. Для каждого текста доступны исходник и хеши; примеры удалённых фрагментов записаны в журнале.

ГРАНИЦЫ ИСПОЛЬЗОВАНИЯ
Единица — публикация, а не уникальный человек или независимая поездка. У одного автора могут быть разные тексты об одной поездке. Это следует учитывать при последующем кодировании и агрегации.
Туристский контекст определяется по тексту; место постоянного проживания независимо не проверено и при отсутствии прямого указания остаётся неизвестным. Корпус не является репрезентативной выборкой всех туристов.
Другие города могут упоминаться как место отправления, сравнение, история экспоната или загородная экскурсия. Нельзя автоматически приписывать все топонимы Казани. Внутри включённой публикации различайте собственный опыт, цитату и справочную часть.
Дата публикации, дата скачивания и дата поездки — разные поля. Недостающая дата поездки не выводилась из даты публикации, сезона или исторических дат в тексте.
Это новая коллекция 2026 года; она не является восстановленной исходной выборкой 630 отзывов НИР-2. Сбор 1067 исходных публикаций сохранён отдельно без изменений; текущий отбор относится только к 617 кандидатам.

ВОСПРОИЗВЕДЕНИЕ
code/prepare_candidates.py — повторное извлечение/очистка сохранённых HTML. Нужны beautifulsoup4 и aiohttp (импорт исходного модуля коллектора); сетевой сбор при импорте не запускается.
code/build_corpus.py — сборка по промежуточным записям и явным JSON-решениям; только стандартная библиотека Python. Выходная папка должна быть новой.
Пример из корня корпуса:
python code/prepare_candidates.py --registry audit/input_candidates.json.gz --raw-root audit/source_snapshot --work TEMP_PREPARED
python code/build_corpus.py --prepared TEMP_PREPARED/prepared_617.json --decisions audit/decisions --raw-root audit/source_snapshot --output NEW_CORPUS
В снимке исходные TXT хранятся в input_candidates.json.gz; сборщик проверяет их текстовые хеши и при отсутствии отдельного исходного TXT использует это сохранённое поле.
code/find_duplicates.py — сигнальный поиск повторов по сочетаниям слов, итоговые решения в audit/decisions/duplicate_decisions.json.

ИСТОЧНИКИ
iRecommend: https://irecommend.ru/content/kazan-0
Otzovik: https://otzovik.com/reviews/otdih_v_g_kazan_russia_tatarstan/
Tourister: https://www.tourister.ru/world/europe/russia/city/kazan/responses
Ссылки на каждую публикацию и доступные даты сохранены в реестре.
'''
    (out/'README_корпус.txt').write_text(readme,encoding='utf-8',newline='\n')
    # Archive portable inputs without putting rejected TXT files into texts/.
    prepared_keys={'clean_text','clean_chars','clean_sha256','normalized_clean_sha256','cleaning_actions','removed_service_examples','visit_evidence','residence_checks','candidate_flags','explicit_trip_city_sentence','personal_markers'}
    write_gzip_json(out/'audit/input_candidates.json.gz',[{k:v for k,v in r.items() if k not in prepared_keys} for r in rows])
    write_gzip_json(out/'audit/prepared_617.json.gz',rows)
    for file in list(args.decisions.glob('detail_decisions_*.json'))+[args.decisions/'duplicate_decisions.json',args.decisions/'context_review_progress.json']:
        dest=out/'audit/decisions'/file.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,dest)
    # Final checks read the written files, not just the input objects.
    file_rows=[json.loads(line) for line in (out/'corpus.jsonl').read_text(encoding='utf-8').splitlines()]
    hashes=defaultdict(list)
    for r in file_rows:
        text=(out/r['text_file']).read_text(encoding='utf-8')
        if text!=r['text'] or digest(text)!=r['clean_text_sha256']:raise ValueError('Written text mismatch '+r['id'])
        hashes[digest(normal(text).casefold())].append(r['id'])
        if not text.strip():raise ValueError('Empty text '+r['id'])
        if not (out/r['source_html_file']).is_file():raise ValueError('Source missing '+r['id'])
        if digest((out/r['source_html_file']).read_bytes())!=r['source_html_gzip_sha256']:raise ValueError('Copied HTML hash mismatch '+r['id'])
    repeated=[v for v in hashes.values() if len(v)>1]
    if repeated:raise ValueError('Unresolved exact duplicates '+str(repeated))
    actual_txt=list((out/'texts').rglob('*.txt'))
    if len(actual_txt)!=counts['included'] or sum(counts.values())!=617:raise ValueError('Count reconciliation failed')
    markers=['Незарегистрированные пользователи могут просматривать не более','Россия. Татарстан. Казань Россия. Татарстан. Казань','Добавить комментарий','Нравится!','Читайте также: Другие']
    bad=[{'id':r['id'],'marker':m} for r in file_rows for m in markers if m in r['text']]
    if bad:raise ValueError('Service marker needs review '+str(bad))
    checks={'passed':True,'candidate_decisions':len(log),'counts_reconcile':sum(counts.values())==617,'included_jsonl_records':len(file_rows),'included_txt_files':len(actual_txt),'included_urls_unique':len({r['url'] for r in file_rows})==len(file_rows),'included_ids_unique':len({r['id'] for r in file_rows})==len(file_rows),'exact_normalized_duplicate_groups_remaining':repeated,'accepted_texts_nonempty_and_hash_checked':len(file_rows),'source_text_hashes_checked':len(source_checks),'source_html_gzip_hashes_checked':len(source_checks),'known_service_markers_found':bad,'expanded_decision_cases':len(progress['detailed_review_ids']),'all_original_sources_left_unchanged':True}
    if not checks['included_urls_unique'] or not checks['included_ids_unique']:raise ValueError('Nonunique included records')
    write_json(out/'audit/quality_checks.json',checks)
    print(json.dumps({'output':str(out),'summary':summary,'checks':checks},ensure_ascii=False,indent=2))

if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    main()
