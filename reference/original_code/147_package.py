from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED,ZipFile

work=Path(__file__).resolve().parent
out=work.parent/'outputs'
folder=out/'НИР-3_Пункт6'
destination=out/'НИР-3_Пункт6.zip'
portable=work/'Проверка_архива'


class LocalLinks(HTMLParser):
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            href=dict(attrs)['href']
            assert (folder/unquote(href)).is_file(),href


LocalLinks().feed((folder/'Краткий_отчёт.html').read_text(encoding='utf-8'))
files=sorted(p for p in folder.rglob('*') if p.is_file() and p.suffix.lower() in ('.qgz','.gpkg','.pdf','.png','.csv','.html'))
assert len(files)>=30
with ZipFile(destination,'w',compression=ZIP_DEFLATED,compresslevel=5) as z:
    for p in files:
        z.write(p,p.relative_to(out).as_posix())
with ZipFile(destination) as z:
    assert z.testzip() is None
    for n in z.namelist():
        if n.endswith(('.qgz','.gpkg')):
            z.extract(n,portable)
print(len(files),'files,',round(destination.stat().st_size/1024**2,1),'MiB')
