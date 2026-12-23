import json,sys,runpy,zipfile,os,subprocess
from pathlib import Path
skill=Path(r'C:\Users\Vlada\.codex\plugins\cache\openai-primary-runtime\spreadsheets\26.1209.12334\skills\spreadsheets/container_tools');sys.path.insert(0,str(skill));sheets=json.loads(Path('work/v5_workbook_sheets.json').read_text(encoding='utf-8'));book=Path('outputs/Переклассификация_Казань_пять_зон/Анализ_пяти_зон.xlsx').resolve();outputs=['Итог','Особенности','Потребности'];inputs=[s['name'] for s in sheets if s['name']not in outputs];mod=runpy.run_path(str(skill/'print_layout.py'))
with zipfile.ZipFile(book) as z:
 replacements=mod['print_parts'](z,outputs=outputs,inputs=inputs)
 temp=Path('work/v5_print_normalized.xlsx')
 with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as out:
  for item in z.infolist():out.writestr(item,replacements.get(item.filename,z.read(item.filename)))
os.replace(temp,book)
args=[sys.executable,str(skill/'check_style.py'),str(book),'--middle']
for s in sheets:args+=['--print-output' if s['name']in outputs else '--print-input',s['name'],'--title',s['name']+'!B2:'+s['end']+'2','--gutter',s['name']+'!A','--neutral-header',s['name']+'!B5:'+s['end']+'5']
r=subprocess.run(args,capture_output=True,text=True,encoding='utf-8');Path('work/v5_style_check.txt').write_text(r.stdout+r.stderr,encoding='utf-8');x=json.loads(r.stdout);print('STYLE',r.returncode,x.get('violations'),x.get('printLayout'));assert r.returncode==0
import openpyxl
w=openpyxl.load_workbook(book,data_only=True,read_only=True);expected=[(0,110,0),(122,213,6),(0,0,0),(0,8,18),(297,0,0)]
for r,e in zip(range(6,11),expected):assert tuple(w['Итог'].cell(r,c).value for c in [3,4,5])==e
assert w['Пороги']['C7'].value==11 and w['Пороги']['C8'].value==4
for row in w['Особенности'].iter_rows(min_row=6,values_only=True):
 n,N,share=row[4],row[5],row[7]
 if n is None:continue
 assert (share=='неизвестно') if not N else abs(share-n/N)<1e-8
assert w.calculation.calcMode=='autoNoTable' and w.calculation.iterate
print('PASS: saved type counts, P75, unknown percentages, styles and print scopes')
