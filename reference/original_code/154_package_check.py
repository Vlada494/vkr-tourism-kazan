from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
from PIL import Image, ImageChops, ImageStat
from openpyxl import load_workbook
import csv, json, zipfile, shutil

root=Path('outputs/NIR3_STAGE5_COMPARISON').resolve()
work=Path('work').resolve()
state=json.loads((work/'summary.json').read_text(encoding='utf-8'))
class Links(HTMLParser):
    paths=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k=='href' and not urlsplit(v).scheme:
                self.paths.append(unquote(v))

parser=Links()
report=(root/'Отчёт_С1–С4.html').read_text(encoding='utf-8')
parser.feed(report)
assert all((root/p).is_file() for p in parser.paths),parser.paths

def read_csv(name):
    with (root/'Таблицы'/(name+'.csv')).open(encoding='utf-8-sig',newline='') as s:
        return list(csv.DictReader(s,delimiter=';'))

book=load_workbook(root/'Сопоставление_С1–С4.xlsx',data_only=True)
assert book['Объекты'].max_row-4 == state['total']
assert book['Ячейки С4'].max_row-4 == len(read_csv('Пространственные_характеристики_по_ячейкам'))
assert all(cell.data_type!='e' for sheet in book for row in sheet.iter_rows() for cell in row)
assert all(sheet.freeze_panes=='A5' and len(sheet.tables)==1 for sheet in book)
spot={r['ID объекта']:r for r in read_csv('Проверка_ключевых_мест')}
bb='Восприятие мест скопления туристов жителями'
assert spot['baumana'][bb]=='37' and spot['baumana']['Л4 · прямое избегание']=='4'
assert spot['kaban']['Тип геометрии']=='Территория' and spot['kaban_bank']['Тип геометрии']=='Линия'
assert spot['st_slaboda']['Тип геометрии']=='Без проверенной геометрии'
assert spot['kamal_old']['ID объекта']!=spot['kamal_new']['ID объекта']
assert all(r['Совпадений двух блоков среди нанесённых']<=r['Нанесено объектов'] for r in state['checks'])
for n in range(1,5):
    png=Image.open(root/'Карты'/f'С{n}.png').convert('RGB')
    pdf=Image.open(work/f'C{n}-final.png').convert('RGB')
    assert png.size==(3968,2806)
    diff=ImageStat.Stat(ImageChops.difference(pdf,png.resize(pdf.size,Image.Resampling.LANCZOS))).mean
    print(f'С{n} PNG/PDF RGB MAE', [round(x,2) for x in diff])
    assert max(diff)<7

archive=root.parent/'NIR3_STAGE5_COMPARISON.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for p in sorted(root.rglob('*')):
        if p.is_file():
            z.write(p,Path(root.name)/p.relative_to(root))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    print('ZIP files',len(z.namelist()),'bytes',archive.stat().st_size)
    portable=work/'stage5_portable_check'
    for name in ['Казань_НИР3_С1–С4.qgz','Сопоставление.gpkg']:
        z.extract(root.name+'/'+name,portable)
