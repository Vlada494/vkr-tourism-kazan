from pathlib import Path
import json
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

work=Path(__file__).parent
data=json.loads((work/'p1_content.json').read_text(encoding='utf-8'))
out=work.parent/'outputs/NIR3_P1_4_3'
out.mkdir(parents=True,exist_ok=True)
doc=Document()
doc.core_properties.title=data['title']
doc.core_properties.subject='НИР-3 «Ремоделирование туристского каркаса Казани с учётом интересов горожан»'
section=doc.sections[0]
section.page_width=Cm(21)
section.page_height=Cm(29.7)
section.left_margin=Cm(3)
section.right_margin=Cm(1.5)
section.top_margin=Cm(2)
section.bottom_margin=Cm(2)
section.footer_distance=Cm(.9)

def typography(style,size,bold=False):
    style.font.name='Times New Roman'
    style.font.size=Pt(size)
    style.font.bold=bold
    style.font.color.rgb=RGBColor(0,0,0)
    fonts=style.element.get_or_add_rPr().rFonts
    for key in list(fonts.attrib):
        if 'theme' in key.lower():
            del fonts.attrib[key]
    for family in ('ascii','hAnsi','eastAsia','cs'):
        fonts.set(qn('w:'+family),'Times New Roman')
    lng=OxmlElement('w:lang')
    lng.set(qn('w:val'),'ru-RU')
    style.element.get_or_add_rPr().append(lng)

normal=doc.styles['Normal']
typography(normal,14)
f=normal.paragraph_format
f.line_spacing=1.25
f.first_line_indent=Cm(1.25)
f.space_after=Pt(5)
f.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
f.widow_control=True
title=doc.styles['Title']
typography(title,17,True)
for border in title.element.xpath('./w:pPr/w:pBdr'):
    border.getparent().remove(border)
f=title.paragraph_format
f.first_line_indent=Cm(0)
f.alignment=WD_ALIGN_PARAGRAPH.LEFT
f.space_after=Pt(11)
f.keep_with_next=True
f.line_spacing=1.1
heading=doc.styles['Heading 1']
typography(heading,14,True)
f=heading.paragraph_format
f.first_line_indent=Cm(0)
f.space_before=Pt(11)
f.space_after=Pt(5)
f.keep_with_next=True
f.line_spacing=1.1
caption=doc.styles['Caption']
typography(caption,12,True)
caption.font.italic=False
caption.paragraph_format.first_line_indent=Cm(0)
caption.paragraph_format.space_before=Pt(10)
caption.paragraph_format.space_after=Pt(6)
caption.paragraph_format.keep_with_next=True

doc.add_paragraph(data['title'].replace('ресурсы, ','ресурсы,\n'),style='Title')
for paragraph in data['intro']:
    doc.add_paragraph(paragraph)
for s in data['sections']:
    doc.add_paragraph(s['heading'],style='Heading 1')
    for paragraph in s['paragraphs']:
        doc.add_paragraph(paragraph)

doc.add_paragraph('Таблица 4.3. Пространственные показатели для проверки проектных сценариев',style='Caption')
head=['Пространственный показатель','Что позволяет оценивать','Ограничения','Применение при проверке сценария']
tab=doc.add_table(rows=1,cols=4)
tab.alignment=WD_TABLE_ALIGNMENT.CENTER
tab.autofit=False
widths=[4.05,3.7,4.05,4.7]
for i,w in enumerate(widths):
    tab.columns[i].width=Cm(w)
prop=tab._tbl.tblPr
borders=OxmlElement('w:tblBorders')
for e in ('top','left','bottom','right','insideH','insideV'):
    b=OxmlElement('w:'+e)
    b.set(qn('w:val'),'single')
    b.set(qn('w:sz'),'5')
    b.set(qn('w:color'),'D9D9D9')
    borders.append(b)
prop.append(borders)
margins=OxmlElement('w:tblCellMar')
for e,size in (('top','75'),('bottom','75'),('left','95'),('right','95')):
    m=OxmlElement('w:'+e)
    m.set(qn('w:w'),size)
    m.set(qn('w:type'),'dxa')
    margins.append(m)
prop.append(margins)

for idx,values in enumerate([head,*[row[:4] for row in data['indicators']]]):
    row=tab.rows[0] if idx==0 else tab.add_row()
    pr=row._tr.get_or_add_trPr()
    pr.append(OxmlElement('w:cantSplit'))
    if idx==0:
        pr.append(OxmlElement('w:tblHeader'))
    for i,(cell,content) in enumerate(zip(row.cells,values)):
        cell.width=Cm(widths[i])
        cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p=cell.paragraphs[0]
        p.alignment=WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent=Cm(0)
        p.paragraph_format.space_after=Pt(0)
        p.paragraph_format.line_spacing=1.05
        p.paragraph_format.keep_with_next=(idx==0)
        run=p.add_run(content)
        run.font.size=Pt(10.5)
        run.font.bold=(idx==0 or i==0)
        if idx==0:
            shading=OxmlElement('w:shd')
            shading.set(qn('w:fill'),'E9ECEB')
            cell._tc.get_or_add_tcPr().append(shading)

footer=section.footer.paragraphs[0]
footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer.paragraph_format.first_line_indent=Cm(0)
footer.paragraph_format.space_after=Pt(0)
run=footer.add_run()
run.font.size=Pt(10)
fld=OxmlElement('w:fldSimple')
fld.set(qn('w:instr'),'PAGE')
run._r.addnext(fld)
doc.save(out/'Раздел_4.3_НИР-3.docx')
