from pathlib import Path
import sys,io,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'05_Редактируемые_материалы/runtime'))
import fitz
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
pdfmetrics.registerFont(TTFont('Arial',r'C:\Windows\Fonts\arial.ttf'))
mm=72/25.4
for name,title,codes in [
 ('A07_Пять_зон_обзор_A2','Казань: пять самостоятельных карт признаков',['A07_influence','A07_potential','A07_local','A07_conflict','A07_restriction']),
 ('A11_Сравнение_карт_A2','Кингисепп: начальные этапы исследования',['A11_O','A11_K','A11_U','A11_frame','A11_resource'])]:
 buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(594*mm,420*mm));c.setAuthor('');c.setFont('Arial',17);c.drawString(20*mm,405*mm,title);c.setFont('Arial',10);c.drawString(20*mm,10*mm,'Обзор для сопоставления в формате A2. Для Word используйте отдельные панели. Авторская обработка 11.12.2026.');c.save();sheet=fitz.open(stream=buf.getvalue(),filetype='pdf')
 for j,code in enumerate(codes):
  src=fitz.open(ROOT/'03_Приложения'/(code+'.pdf'));x=(17+(j%3)*190)*mm;y=(25+(j//3)*187)*mm;sheet[0].show_pdf_page(fitz.Rect(x,y,x+180*mm,y+178*mm),src,0,keep_proportion=True)
 out=ROOT/'03_Приложения'/(name+'.pdf');sheet.save(out,garbage=4,deflate=True);sheet[0].get_pixmap(matrix=fitz.Matrix(.65,.65)).save(ROOT/'06_Проверка/render'/(name+'.png'))
 # В атласе обзорные листы следуют после самостоятельных страниц.
 atlaspath=ROOT/'02_Печать/Атлас_НИР3.pdf';atlas=fitz.open(atlaspath);atlas.insert_pdf(sheet);outbytes=atlas.tobytes(garbage=4,deflate=True);atlas.close();atlaspath.write_bytes(outbytes)
 print('Overview',name)
