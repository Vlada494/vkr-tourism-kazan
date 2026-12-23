"""Offline integrity and catalogue coverage check for a collected review corpus."""
from __future__ import annotations
import argparse,collections,gzip,hashlib,json,sys
from pathlib import Path

def verify(root:Path):
    root=root.resolve();issues=[]
    records=[json.loads(p.read_text(encoding='utf-8')) for p in sorted((root/'metadata').glob('*/*.json'))]
    for r in records:
        url=r['url']
        try:
            body=(root/r['text_file']).read_text(encoding='utf-8').rstrip('\n')
            if hashlib.sha256(body.encode('utf-8')).hexdigest()!=r['text_sha256']:issues.append({'url':url,'error':'text_hash_mismatch'})
            if len(body)!=r['chars']:issues.append({'url':url,'error':'text_length_mismatch'})
            if not body.strip():issues.append({'url':url,'error':'empty_text'})
            if 'незарегистрированные пользователи могут просматривать не более' in body.lower():issues.append({'url':url,'error':'registration_gate_instead_of_review'})
            with gzip.open(root/r['html_file'],'rt',encoding='utf-8') as f:
                if not f.read(100):issues.append({'url':url,'error':'empty_source_html'})
        except (OSError,UnicodeError) as e:issues.append({'url':url,'error':str(e)})
    url_counts=collections.Counter(r['url'] for r in records)
    for url,n in url_counts.items():
        if n>1:issues.append({'url':url,'error':'duplicate_record_url','count':n})
    excluded_path=root/'excluded_materials.json'
    excluded=json.loads(excluded_path.read_text(encoding='utf-8')) if excluded_path.exists() else []
    restricted_path=root/'restricted_materials.json'
    restricted=json.loads(restricted_path.read_text(encoding='utf-8')) if restricted_path.exists() else []
    coverage={}
    for p in sorted((root/'discovery').glob('*.json')):
        d=json.loads(p.read_text(encoding='utf-8'));site=d['site']
        saved={r['url'] for r in records if r['site']==site}
        no_text={r['url'] for r in excluded if r['site']==site}
        urls=set(d['links'])
        coverage[site]={'discovered':len(urls),'saved':len(saved),'without_author_text':len(no_text),'registration_required':sum(r['site']==site for r in restricted),'missing_urls':sorted(urls-saved-no_text)}
        if saved-urls:issues.append({'site':site,'error':'saved_urls_outside_catalogue','urls':sorted(saved-urls)})
    return {'records':len(records),'by_site':dict(collections.Counter(r['site'] for r in records)),'unique_texts':len({r['text_sha256'] for r in records}),'coverage':coverage,'issues':issues,'integrity_ok':not issues}

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('--corpus',type=Path,required=True);p.add_argument('--report',type=Path)
    a=p.parse_args();result=verify(a.corpus);encoded=json.dumps(result,ensure_ascii=False,indent=2)
    if a.report:a.report.write_text(encoded+'\n',encoding='utf-8')
    print(encoded)
    raise SystemExit(0 if result['integrity_ok'] else 1)
if __name__=='__main__':main()
