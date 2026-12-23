"""Добавляет в готовую книгу нативные ссылки на ячейки и локальные файлы."""
import json
from pathlib import Path,PurePosixPath
from zipfile import ZIP_DEFLATED,ZipFile

from lxml import etree as ET
from openpyxl import load_workbook

S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
DATA=json.loads(Path('work/l24_compiled.json').read_text('utf-8'))
CONFIG=json.loads(Path('work/l24_links.json').read_text('utf-8'))
DEST=Path('outputs/NIR3_LOCAL_STAGE2_4/Л2.4_Свод_и_пересечения.xlsx')

def serialize(doc):
    return ET.tostring(doc,encoding='UTF-8',xml_declaration=True)

def tag(ns,name):
    return f'{{{ns}}}{name}'

def attach():
    added={}
    with ZipFile('work/l24_base.xlsx') as z:
        wb=ET.fromstring(z.read('xl/workbook.xml'))
        wb_rel=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        targets={r.get('Id'):r.get('Target').lstrip('/') for r in wb_rel}
        for sheet in wb.find(tag(S,'sheets')):
            name=sheet.get('name')
            member=targets[sheet.get(tag(R,'id'))]
            xml=ET.fromstring(z.read(member))
            if name in CONFIG['tables']:
                filt=ET.Element(tag(S,'autoFilter'),ref=CONFIG['tables'][name])
                xml.insert(xml.index(xml.find(tag(S,'sheetData')))+1,filt)
            links=ET.Element(tag(S,'hyperlinks'),nsmap={'r':R})
            rel=ET.Element(tag(P,'Relationships'),nsmap={None:P})
            for item in CONFIG['links'][name]:
                h=ET.SubElement(links,tag(S,'hyperlink'),ref=item['ref'])
                if 'location' in item:
                    h.set('location',item['location'])
                else:
                    rid=f'rId{len(rel)+1}'
                    h.set(tag(R,'id'),rid)
                    ET.SubElement(rel,tag(P,'Relationship'),Id=rid,Type=R+'/hyperlink',Target=item['url'],TargetMode='External')
            xml.insert(xml.index(xml.find(tag(S,'pageMargins'))),links)
            added[member]=serialize(xml)
            if len(rel):
                p=PurePosixPath(member)
                added[(p.parent/'_rels'/(p.name+'.rels')).as_posix()]=serialize(rel)
        with ZipFile(DEST,'w',ZIP_DEFLATED,compresslevel=6) as out:
            for member in z.namelist():
                payload=added.pop(member) if member in added else z.read(member)
                out.writestr(member,payload)
            for member,payload in added.items():
                out.writestr(member,payload)

def verify():
    book=load_workbook(DEST,read_only=False,data_only=True)
    assert len(book.sheetnames)==6
    for key,items in [('Места',DATA['places']),('Пересечения',DATA['intersections']),('Анкеты в пересечениях',DATA['people']),
                      ('Ответы S01',DATA['trace']),('Интервью',DATA['interviews'])]:
        sheet=book[key]
        assert sheet.max_row==len(items)+4 and sheet.freeze_panes=='A5'
        assert sheet.auto_filter.ref==CONFIG['tables'][key]
    assert [c.value for c in book['Места'][5]][1:7]==[14,15,0,37,4,6]
    for i,r in enumerate(DATA['places'],5):
        assert book['Места'].cell(i,1).value==r['name']
        assert [book['Места'].cell(i,j).value for j in range(2,8)]==list(r['amounts'].values())
    for i,r in enumerate(DATA['intersections'],5):
        assert book['Пересечения'].cell(i,3).value==r['n']==len(set(r['ids']))
        assert (book['Пересечения'].cell(i,4).value or '').split()==r['ids']
    for i,r in enumerate(DATA['trace'],5):
        sheet=book['Ответы S01']
        assert (sheet.cell(i,2).value,sheet.cell(i,4).value,sheet.cell(i,5).value)==(r['id'],r['cell'],r['answer'])
    for name,items in CONFIG['links'].items():
        for r in items:
            target=book[name][r['ref']].hyperlink
            assert target and (target.location,target.target)==(r.get('location'),r.get('url'))
    print(f'Проверены {len(DATA["places"])} мест, {len(DATA["intersections"])} пересечений и {sum(map(len,CONFIG["links"].values()))} ссылок.')

if __name__=='__main__':
    attach()
    verify()
