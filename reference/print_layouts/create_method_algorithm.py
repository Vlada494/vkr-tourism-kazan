from pathlib import Path
from html import escape
import json,shutil,hashlib,math
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from pypdf import PdfReader
import pypdfium2 as pdfium

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/Алгоритм_метода';OUT.mkdir(exist_ok=True)
STEM='Алгоритм_метода_пространственной_диагностики_Казани'
pdfmetrics.registerFont(TTFont('DiagramArial','C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('DiagramArialBold','C:/Windows/Fonts/arialbd.ttf'))
W,H=297,210
pdf=canvas.Canvas(str(OUT/(STEM+'.pdf')),pagesize=(W*mm,H*mm))
pdf.setTitle('Алгоритм метода пространственной диагностики туристского каркаса Казани с учётом пространственных практик горожан')
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 {W} {H}">',
     '<rect width="297" height="210" fill="white"/>']
audit=[];texts=[]
def rect(x,y,w,h,fill='#ffffff',stroke='#5f6969',line=.20):
    pdf.setFillColor(HexColor(fill));pdf.setStrokeColor(HexColor(stroke));pdf.setLineWidth(line*mm)
    pdf.rect(x*mm,(H-y-h)*mm,w*mm,h*mm,fill=1,stroke=1)
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{line}"/>')
def line(points,arrow=False):
    pdf.setStrokeColor(HexColor('#465353'));pdf.setFillColor(HexColor('#465353'));pdf.setLineWidth(.25*mm)
    path=pdf.beginPath();path.moveTo(points[0][0]*mm,(H-points[0][1])*mm)
    for x,y in points[1:]:path.lineTo(x*mm,(H-y)*mm)
    pdf.drawPath(path)
    svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in points)+'" fill="none" stroke="#465353" stroke-width="0.25"/>')
    if arrow:
        (x0,y0),(x1,y1)=points[-2:];theta=math.atan2(y1-y0,x1-x0);l=1.65;b=.75
        pts=[(x1,y1),(x1-l*math.cos(theta)+b*math.sin(theta),y1-l*math.sin(theta)-b*math.cos(theta)),(x1-l*math.cos(theta)-b*math.sin(theta),y1-l*math.sin(theta)+b*math.cos(theta))]
        p=pdf.beginPath();p.moveTo(pts[0][0]*mm,(H-pts[0][1])*mm)
        for x,y in pts[1:]:p.lineTo(x*mm,(H-y)*mm)
        p.close();pdf.drawPath(p,fill=1,stroke=0)
        svg.append('<polygon points="'+' '.join(f'{x},{y}' for x,y in pts)+'" fill="#465353"/>')
def wrap(text,font,size,width):
    result=[]
    for paragraph in text.split('\n'):
        current=''
        for word in paragraph.split():
            proposed=(current+' '+word).strip()
            if pdfmetrics.stringWidth(proposed,font,size)>width*mm and current:
                result.append(current);current=word
            else:current=proposed
        result.append(current)
    return result
def text(text,x,y,w,h,size=10.5,bold=False,align='center',valign='middle',pad=1.5,leading=None):
    font='DiagramArialBold' if bold else 'DiagramArial'
    leading=leading or size*1.14
    lines=wrap(text,font,size,w-2*pad)
    ascent=pdfmetrics.getAscent(font)*size/1000/mm
    descent=-pdfmetrics.getDescent(font)*size/1000/mm
    total=(len(lines)-1)*leading/mm+ascent+descent
    assert total<=h-2*pad+.05,(text,total,h-2*pad)
    for s in lines:assert pdfmetrics.stringWidth(s,font,size)/mm<=w-2*pad+.05,s
    top=y+pad if valign=='top' else y+(h-total)/2
    pdf.setFillColor(HexColor('#000000'));pdf.setFont(font,size)
    for i,s in enumerate(lines):
        bx=x+w/2 if align=='center' else x+pad
        by=top+ascent+i*leading/mm
        (pdf.drawCentredString if align=='center' else pdf.drawString)(bx*mm,(H-by)*mm,s)
        anchor='middle' if align=='center' else 'start'
        svg.append(f'<text x="{bx}" y="{by}" font-family="Arial" font-size="{size/mm}" font-weight="{700 if bold else 400}" fill="black" text-anchor="{anchor}">{escape(s)}</text>')
    audit.append({'text':text,'box_mm':[x,y,w,h],'font_pt':size,'lines':len(lines),'height_mm':total})
    texts.append(text)

title='Алгоритм метода пространственной диагностики туристского каркаса Казани\nс учётом пространственных практик горожан'
text(title,12,6,273,19,size=14,bold=True,pad=.5)

# Upper row: the same three sequential blocks as consultation slide 3.
y=26;h=48;x1,w1=12,64;x2,w2=84,130;x3,w3=222,63
for x,w in [(x1,w1),(x3,w3)]:
    rect(x,y,w,h);rect(x,y,w,12,fill='#f0f3f3');rect(x,y+37,w,11,fill='#f7f8f8')
text('1. Подготовка данных',x1,y,w1,12,size=12,bold=True)
text('Туристские программы, коммерческие предложения и отзывы; анкеты, интервью, ментальные карты и пространственные данные',x1,y+12,w1,25,size=10.5)
text('База мест и источников',x1,y+37,w1,11,size=10.5,bold=True)

