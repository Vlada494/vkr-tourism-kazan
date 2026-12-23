from pathlib import Path
from PIL import Image,ImageOps
from pypdf import PdfReader
from docx import Document
from zipfile import ZipFile
from urllib.parse import unquote
import hashlib,re,sys
sys.path.insert(0,'work')
from edit_nir import out, source42, source43, figures, orient
def media(doc):
    d=Document(doc)
    return [d.part.related_parts[im._inline.graphic.graphicData.pic.blipFill.blip.embed].blob for im in d.inline_shapes]
for k,f in zip(('42','43'),(source42,source43)):
    assert hashlib.sha256(f.read_bytes()).hexdigest()==Path('work/source'+k+'.txt').read_text(encoding='utf-8').splitlines()[1]
f42,f43,review=sorted(out.glob('*.docx'))
assert media(f42)==media(source42)
with ZipFile(figures) as z:
    assert media(f43)==[z.read(n) for n in z.namelist() if n.endswith('.png')]+[orient.read_bytes()]
for g,f,count in [('42',f42,4),('43',f43,6),('review',review,0)]:
    d=Document(f)
    with ZipFile(f) as z: assert z.testzip() is None
    assert len(d.inline_shapes)==count and len(d.tables)==1
    for rel in d.part.rels.values():
        if rel.is_external and rel.target_ref.startswith('file:///'):
            assert Path(unquote(rel.target_ref[8:])).is_file()
    p=Path('work/final'+g)
    pdf=PdfReader(p/'word.pdf')
    assert len(pdf.pages)==len(list(p.glob('page-*.png')))
    for i,pg in enumerate(pdf.pages,1):
        s=pg.extract_text()
        lines=[x.strip() for x in s.splitlines() if x.strip()]
        print(g,i,len(lines),lines[0][:79],lines[-1][-54:])
        if i>len(pdf.pages)-count:
            fig=i-len(pdf.pages)+count
            assert f'Рисунок 4.{g[-1]}.{fig}.' in s and 'Источник' in s
        else:
            assert len(lines)>10
    if g=='42': assert '[13] Воспоминания.' in pdf.pages[5].extract_text()
    if g=='43': assert 'Таблица 4.3.' in pdf.pages[3].extract_text()
    if g in ('42','43'):
        selection=[4,5,6] if g=='42' else [3,4]
        images=[]
        for n in selection:
            im=Image.open(next(p.glob(f'page-*{n}.png'))).convert('RGB')
            images.append(ImageOps.contain(im,(640,860)))
        sheet=Image.new('RGB',(660*len(images),880),'#e5e5e5')
        for i,im in enumerate(images): sheet.paste(im,(i*660+10,10))
        sheet.save(p/'changed.jpg',quality=94)
print('Source hashes, embedded image bytes, links, caption placement and page counts verified.')
