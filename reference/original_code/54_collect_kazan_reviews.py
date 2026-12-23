"""Resumable public-review collector. Updated NIR-2 workflow; no browser automation.

Requires aiohttp and beautifulsoup4. Run --sites irecommend otzovik or tourister.
Input URLs, delays and output root are explicit arguments. Raw HTML is gzip archived.
"""
from __future__ import annotations
import argparse,asyncio,csv,gzip,hashlib,html,json,re,sys,time,unicodedata
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit,parse_qs
import aiohttp
from bs4 import BeautifulSoup

SEEDS={
 'irecommend':'https://irecommend.ru/content/kazan-0',
 'otzovik':'https://otzovik.com/reviews/otdih_v_g_kazan_russia_tatarstan/',
 'tourister':'https://www.tourister.ru/world/europe/russia/city/kazan/responses',
}
UA='Mozilla/5.0 (compatible; KazanResearchCollector/1.0; academic text corpus)'
def now():return datetime.now(timezone.utc).isoformat()
def digest(v):return hashlib.sha256(v).hexdigest()
def norm_url(url):
    p=urlsplit(url)
    return urlunsplit((p.scheme or 'https',p.netloc.lower(),p.path,p.query,''))
def text(node):return node.get_text(' ',strip=True) if node else ''
def json_save(p,value):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)
def attr(s,selector,field='content'):
    node=s.select_one(selector)
    return node.get(field) if node else None
def clean_body(node,min_chars=1):
    if node is None:return None
    for garbage in node.select('script,style,noscript,iframe,form,.social-share,.share-buttons'):
        garbage.decompose()
    value=re.sub(r'\s+',' ',unicodedata.normalize('NFC',node.get_text(' ',strip=True))).strip()
    return value if len(value)>=min_chars else None

def restricted_review(site,body):
    if site!='tourister':return None
    s=BeautifulSoup(body,'html.parser');node=s.select_one('[itemprop=articleBody]')
    value=text(node).lower()
    if 'незарегистрированные пользователи могут просматривать не более' in value:
        return 'registration_required_for_full_story'
    return None

def parse_listing(site,body,url):
    soup=BeautifulSoup(body,'html.parser'); links={}; pages=set(); total=None
    if site=='irecommend':
        scope=soup.select_one('.view-referenced-nodes')
        if scope:
            for card in scope.select('.reviews-list-item'):
                a=card.select_one('a.reviewTextSnippet[href]')
                if not a:continue
                u=norm_url(urljoin(url,a['href']))
                if urlsplit(u).netloc!='irecommend.ru' or not urlsplit(u).path.startswith('/content/'):continue
                stars=card.select_one('.fivestarWidgetStatic')
                match=re.search(r'fivestarWidgetStatic-(\d+)', ' '.join(stars.get('class',[]))) if stars else None
                links[u]={'title_from_listing':text(a),'publication_date_raw':text(card.select_one('.created')) or None,'author':text(card.select_one('.authorName')) or None,'rating':int(match[1]) if match else None,'review_id':card.get('data-nid'),'source_list_url':url,'material_type':'city_review'}
        for a in soup.select('.pager a[href]'):
            u=norm_url(urljoin(url,a['href']));p=urlsplit(u)
            if p.netloc=='irecommend.ru' and p.path=='/content/kazan-0' and set(parse_qs(p.query))<= {'page'}:pages.add(u)
        m=re.search(r'\(\s*(\d+)\s+голос',soup.get_text(' ',strip=True));total=int(m[1]) if m else None
    elif site=='otzovik':
        for card in soup.select('[itemtype="http://schema.org/Review"], [itemtype="https://schema.org/Review"]'):
            a=card.select_one('a.review-title[href]')
            if not a:continue
            u=norm_url(urljoin(url,a['href']))
            if urlsplit(u).netloc!='otzovik.com' or not re.fullmatch(r'/review_\d+\.html',urlsplit(u).path):continue
            links[u]={'title_from_listing':text(a),'publication_date_raw':attr(card,'[itemprop=datePublished]'),'author':text(card.select_one('.user-login')) or None,'rating':attr(card,'[itemprop=ratingValue]'),'source_list_url':url,'material_type':'city_review'}
        for a in soup.select('.pager a[href]'):
            u=norm_url(urljoin(url,a['href']))
            if urlsplit(u).netloc=='otzovik.com' and re.fullmatch(r'/reviews/otdih_v_g_kazan_russia_tatarstan/(?:\d+/)?',urlsplit(u).path):pages.add(u)
        m=re.search(r'Отзывов:\s*(\d+)',soup.get_text(' ',strip=True));total=int(m[1]) if m else None
    else:
        for card in soup.select('.lenta_2016-edge'):
            a=card.select_one('.lenta_2016-title a[href]')
            if a:
                u=norm_url(urljoin(url,a['href']))
                if urlsplit(u).netloc.endswith('.tourister.ru') or urlsplit(u).netloc=='tourister.ru':
                    links[u]={'title_from_listing':text(a),'source_list_url':url,'material_type':text(card.select_one('.lenta_2016-type')),'author':text(card.select_one('.i-user a')),'visit_date_raw':text(card.select_one('.i-date')),'geography_raw':text(card.select_one('.lenta_2016-geo'))}
        for a in soup.select('.xnum a[href]'):
            u=norm_url(urljoin(url,a['href']))
            if urlsplit(u).netloc=='www.tourister.ru' and urlsplit(u).path=='/world/europe/russia/city/kazan/responses' and parse_qs(urlsplit(u).query).get('type')==['full']:pages.add(u)
        m=re.search(r'(\d+)\s+отзыв',text(soup.title));total=int(m[1]) if m else None
    return {'links':links,'pages':sorted(pages),'reported_total':total,'page_title':text(soup.title)}