rect(x2,y,w2,h);rect(x2,y,w2,12,fill='#f0f3f3')
text('2. Комплексный пространственный анализ',x2,y,w2,12,size=12,bold=True)
cols=[
('Туристское использование','Представленность мест в источниках, опыт туристов, пешеходные связи и граница каркаса'),
('Пространственные практики горожан','Используемые места, занятия и связи; оценки и неудобства'),
('Городская среда','Ресурсы, обслуживание, доступность, барьеры и ограничения')]
for i,(head,body) in enumerate(cols):
    x=x2+i*w2/3
    rect(x,y+12,w2/3,12,fill='#f7f8f8')
    if i:line([(x,y+24),(x,y+h)])
    text(head,x,y+12,w2/3,12,size=10.5,bold=True,pad=1)
    text(body,x,y+24,w2/3,24,size=10.5,pad=1)

text('3. Пространственная диагностика территории',x3,y,w3,12,size=12,bold=True,pad=.8)
text('Сопоставление данных по ячейкам 250 м и выделение пяти пересекающихся зон',x3,y+12,w3,25,size=10.5)
text('Карта зон и карточки мест',x3,y+37,w3,11,size=10.5,bold=True)
line([(x1+w1+1,50),(x2-1,50)],arrow=True)
line([(x2+w2+1,50),(x3-1,50)],arrow=True)
line([(x3+w3/2,74),(x3+w3/2,77),(148.5,77),(148.5,81)],arrow=True)

# Middle: five zones and the actual inclusion rules, retained as a two-row table.
zones=[
('Туристское использование и восприятие','Место упомянуто хотя бы в одной официальной программе, коммерческом предложении или туристском отзыве'),
('Зона потенциала','Внутри каркаса — связующие ячейки. За пределами — культурные ресурсы с подходом до 15 минут; связи между участками до 10 минут или внешние цепочки до 15 минут'),
('Значимые места горожан','Жители описали использование места, прямо указали на его ценность или пожелали сохранить определённые качества и занятия'),
('Конфликты и затруднения','Описана конкретная помеха действию или документированное противоречие. Одного ощущения многолюдности недостаточно'),
('Зона ограничений','Выявлено физическое условие или документированный режим, ограничивающий конкретное действие в определённом месте и времени')]
left=40;cw=(273-left)/5;ty=81;hh=17;bh=42
rect(12,ty,left,hh,fill='#f0f3f3');rect(12,ty+hh,left,bh,fill='#f7f8f8')
text('Диагностическая зона',12,ty,left,hh,size=11,bold=True)
text('Основание для включения ячейки',12,ty+hh,left,bh,size=11,bold=True)
for i,(head,body) in enumerate(zones):
    x=12+left+i*cw
    rect(x,ty,cw,hh,fill='#f0f3f3');rect(x,ty+hh,cw,bh)
    text(head,x,ty,cw,hh,size=11,bold=True)
    text(body,x,ty+hh,cw,bh,size=10.5,align='left',valign='top',pad=2)

# Two application branches, then the common recommendation block.
line([(148.5,140),(148.5,143)])
line([(77.25,143),(219.75,143)])
line([(77.25,143),(77.25,147)],arrow=True)
line([(219.75,143),(219.75,147)],arrow=True)
branches=[(12,'4А. Выбор территорий и направлений развития','По сочетаниям зон и сведениям о местах определяют проблемные участки, возможные связи и территории с ресурсами развития'),
          (154.5,'4Б. Анализ градостроительного решения','Проектные предложения сопоставляют с данными о конкретных местах: затронутые практики, затруднения и условия, требующие проверки')]
for x,head,body in branches:
    rect(x,147,130.5,27);rect(x,147,130.5,9,fill='#f0f3f3')
    text(head,x,147,130.5,9,size=11.5,bold=True,pad=1)
    text(body,x,156,130.5,18,size=10.5,pad=2)
line([(77.25,174),(77.25,182)],arrow=True)
line([(219.75,174),(219.75,182)],arrow=True)
rect(12,182,273,20);rect(12,182,273,8,fill='#f0f3f3')
text('5. Рекомендации по развитию территории или корректировке проекта',12,182,273,8,size=12,bold=True,pad=.7)
text('Обосновывают, что на участке следует сохранить, что изменить и какие дополнительные сведения необходимы для принятия решения',12,190,273,12,size=11,pad=1.5)

pdf.showPage();pdf.save();svg.append('</svg>')
(OUT/(STEM+'.svg')).write_text('\n'.join(svg),encoding='utf-8')
doc=pdfium.PdfDocument(str(OUT/(STEM+'.pdf')))
doc[0].render(scale=6).to_pil().save(OUT/(STEM+'.png'),dpi=(432,432))
doc[0].render(scale=1.8).to_pil().save(OUT/(STEM+'_просмотр.png'))
r=PdfReader(OUT/(STEM+'.pdf'));assert len(r.pages)==1
extract=' '.join(r.pages[0].extract_text().split())
assert 'опыт туристов' in extract and '4А.' in extract and '4Б.' in extract
assert '6.' not in extract
result={'page_mm':[W,H],'pages':1,'stages':5,'application_branches':2,'zones':5,'text_black':True,'min_font_pt':min(a['font_pt'] for a in audit),'bounds_validated':True,'composition_source':'consultation slide 3','title':title.replace('\n',' '),'text_boxes':audit}
(OUT/'Проверка_схемы.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/(STEM+'.txt')).write_text('\n\n'.join(texts),encoding='utf-8')
desktop=Path('C:/Users/Vlada/Desktop/Алгоритм_метода');desktop.mkdir(exist_ok=True)
for ext in ['pdf','svg','png','txt']:
    a=OUT/(STEM+'.'+ext);b=desktop/a.name;shutil.copy2(a,b)
    assert hashlib.sha256(a.read_bytes()).digest()==hashlib.sha256(b.read_bytes()).digest()
print(json.dumps({k:v for k,v in result.items() if k!='text_boxes'},ensure_ascii=False))
print('Saved:',desktop)
