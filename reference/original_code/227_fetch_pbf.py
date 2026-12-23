from pathlib import Path
import urllib.request,json,hashlib,shutil
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1]/'outputs'/'Транспортная_основа_Казани_2026-12-06'/'sources'
url='https://download.openstreetmap.fr/extracts/russia/volga_federal_district/tatarstan_republic.osm.pbf'
old=Path('C:/Users/Vlada/Documents/Codex/2026-10-28/x20/work/nir3_review_maps/services')
dest=root/'tatarstan_republic.osm.pbf'
try:
 print('DOWNLOAD',url,flush=True)
 req=urllib.request.Request(url,headers={'User-Agent':'Kazan-Research/1.0'})
 with urllib.request.urlopen(req,timeout=45) as r,open(str(dest)+'.part','wb') as f:
  headers=dict(r.headers);shutil.copyfileobj(r,f)
 assert Path(str(dest)+'.part').stat().st_size>10000000
 Path(str(dest)+'.part').replace(dest)
 state=urllib.request.urlopen(url.replace('.osm.pbf','.state.txt'),timeout=30).read().decode()
 (root/'tatarstan_republic.state.txt').write_text(state)
 status='downloaded'
except Exception as e:
 print('USE_SAVED_SNAPSHOT',repr(e),flush=True)
 shutil.copy2(old/dest.name,dest);shutil.copy2(old/'tatarstan_republic.state.txt',root/'tatarstan_republic.state.txt')
 headers={};status='saved_snapshot'
meta={'source_url':url,'status':status,'http_headers':headers,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'state':(root/'tatarstan_republic.state.txt').read_text(),'prepared_date':'2026-12-06'}
(root/'pbf_source.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(meta,ensure_ascii=False),flush=True)
