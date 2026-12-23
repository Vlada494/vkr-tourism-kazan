"""Browser fallback to the NIR-2 collector. CAPTCHA is always completed by the user.

Run only when the user has explicitly requested this Playwright mode.
The profile is task-local; the user's ordinary browser profile is not read.
"""
from __future__ import annotations
import argparse,asyncio,gzip,json,sys,time
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from collect_kazan_reviews import SEEDS,Collector,BeautifulSoup,digest,json_save,parse_review
from playwright.async_api import async_playwright,TimeoutError as PlaywrightTimeout

def now():return datetime.now(timezone.utc).isoformat()
def body_ready(site,html):return parse_review(site,html,'https://example.invalid',{}) is not None
def challenge(html):
    soup=BeautifulSoup(html,'html.parser')
    title=soup.title.get_text(' ',strip=True).lower() if soup.title else ''
    content=soup.get_text(' ',strip=True)[:3000].lower()
    return any(x in title for x in ['вы робот','access denied','just a moment','проверка безопасности']) or ('я не робот' in content and 'с вашего ip-адреса' in content)

async def run(args):
    root=args.output.resolve();profile=args.profile.resolve()
    profile.mkdir(parents=True,exist_ok=True)
    queue={}
    for site in args.sites:
        data=json.loads((root/'discovery'/f'{site}.json').read_text(encoding='utf-8'))
        queue[site]={u:m for u,m in data['links'].items() if not (root/'metadata'/site/(digest(u.encode())[:16]+'.json')).exists()}
    print(json.dumps({'event':'browser_mode_start','remaining':{s:len(q) for s,q in queue.items()}},ensure_ascii=False),flush=True)
    async with async_playwright() as p:
        browser=await p.chromium.launch_persistent_context(str(profile),executable_path=str(args.browser_executable),headless=False,viewport={'width':1280,'height':900})
        async def site_task(site):
            page=await browser.new_page()
            saved=0
            await page.goto(SEEDS[site],wait_until='domcontentloaded',timeout=60000)
            async def await_manual(url,html):
                if not challenge(html):return html
                json_save(root/f'manual_check_{site}.json',{'site':site,'state':'waiting_for_user_in_browser','url':url,'at_utc':now()})
                print(json.dumps({'event':'manual_check_required','site':site,'url':url},ensure_ascii=False),flush=True)
                while challenge(html):
                    await asyncio.sleep(5)
                    html=await page.content()
                json_save(root/f'manual_check_{site}.json',{'site':site,'state':'user_check_finished','at_utc':now()})
                return html
            await await_manual(SEEDS[site],await page.content())
            user_agent=await page.evaluate('() => navigator.userAgent')
            for url,meta in queue[site].items():
                await asyncio.sleep(args.delay)
                try:
                    # The officially supported context request client shares the cookies
                    # established by the user's manual check; it does not download photos.
                    api_response=await browser.request.get(url,headers={'User-Agent':user_agent,'Referer':SEEDS[site]},timeout=45000)
                    response_status=api_response.status
                    html=await api_response.text()
                    record=parse_review(site,html,url,meta) if response_status==200 else None
                    await api_response.dispose()
                    method='browser_context_request'
                    if record is None:
                        response=await page.goto(url,wait_until='domcontentloaded',timeout=60000)
                        response_status=response.status if response else None
                        # Normal browser JavaScript may populate the review body.
                        # No challenge or CAPTCHA is solved by code.
                        try:await page.wait_for_selector('[itemprop=reviewBody],div.review-body',timeout=12000)
                        except PlaywrightTimeout:pass
                        html=await await_manual(url,await page.content())
                        record=parse_review(site,html,url,meta)
                        method='browser_rendered'
                    if record is None:
                        with (root/'browser_errors.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'site':site,'url':url,'error':'no_full_body_after_browser_load','at_utc':now()},ensure_ascii=False)+'\n')
                        continue
                    key=digest(url.encode())[:16]
                    rawpath=root/'html'/site/'reviews'/(digest(url.encode())[:20]+'.html.gz');rawpath.parent.mkdir(parents=True,exist_ok=True);rawpath.write_bytes(gzip.compress(html.encode('utf-8')))
                    txt=root/'texts'/site/(key+'.txt');txt.parent.mkdir(parents=True,exist_ok=True);txt.write_text(record.pop('text')+'\n',encoding='utf-8')
                    record.update(text_file=txt.relative_to(root).as_posix(),html_file=rawpath.relative_to(root).as_posix(),fetched_at_utc=now(),fetch_method=method,html_capture='rendered_dom' if method=='browser_rendered' else 'http_response')
                    json_save(root/'metadata'/site/(key+'.json'),record)
                    with (root/'requests.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'at_utc':record['fetched_at_utc'],'site':site,'kind':'reviews','url':url,'status':response_status,'bytes':len(html.encode('utf-8')),'method':'browser','body_present':True,'fetch_method':method},ensure_ascii=False)+'\n')
                    saved+=1
                    if saved%10==0:print(json.dumps({'event':'browser_saved','site':site,'new_texts':saved},ensure_ascii=False),flush=True)
                except Exception as e:
                    with (root/'browser_errors.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'site':site,'url':url,'error':str(e),'at_utc':now()},ensure_ascii=False)+'\n')
            print(json.dumps({'event':'browser_site_finished','site':site,'new_texts':saved},ensure_ascii=False),flush=True)
        await asyncio.gather(*(site_task(site) for site in args.sites))
        await browser.close()
    summary_args=argparse.Namespace(output=root,delay=args.delay,workers=1,sites=args.sites,retry_blocked=False,continue_unavailable_pages=False)
    summary=Collector(summary_args).summarize()
    print(json.dumps({'event':'browser_collection_finished','by_site':summary['by_site']},ensure_ascii=False),flush=True)

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--profile',type=Path,required=True);p.add_argument('--browser-executable',type=Path,required=True);p.add_argument('--sites',nargs='+',choices=['irecommend','otzovik'],default=['irecommend','otzovik']);p.add_argument('--delay',type=float,default=5)
    args=p.parse_args()
    if args.delay<3:p.error('Browser mode requires delay >=3 seconds')
    asyncio.run(run(args))
if __name__=='__main__':main()
