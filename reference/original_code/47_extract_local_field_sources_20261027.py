import collections,datetime,hashlib,json,re,sys,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from openpyxl import load_workbook
sys.stdout.reconfigure(encoding='utf-8')
B=Path(__file__).resolve().parents[1];W=B/'work/local_field_20261027';W.mkdir(exist_ok=True)
ROOT=Path('C:/Users/Vlada/Desktop/вкр')
SURVEY=Path('D:/ИТМО/НИР-3/2026-10-27 Опрос жителей Казани о восприятии города и туристических мес.xlsx')
OLD=ROOT/'казань/2026-10-14 Опрос жителей Казани о восприятии города и туристических мес.xlsx'
def serial(x):return x.isoformat() if isinstance(x,(datetime.date,datetime.datetime,datetime.time)) else x
books=[]
for p in (SURVEY,OLD,ROOT/'топ мест от глубокого интервью.xlsx'):
 before=hashlib.sha256(p.read_bytes()).hexdigest();wb=load_workbook(p,read_only=True,data_only=True)
 sheets=[]
 for s in wb:
  rows=[[serial(v) for v in row] for row in s.iter_rows(values_only=True)]
  sheets.append({'name':s.title,'max_row':s.max_row,'max_column':s.max_column,'rows':rows})
 wb.close();assert hashlib.sha256(p.read_bytes()).hexdigest()==before
 books.append({'path':str(p),'sha256':before,'sheets':sheets})
(W/'source_workbooks_extraction.json').write_text(json.dumps(books,ensure_ascii=False,indent=2),encoding='utf-8')
for b in books:
 print('WORKBOOK',b['path'])
 for s in b['sheets']:
  print('SHEET',s['name'],'ROWS',s['max_row'],'COLS',s['max_column'])
  for i,row in enumerate(s['rows'][:4],1):print('ROW',i,json.dumps(row,ensure_ascii=False))
 print('CONTENT SHA',hashlib.sha256(json.dumps(b['sheets'],ensure_ascii=False,sort_keys=True).encode()).hexdigest())
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
paths=[ROOT/'Ментальное картирование.docx']+sorted((ROOT/'ментальные карты').glob('*.docx'))+sorted((ROOT/'интервью Данила').glob('*.docx'))
docs=[]
for i,p in enumerate(paths,1):
 digest=hashlib.sha256(p.read_bytes()).hexdigest()
 with zipfile.ZipFile(p) as z:
  x=ET.fromstring(z.read('word/document.xml'));paragraphs=[]
  for j,node in enumerate(x.findall('.//w:p',ns),1):
   text=''.join(t.text or '' for t in node.findall('.//w:t',ns)).strip()
   if text:paragraphs.append({'p':j,'text':text})
  media=[n for n in z.namelist() if n.startswith('word/media/')]
 record={'source_id':'DOC'+str(i).zfill(2),'path':str(p),'sha256':digest,'paragraphs':paragraphs,'media':media}
 docs.append(record)
 text='\n'.join(f"P{r['p']:03d} {r['text']}" for r in paragraphs)
 (W/(record['source_id']+'_'+p.stem+'.txt')).write_text(text,encoding='utf-8')
 print('DOC',record['source_id'],p.name,'PARAS',len(paragraphs),'CHARS',len(text),'MEDIA',media)
(W/'source_docx_extraction.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2),encoding='utf-8')
images=[]
for p in sorted((ROOT/'ментальные карты').glob('*')):
 if p.suffix.lower() in ('.png','.jpg','.jpeg'):
  images.append({'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(W/'source_images_inventory.json').write_text(json.dumps(images,ensure_ascii=False,indent=2),encoding='utf-8')
print('Image unique hashes',len({r['sha256'] for r in images}),'files',len(images))
