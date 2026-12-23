from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[1]
s=(root/'00_Открыть_сначала/Подписи_и_источники.md').read_text(encoding='utf-8')
records=[]
for block in s.split('\n## ')[1:]:
 lines=block.splitlines();code,title=lines[0].split(' — ',1);m=re.match(r'Параграф: (.*?)\. Статус: (.*?)\.$',lines[1]);sourceidx=next(i for i,l in enumerate(lines)if l.startswith('Источник: '));fileidx=next(i for i,l in enumerate(lines)if l.startswith('Файл: '));png=lines[fileidx][6:]
 records.append(dict(code=code,title=title,paragraph=m.group(1),status=m.group(2),png=png,pdf=str(Path(png).with_suffix('.pdf')),caption='\n'.join(lines[2:sourceidx]),source=lines[sourceidx][10:],main=code in ['R01_Kazan_sources','R02_Kazan_frame','R03_Kazan_residents','R04_Kazan_conditions','R05_Kazan_diagnosis','R06_Kazan_overlap']))
assert len(records)==54,len(records)
for name in ['map_records.json','map_records_backup.json']:(root/'06_Проверка'/name).write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
print('Recovered',len(records),'records from captions')
