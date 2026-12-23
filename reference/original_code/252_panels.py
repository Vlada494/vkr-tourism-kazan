import json,pathlib
from PIL import Image
c=json.loads(pathlib.Path(__file__).with_name('config.json').read_text(encoding='utf-8'));r=pathlib.Path(c['root']);p=r/'Исходники сборки/Панели';p.mkdir(exist_ok=True)
for name in ['05_O_center','05_K_center','05_U_center','07_experience_center','07_practice_center','13_Kingisepp_O','13_Kingisepp_K','13_Kingisepp_U']:
 im=Image.open(r/('Показ/PNG/'+name+'.png'))
 # Readable center panels, all same source extent. Retain the required attribution inside the map.
 crop=(1305,225,2535,1815) if 'center' in name else (600,225,3240,1815)
 im.crop(crop).save(p/(name+'.png'))