def parse_review(site,body,url,listing):
    s=BeautifulSoup(body,'html.parser')
    if site=='tourister':
        gate=s.select_one('[itemprop=articleBody]')
        if 'незарегистрированные пользователи могут просматривать не более' in text(gate).lower():return None
    selectors={'irecommend':["[itemprop='reviewBody']",'div.review-text'], 'otzovik':['div.review-body',"[itemprop='reviewBody']"], 'tourister':['[itemprop=articleBody]','[itemprop=reviewBody]','.sk1220_leftBL > .comment_18px','#content_html']}[site]
    chosen=None;selector=None
    for sel in selectors:
        nodes=s.select(sel)
        if len(nodes)==1:
            chosen=nodes[0];selector=sel;break
    bodytext=clean_body(chosen)
    text_scope='main_body';segments_n=1;caption_n=0
    if site=='tourister' and chosen is not None:
        parts=[]
        if selector=='[itemprop=articleBody]':
            for node in chosen.parent.find_all(recursive=False):
                classes=node.get('class',[])
                if node is chosen or ('resp_comt' in classes and 'content' in classes):
                    part=clean_body(node,min_chars=1)
                    if part:parts.append(part)
                elif 'resp_comt' in classes and 'contentImage' in classes:
                    for caption in node.select('.img_rate2012_info'):
                        part=clean_body(caption,min_chars=1)
                        if part:parts.append(part);caption_n+=1
            text_scope='article_body_author_segments_and_captions'
        elif selector=='[itemprop=reviewBody]':
            reached=False
            for node in chosen.parent.find_all(recursive=False):
                classes=node.get('class',[])
                if node is chosen:reached=True
                if not reached:continue
                if 'noprint' in classes or 'like_block' in classes or node.get('id')=='comments_block':break
                if 'content' in classes:
                    part=clean_body(node,min_chars=1)
                    if part:parts.append(part)
                elif 'contentImage' in classes:
                    for caption in node.select('.img_rate2012_info'):
                        part=clean_body(caption,min_chars=1)
                        if part:parts.append(part);caption_n+=1
            text_scope='review_body_author_segments_and_captions'
        elif '/photoalbum/' in url:
            intro=s.select_one('.sk1220_leftBL > .comment_18px')
            introtext=clean_body(intro,min_chars=1)
            if introtext:parts.append(introtext)
            for caption in s.select('#content_html .album2019_photo-info [id^=iminft_]'):
                part=clean_body(caption,min_chars=1)
                if part:parts.append(part);caption_n+=1
            text_scope='album_intro_and_visible_author_captions'
            bodytext=None
        if parts:
            bodytext='\n\n'.join(parts);segments_n=len(parts)
    if not bodytext:return None
    canonical=attr(s,'link[rel=canonical]','href') or url
    published=attr(s,'[itemprop=datePublished]') or attr(s,'[itemprop=datePublished]','datetime') or attr(s,'meta[property="article:published_time"]')
    header=listing.get('title_from_listing') or text(s.select_one('h1')) or text(s.title)
    if site=='irecommend':
        header=text(s.select_one('h1.review-title,.reviewTitle,.review-title')) or header
    elif site=='otzovik':
        header=text(s.select_one('h1.review-title,h2.review-title,.review-title')) or header
    return {**listing,'site':site,'url':url,'canonical_url':norm_url(urljoin(url,canonical)),'title':header,'publication_date':published,'publication_date_raw':listing.get('publication_date_raw'),'rating':listing.get('rating') or attr(s,'[itemprop=reviewRating] [itemprop=ratingValue]'),'visit_date':None,'visit_season':None,'text_scope':text_scope,'text_segments_n':segments_n,'author_captions_n':caption_n,'text':bodytext,'chars':len(bodytext),'short_text':len(bodytext)<100,'text_sha256':digest(bodytext.encode('utf-8')),'extractor_selector':selector,'fetched_at_utc':now(),'collection_version':'2026-10-29-v5','is_new_collection':True}

