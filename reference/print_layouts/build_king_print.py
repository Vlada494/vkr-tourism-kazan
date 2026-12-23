from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
import pypdfium2 as pdfium
OUT=Path('work/consultation_print');p=OUT/'kingisepp.pdf'
pdfmetrics.registerFont(TTFont('MapArial','C:/Windows/Fonts/arial.ttf'))
c=Canvas(str(p),pagesize=(165*mm,133*mm))
# Embedded map is copied intact from slide 16; the surrounding slide is omitted.
c.drawImage(ImageReader('work/consultation_deck/slide_16_5.png'),15*mm,28*mm,width=135*mm,height=103.54*mm,preserveAspectRatio=True,anchor='c')
entries=[('#72B7E5','Туристское использование и восприятие'),('#6BCDB0','Зона потенциала'),('#F2C45E','Значимые места горожан'),('#F39A91','Конфликты и затруднения'),('#B3A5DE','Зона ограничений')]
for i,(color,t) in enumerate(entries):
 x=(i%2)*82*mm;y=(20-(i//2)*6)*mm;c.setFillColor(HexColor(color));c.rect(x,y,4*mm,2.7*mm,fill=1,stroke=0);c.setFillColor(HexColor('#111111'));c.setFont('MapArial',10);c.drawString(x+6*mm,y+.2*mm,t)
c.save();doc=pdfium.PdfDocument(str(p));doc[0].render(scale=450/72).to_pil().save(OUT/'kingisepp.png')
