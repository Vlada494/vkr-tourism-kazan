from pathlib import Path
from collections import Counter,defaultdict
import gzip,json,re,sys,unicodedata,hashlib
sys.path.insert(0,str(Path(__file__).parent))
from collect_kazan_reviews import BeautifulSoup,parse_review
sys.stdout.reconfigure(encoding='utf-8')
import argparse
p=argparse.ArgumentParser(description='Re-extract and clean the frozen set of 617 candidates, offline.')
p.add_argument('--registry',type=Path,required=True);p.add_argument('--raw-root',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
args=p.parse_args();WORK=args.work;WORK.mkdir(parents=True,exist_ok=True);ROOT=args.raw_root
registry=json.loads(gzip.decompress(args.registry.read_bytes()).decode('utf-8') if args.registry.suffix=='.gz' else args.registry.read_text(encoding='utf-8'))
records=registry['records'] if isinstance(registry,dict) else registry
rows=[r for r in records if r['screen_category']=='Кандидат в основной корпус'];assert len(rows)==617

def normalize(v):return re.sub(r'\s+',' ',unicodedata.normalize('NFC',v)).strip()
def paragraphs(node):
    node=BeautifulSoup(str(node),'html.parser')
    for n in node.select('script,style,noscript,iframe,form,.social-share,.share-buttons'):n.decompose()
    for n in node.select('br'):n.replace_with('\n')
    for n in list(node.find_all(['p','div','li','h1','h2','h3','h4','blockquote','figcaption'])):n.insert_after('\n\n')
    val=node.get_text(' ',strip=False)
    return '\n\n'.join(normalize(p) for p in re.split(r'\n\s*\n',val) if normalize(p))

trip=re.compile(r'\b(?:приеха[лв][а-я]*|приезжа[лв][а-я]*|съезди[лв][а-я]*|побыва[лв][а-я]*|ездил[а-я]*|посети[лв][а-я]*|путешествова[лв][а-я]*|отдыхал[а-я]*|пробы[лв][а-я]*|пров[её]л[аи]?|провели|отпуск|поездк[а-я]*|путешестви[а-я]*)\b',re.I)
personal=re.compile(r'\b(?:я|мы|мне|меня|нам|наш[а-я]*|мо[йяеёию][а-я]*|с\s+мужем|с\s+женой|с\s+семь[её]й|с\s+друзьями|с\s+дочерью|с\s+детьми)\b',re.I)
local=re.compile(r'\b(?:живу|жив[её]м|проживаю|проживаем|жила|прожила|родилась|родился|выросла|переехал[аи]?|учусь)\b|(?:родн[а-я]*\s+город|коренн[а-я]*\s+казан|\bя\s+казан)',re.I)
outside=re.compile(r'раи[фв][а-я]*|свияжск[а-я]*|(?:\bболгар[аеуы]?\b)|(?:\bбулгар[аеуы]?\b)|иннополис[а-я]*|йошкар[а-я\-]*|елабуг[а-я]*|чебоксар[а-я]*|чистопол[а-я]*|сочи\b',re.I)
contact=re.compile(r'звоните|заказывайте|бронируйте|whatsapp|ватсап|\bтелефон\s*[:+]|(?:\+7|8\s*\()[\d\s()\-]{9,}',re.I)

def sentences(v):
    return [normalize(s) for s in re.split(r'(?<=[.!?])\s+|\n\s*\n',v) if normalize(s)]

prepared=[]
for i,r in enumerate(rows):
    rid=r['id'];raw=gzip.decompress((ROOT/r['html_file']).read_bytes()).decode('utf-8')
    soup=BeautifulSoup(raw,'html.parser');removed=[]
    if r['site']=='irecommend':
        for n in list(soup.select('.inline-image-title')):
            if normalize(n.get_text(' ',strip=True))=='Россия. Татарстан. Казань':
                removed.append(n.get_text(' ',strip=True));n.decompose()
    if r['site']=='tourister':
        for n in list(soup.select('.noprint,.like_block,.material_tags,.cycle_menu,#comments_block')):
            if n.parent is None:continue
            removed.append(n.get_text(' ',strip=True)[:150]);n.decompose()
    parsed=parse_review(r['site'],str(soup),r['url'],r)
    if parsed is None:raise RuntimeError('Body missing '+rid)
    text=parsed['text']
    if r['site'] in ('irecommend','otzovik'):
        node=soup.select_one(r['extractor_selector'])
        text=paragraphs(node)
    actions=[]
    if normalize(text)!=normalize(r['text']):actions.append('Удалены служебные DOM-элементы сайта')
    footer=re.search(r'(?:Другие мои отзывы|Другие мои рассказы|Другие мои путешествия|Ещё мои отзывы|Еще мои отзывы|Мои другие отзывы)\b',text,re.I)
    if footer and footer.start()>len(text)*.80 and len(text)-footer.start()<1800:
        removed.append(text[footer.start():][:180]);text=text[:footer.start()].rstrip();actions.append('Отделён заключительный блок ссылок на другие публикации автора')
    checked_footer={'1871c6f0880f2ea7':'Куда я рекомендую сходить в Москве :','47ddcfb2088b23ae':'Ещё про путешествия'}.get(rid)
    if checked_footer:
        cut=text.find(checked_footer)
        if cut<0:raise RuntimeError('Checked footer not found '+rid)
        removed.append(text[cut:][:180]);text=text[:cut].rstrip();actions.append('Удалён проверенный заключительный блок рекомендаций других направлений')
    if rid=='21fca31a4ef9f724' and text.endswith('Читайте'):
        text=text[:-len('Читайте')].rstrip();actions.append('Удалён обрывок приглашения читать другие публикации')
    # Remove only stand-alone punctuation separators, not punctuation in author sentences.
    blocks=text.split('\n\n')
    text='\n\n'.join(p for p in blocks if not re.fullmatch(r'[.\-–—_=\s]{1,}',p))
    if len(text)!=len('\n\n'.join(blocks)):actions.append('Удалены отдельные абзацы-разделители из пунктуации')
    text=unicodedata.normalize('NFC',text).replace('\u200b','').replace('\ufeff','')
    text='\n\n'.join(normalize(p) for p in text.split('\n\n') if normalize(p))
    if not text:raise RuntimeError('Empty cleaned body '+rid)
    sents=sentences(text);ranked=[]
    for n,s in enumerate(sents):
        score=(5 if re.search(r'казан',s,re.I) else 0)+(4 if trip.search(s) else 0)+(3 if personal.search(s) else 0)+(1 if n<3 else 0)
        if trip.search(s) and (personal.search(s) or re.search(r'казан',s,re.I)):ranked.append((score,n,s))
    ranked=sorted(ranked,key=lambda t:(-t[0],t[1]))
    evid=[s for _,_,s in ranked[:4]]
    local_ev=[s for s in sents if local.search(s)]
    no_personal=not personal.search(text)
    city_evidence=any(re.search(r'казан',s,re.I) and trip.search(s) for s in sents)
    flags=[]
    if not evid:flags.append('неясен личный визит')
    if no_personal:flags.append('нет явной 1-й персоны')
    if local_ev:flags.append('проверить проживание')
    if r['site']=='tourister':flags.append('проверить объект и географию')
    if contact.search(text):flags.append('контакт/предложение услуг')
    if text.count('?')>=4 and no_personal:flags.append('справочный стиль')
    if len(text)<300:flags.append('короткий текст')
    if not city_evidence and r['site']!='tourister':flags.append('нет прямой фразы о поездке в Казань')
    row={**r,'clean_text':text,'clean_chars':len(text),'clean_sha256':hashlib.sha256(text.encode()).hexdigest(),'normalized_clean_sha256':hashlib.sha256(normalize(text).casefold().encode()).hexdigest(),'cleaning_actions':actions,'removed_service_examples':removed[:8],'visit_evidence':evid,'residence_checks':local_ev,'candidate_flags':flags,'explicit_trip_city_sentence':city_evidence,'personal_markers':not no_personal,'outside_mentions':[m.group() for m in outside.finditer(text)][:15]}
    prepared.append(row)
    if (i+1)%100==0:print('PREPARED',i+1,flush=True)
(WORK/'prepared_617.json').write_text(json.dumps(prepared,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'prepared':len(prepared),'changed_content_records':sum(bool(r['cleaning_actions']) for r in prepared),'flags':dict(Counter(f for r in prepared for f in r['candidate_flags']))},ensure_ascii=False,indent=2))
# One compact evidence card per candidate, grouped for explicit individual decisions.
for batch,start in enumerate(range(0,len(prepared),40)):
    cards=[]
    for n,r in enumerate(prepared[start:start+40],start+1):
        evidence=r['visit_evidence'][0] if r['visit_evidence'] else r['clean_text'][:240]
        cards.append(f"{n:03} {r['id']} {r['site']} {r['clean_chars']} {r['title'][:110]}\nV: {evidence[:230]}\nF: {'; '.join(r['candidate_flags']) or 'явных флагов нет'}"+(f"\nR: {' / '.join(r['residence_checks'][:2])[:350]}" if r['residence_checks'] else ''))
    (WORK/f'cards_{batch+1:02d}.txt').write_text('\n\n'.join(cards),encoding='utf-8')