class Collector:
    def __init__(self,args):
        self.args=args;self.root=args.output.resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.locks={s:asyncio.Lock() for s in SEEDS};self.last={s:0.0 for s in SEEDS}
        self.errors=[];self.count=Counter();self.started=time.monotonic();self.rate=args.delay;self.blocked={};self.consecutive_protection=Counter()
        block_file=self.root/'access_blocks.json'
        if block_file.exists():self.blocked=json.loads(block_file.read_text(encoding='utf-8'))
        if args.retry_blocked:
            for site in args.sites:self.blocked.pop(site,None)
            json_save(block_file,self.blocked)
    async def log(self,entry):
        with (self.root/'requests.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
    async def get(self,session,site,url,kind):
        key=digest(url.encode())[:20];path=self.root/'html'/site/kind/(key+'.html.gz')
        if path.exists():
            return gzip.decompress(path.read_bytes()).decode('utf-8',errors='replace')
        if site in self.blocked:return None
        for attempt in range(1,4):
            async with self.locks[site]:
                wait=self.last[site]+self.rate-time.monotonic()
                if wait>0:await asyncio.sleep(wait)
                if site in self.blocked:return None
                self.last[site]=time.monotonic()
            begin=time.monotonic()
            try:
                headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36'} if site in ('tourister','irecommend') else {}
                async with session.get(url,allow_redirects=True,headers=headers) as response:
                    data=await response.read();status=response.status
                    entry={'at_utc':now(),'site':site,'kind':kind,'url':url,'status':status,'attempt':attempt,'seconds':round(time.monotonic()-begin,3),'bytes':len(data),'final_url':str(response.url)}
                    await self.log(entry)
                    if status==521 and site=='irecommend' and self.args.continue_unavailable_pages:
                        self.consecutive_protection[site]+=1
                        p=self.root/'blocked_html'/site/(key+'.html.gz');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(gzip.compress(data))
                        self.errors.append({'site':site,'url':url,'kind':kind,'error':'individual_page_unavailable_521'})
                        if self.consecutive_protection[site]<5:
                            async with self.locks[site]:self.last[site]=time.monotonic()+3
                            return None
                    if status in (507,521):
                        self.blocked[site]={'at_utc':now(),'url':url,'status':status,'reason':'access_protection_requires_manual_review'}
                        json_save(self.root/'access_blocks.json',self.blocked)
                        p=self.root/'blocked_html'/site/(key+'.html.gz');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(gzip.compress(data))
                        print(json.dumps({'event':'site_paused_for_access','site':site,'status':status},ensure_ascii=False),flush=True)
                        return None
                    if status==200:
                        self.consecutive_protection[site]=0
                        decoded=data.decode('utf-8',errors='replace')
                        # A word "captcha" in page scripts is not sufficient to classify a challenge.
                        title_match=re.search(r'<title[^>]*>(.*?)</title>',decoded,re.S|re.I)
                        page_title=title_match[1].lower() if title_match else ''
                        if any(x in page_title for x in ['access denied','just a moment','проверка безопасности','verify you are human','вы робот']):
                            self.blocked[site]={'at_utc':now(),'url':url,'status':status,'reason':'captcha_or_access_challenge'}
                            json_save(self.root/'access_blocks.json',self.blocked)
                            raise RuntimeError('access_challenge: '+page_title[:100])
                        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(gzip.compress(data))
                        reason=restricted_review(site,decoded) if kind=='reviews' else None
                        if reason:
                            self.blocked[site]={'at_utc':now(),'url':url,'status':status,'reason':reason}
                            json_save(self.root/'access_blocks.json',self.blocked)
                        return decoded
                    if status in (403,429):
                        pause=max(15*attempt,float(response.headers.get('Retry-After','0')) if response.headers.get('Retry-After','').isdigit() else 0)
                        async with self.locks[site]:self.last[site]=time.monotonic()+pause
                        await asyncio.sleep(pause)
                    elif status>=500:await asyncio.sleep(attempt*3)
                    else:break
            except (aiohttp.ClientError,asyncio.TimeoutError,RuntimeError) as ex:
                await self.log({'at_utc':now(),'site':site,'kind':kind,'url':url,'attempt':attempt,'error':str(ex)})
                if 'access_challenge' in str(ex):break
                await asyncio.sleep(2*attempt)
        self.errors.append({'site':site,'url':url,'kind':kind,'error':'download_failed'})
        return None
    async def discover(self,session,site):
        queue=[SEEDS[site]+('?type=full' if site=='tourister' else '')];done=set();found={};pages=[];total=None
        while queue:
            url=queue.pop(0)
            if url in done:continue
            done.add(url)
            data=await self.get(session,site,url,'listing')
            if data is None:continue
            p=parse_listing(site,data,url);found.update(p['links']);total=p['reported_total'] or total
            pages.append({'url':url,'links_n':len(p['links']),'title':p['page_title']})
            queue.extend(u for u in p['pages'] if u not in done and u not in queue)
            if len(done)>200:raise RuntimeError('Unexpected listing pagination >200 pages')
        report={'seed_url':SEEDS[site],'at_utc':now(),'site':site,'reported_total':total,'listing_pages':pages,'unique_urls_n':len(found),'links':found}
        json_save(self.root/'discovery'/f'{site}.json',report)
        print(json.dumps({'event':'discovered','site':site,'pages':len(pages),'urls':len(found),'reported_total':total},ensure_ascii=False),flush=True)
        return found
    async def fetch_one(self,session,site,url,listing,sem):
        key=digest(url.encode())[:16];out=self.root/'metadata'/site/(key+'.json')
        if out.exists():self.count[site]+=1;return
        async with sem:
            data=await self.get(session,site,url,'reviews')
            if data is None:return
            reason=restricted_review(site,data)
            if reason:
                restricted_file=self.root/'restricted_materials.json'
                restricted=json.loads(restricted_file.read_text(encoding='utf-8')) if restricted_file.exists() else []
                if not any(r['url']==url for r in restricted):
                    restricted.append({'site':site,'url':url,'reason':reason,'material_type':listing.get('material_type'),'html_file':(Path('html')/site/'reviews'/(digest(url.encode())[:20]+'.html.gz')).as_posix()})
                    json_save(restricted_file,restricted)
                return
            record=parse_review(site,data,url,listing)
            if not record:
                if site=='tourister' and '/photoalbum/' in url and BeautifulSoup(data,'html.parser').select_one('#content_html') is not None:
                    excluded_file=self.root/'excluded_materials.json'
                    excluded=json.loads(excluded_file.read_text(encoding='utf-8')) if excluded_file.exists() else []
                    if not any(r['url']==url for r in excluded):
                        excluded.append({'site':site,'url':url,'material_type':listing.get('material_type'),'reason':'no_author_intro_or_visible_captions_extracted_from_saved_html','html_file':(Path('html')/site/'reviews'/(digest(url.encode())[:20]+'.html.gz')).as_posix()})
                        json_save(excluded_file,excluded)
                    return
                self.errors.append({'site':site,'url':url,'kind':'review','error':'no_full_review_body'})
                return
            textpath=self.root/'texts'/site/(key+'.txt');textpath.parent.mkdir(parents=True,exist_ok=True)
            textpath.write_text(record.pop('text')+'\n',encoding='utf-8')
            record['text_file']=textpath.relative_to(self.root).as_posix();record['html_file']=(Path('html')/site/'reviews'/(digest(url.encode())[:20]+'.html.gz')).as_posix()
            json_save(out,record);self.count[site]+=1
            if self.count[site]%25==0:
                self.summarize()
                print(json.dumps({'event':'saved','site':site,'count':self.count[site],'elapsed_seconds':round(time.monotonic()-self.started)},ensure_ascii=False),flush=True)
    async def collect_site(self,session,site):
        links=await self.discover(session,site)
        if site=='irecommend':links=dict(sorted(links.items()))
        if self.args.limit:links=dict(list(links.items())[:self.args.limit])
        sem=asyncio.Semaphore(self.args.workers)
        await asyncio.gather(*(self.fetch_one(session,site,u,meta,sem) for u,meta in links.items()))
        self.summarize()
        print(json.dumps({'event':'site_complete','site':site,'saved':self.count[site]},ensure_ascii=False),flush=True)
    def summarize(self):
        records=[json.loads(p.read_text(encoding='utf-8')) for p in sorted((self.root/'metadata').glob('*/*.json'))]
        seen_url={};seen_text={}
        for r in records:
            r['duplicate_url_of']=seen_url.get(r['canonical_url'])
            r['duplicate_text_of']=seen_text.get(r['text_sha256'])
            seen_url.setdefault(r['canonical_url'],r['url']);seen_text.setdefault(r['text_sha256'],r['url'])
        with (self.root/'corpus.jsonl').open('w',encoding='utf-8') as f:
            for r in records:
                with_text={**r,'text':(self.root/r['text_file']).read_text(encoding='utf-8').rstrip('\n')}
                f.write(json.dumps(with_text,ensure_ascii=False)+'\n')
        fields=['site','url','canonical_url','title','author','rating','publication_date','publication_date_raw','visit_date','visit_date_raw','visit_season','geography_raw','material_type','text_scope','chars','short_text','text_file','html_file','text_sha256','extractor_selector','source_list_url','fetched_at_utc','fetch_method','html_capture','duplicate_url_of','duplicate_text_of']
        with (self.root/'registry.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(records)
        coverage={}
        excluded_file=self.root/'excluded_materials.json'
        excluded=json.loads(excluded_file.read_text(encoding='utf-8')) if excluded_file.exists() else []
        restricted_file=self.root/'restricted_materials.json'
        restricted=json.loads(restricted_file.read_text(encoding='utf-8')) if restricted_file.exists() else []
        for p in (self.root/'discovery').glob('*.json'):
            d=json.loads(p.read_text(encoding='utf-8'));saved_urls={r['url'] for r in records if r['site']==d['site']}
            excluded_urls={r['url'] for r in excluded if r['site']==d['site']}
            missing=[u for u in d['links'] if u not in saved_urls and u not in excluded_urls]
            coverage[d['site']]={'discovered':len(d['links']),'reported_total':d['reported_total'],'saved':len(saved_urls),'without_extractable_author_text':len(excluded_urls),'registration_required_n':sum(r['site']==d['site'] for r in restricted),'missing_n':len(missing),'missing_urls':missing,'listing_pages':len(d['listing_pages'])}
        summary={'at_utc':now(),'seeds':SEEDS,'record_count':len(records),'by_site':dict(Counter(r['site'] for r in records)),'unique_canonical_urls':len(seen_url),'unique_text_hashes':len(seen_text),'coverage':coverage,'access_blocks':self.blocked,'errors':self.errors,'elapsed_seconds_this_run':round(time.monotonic()-self.started,2),'requested_sites':self.args.sites,'delay_between_request_starts_per_site':self.rate,'workers_per_site':self.args.workers,'historical_630_reconstructed':False}
        json_save(self.root/'summary.json',summary)
        json_save(self.root/'errors.json',self.errors)
        return summary
    async def run(self):
        timeout=aiohttp.ClientTimeout(total=35,connect=15)
        connector=aiohttp.TCPConnector(limit=8,limit_per_host=self.args.workers)
        async with aiohttp.ClientSession(timeout=timeout,connector=connector,headers={'User-Agent':UA,'Accept-Language':'ru-RU,ru;q=0.9'}) as session:
            await asyncio.gather(*(self.collect_site(session,site) for site in self.args.sites))
        summary=self.summarize()
        print(json.dumps({'event':'complete','record_count':summary['record_count'],'by_site':summary['by_site'],'coverage':{k:{x:y for x,y in v.items() if x!='missing_urls'} for k,v in summary['coverage'].items()},'access_blocks':summary['access_blocks'],'errors_n':len(summary['errors']),'elapsed_seconds_this_run':summary['elapsed_seconds_this_run']},ensure_ascii=False),flush=True)

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--sites',nargs='+',choices=list(SEEDS),default=list(SEEDS));p.add_argument('--delay',type=float,default=1.5);p.add_argument('--workers',type=int,default=2);p.add_argument('--limit',type=int,default=0);p.add_argument('--retry-blocked',action='store_true',help='Use only after a manual access check');p.add_argument('--continue-unavailable-pages',action='store_true',help='Defer isolated iRecommend 521 pages; stop after five consecutive protection responses')
    args=p.parse_args()
    if args.delay<0.5 or not 1<=args.workers<=4:p.error('Use delay >=0.5s and 1-4 workers per site')
    asyncio.run(Collector(args).run())
if __name__=='__main__':main()
