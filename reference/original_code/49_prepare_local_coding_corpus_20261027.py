import collections,csv,hashlib,json,re,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding='utf-8')
B=Path(__file__).resolve().parents[1];W=B/'work/local_field_20261027';ROOT=Path('C:/Users/Vlada/Desktop/вкр')
D=json.loads((W/'source_workbooks_extraction.json').read_text(encoding='utf-8'));rows=D[0]['sheets'][0]['rows'];headers=rows[0]
cols=[8,29,30,31,32,33,34,49,50,51,52,54,68]
def letter(n):
 r=''
 while n:n,k=divmod(n-1,26);r=chr(65+k)+r
 return r
cases=[]
for rownum,row in enumerate(rows[1:],2):
 cohort={'Да, живу в Казани':'current','Раньше жил(а) в Казани, сейчас нет':'former','Живу рядом с Казанью, но часто бываю в городе':'nearby'}.get(row[4],'excluded')
 cases.append({'respondent_id':'S'+str(rownum-1).zfill(3),'source_row':rownum,'cohort':cohort,'eligible':cohort!='excluded'})
for col in cols:
 txt=[f'COLUMN {col} {letter(col)}: {headers[col-1]}']
 for case,row in zip(cases,rows[1:]):
  if not case['eligible']:continue
  value=row[col-1]
  if value is not None and str(value).strip():txt.append(f"{case['respondent_id']} [{letter(col)}{case['source_row']}] {value}")
 (W/f'survey_Q{col:02d}.txt').write_text('\n'.join(txt),encoding='utf-8')
(W/'survey_cases_anonymous.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
# Preserve line breaks in transcriptions; do not merge interviewer and respondent turns.
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
docs=json.loads((W/'source_docx_extraction.json').read_text(encoding='utf-8'))
for d in docs:
 with zipfile.ZipFile(d['path']) as z:
  x=ET.fromstring(z.read('word/document.xml'));pout=[]
  for n,p in enumerate(x.findall('.//w:p',ns),1):
   pieces=[]
   for t in p.iter():
    tag=t.tag.split('}')[-1]
    if tag=='t':pieces.append(t.text or '')
    elif tag in ('br','cr'):pieces.append('\n')
    elif tag=='tab':pieces.append('\t')
   text=''.join(pieces).strip()
   if text:pout.append({'p':n,'text':text})
  d['paragraphs']=pout
  (W/(d['source_id']+'_lines.txt')).write_text('\n'.join(f"P{r['p']:03d} {r['text']}" for r in pout),encoding='utf-8')
  for media in d['media']:
   target=W/(d['source_id']+'_'+Path(media).name);target.write_bytes(z.read(media));print('EMBEDDED',target)
(W/'source_docx_with_breaks.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2),encoding='utf-8')
print('Survey primary cases',sum(c['eligible'] for c in cases),'cohorts',dict(collections.Counter(c['cohort'] for c in cases)))
print('Survey evidence files',len(cols))
