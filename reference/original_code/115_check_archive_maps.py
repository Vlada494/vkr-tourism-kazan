from pathlib import Path
import sys, re
from pypdf import PdfReader
from PIL import Image, ImageOps

home=Path.home()
f=home/'Desktop/вкр'
for p in (next(f.glob('Основная карта*.pdf')),next(f.glob('Спецвыпуск*.pdf'))):
    reader=PdfReader(p)
    print(p.name,len(reader.pages))
    for idx,page in enumerate(reader.pages):
        text=' '.join((page.extract_text() or '').split())
        if idx<2 or re.search(r'Карта границ зон|Карта планируемого|культурного наследия|зон с особыми условиями',text,re.I):
            print(idx+1,text[:430])
    sys.path.insert(0,str(home/'Documents/Codex/2026-10-28/x20/work/nir3_review_maps/heritage/vendor'))
    import pymupdf
    with pymupdf.open(p) as doc:
        doc[0].get_pixmap(matrix=pymupdf.Matrix(1,1)).save('work/'+('genplan' if p.name.startswith('Основная') else 'special')+'.png')
p=f/'карты/1. Историк-культ..png'
with Image.open(p) as img:
    ImageOps.contain(img,(950,780)).save('work/historical-routes.png')
