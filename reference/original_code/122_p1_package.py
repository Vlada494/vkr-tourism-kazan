from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from docx import Document
import openpyxl
from PIL import Image
import json, re

root=Path.cwd()
work=root/'work'
out=root/'outputs/NIR3_P1_4_3'
data=json.loads((work/'p1_content.json').read_text(encoding='utf-8'))
atlas=work/'p1_atlas'
doc=out/'Раздел_4.3_НИР-3.docx'
book=out/'Пространственные_показатели_4.3.xlsx'
d=Document(doc)
assert d.paragraphs[0].text.replace('\n',' ')==data['title']
assert [p.text for p in d.paragraphs if p.style.name=='Heading 1']==[s['heading'] for s in data['sections']]
assert len(d.tables)==1 and len(d.tables[0].rows)==12
for table_row,values in zip(d.tables[0].rows[1:],data['indicators']):
    assert [c.text for c in table_row.cells]==values[:4]
with ZipFile(doc) as z: assert z.testzip() is None
with ZipFile(book) as z: assert z.testzip() is None
b=openpyxl.load_workbook(book,read_only=True,data_only=True)
assert [list(row) for row in b.active.iter_rows(min_row=5,max_row=15,min_col=1,max_col=5,values_only=True)]==data['indicators']
b.close()
layout=atlas/'Казань_НИР3_П1–П4.qgz'
zip_out=out/'П1–П4_Карты_и_макеты_QGIS.zip'
with ZipFile(zip_out,'w',ZIP_DEFLATED,compresslevel=5) as f:
    f.write(layout,layout.name)
    for m in data['maps']:
        src=atlas/'Карты'/m[-1]
        with Image.open(src) as png:
            png.verify()
        f.write(src,'Карты/'+src.name)
with ZipFile(zip_out) as f:
    assert f.testzip() is None and len(f.namelist())==6
    for name in f.namelist():
        assert f.read(name)==(atlas/name).read_bytes()
print('Word and XLSX matrices verified. Atlas:',zip_out.stat().st_size)
