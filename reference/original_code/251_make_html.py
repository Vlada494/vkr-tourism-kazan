from pathlib import Path
import json,shutil
c=json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=Path(c['root']);p=r/'Исходники сборки/public_data.json';template=Path(__file__).with_name('map_template.html').read_text(encoding='utf-8');data=json.loads(p.read_text(encoding='utf-8'));h=template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'));(r/'Показ/Казань.html').write_text(h,encoding='utf-8');shutil.copy2('work/map_template.html',r/'Исходники сборки/map_template.html');print(len(h),len(data['cells']))
