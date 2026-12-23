from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
from docx import Document
from urllib.parse import unquote,urlparse
from zipfile import ZipFile
b=Path('C:/Users/Vlada/Documents/Codex')
p=next(b.glob('2026-11-12/*/work/p1_atlas/Карты'))
q=next(b.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_3/02_Карты'))
r=next(b.glob('2026-10-28/*/outputs/*/*ориентиры.png'))
with ZipFile(next(b.glob('2026-11-12/*/outputs/NIR3_P1_4_3/П*.zip'))) as z:
 print('Archive:',[n for n in z.namelist() if n.endswith(('.png','.pdf'))])
for i,f in enumerate(list(sorted(q.glob('*.png')))+list(sorted(p.glob('*.png')))+[r]):
 with Image.open(f) as im:
  print(i,f.name,im.size)
  ImageOps.contain(im.convert('RGB'),(1220,810)).save(f'work/map{i}.jpg',quality=90)
d=Path(Path('work/source42.txt').read_text(encoding='utf-8').splitlines()[0])
for rel in Document(d).part.rels.values():
 if not rel.is_external: continue
 s=unquote(rel.target_ref); p=Path(s[8:]) if s.startswith('file:///') else d.parent/s
 print('OK' if p.is_file() else 'MISSING',p.name)
