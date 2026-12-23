from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
from pypdf import PdfReader
for g in ('42','43','review'):
 p=Path('work/render'+g)
 print('\n',g)
 for i,page in enumerate(PdfReader(p/'word.pdf').pages,1):
  lines=[x.strip() for x in (page.extract_text() or '').splitlines() if x.strip()]
  print(i,int(page.mediabox.width),int(page.mediabox.height),len(lines),'|',lines[0][:95] if lines else '', '|',lines[-1][:92] if lines else '')
 files=sorted(p.glob('page-*.png'))
 for start in range(0,len(files),4):
  sheet=Image.new('RGB',(1550,1190),'#e4e4e4')
  draw=ImageDraw.Draw(sheet)
  for idx,f in enumerate(files[start:start+4]):
   x,y=5+(idx%2)*775,5+(idx//2)*595
   with Image.open(f) as im:
    thumb=ImageOps.contain(im.convert('RGB'),(754,562))
    sheet.paste(thumb,(x+(765-thumb.width)//2,y+17))
   draw.text((x+12,y+1),f.stem,fill='black')
  sheet.save(p/f'contact-{start+1}.jpg',quality=92)
