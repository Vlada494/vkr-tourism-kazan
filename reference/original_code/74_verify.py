import json,csv,pathlib,zipfile,collections,xml.etree.ElementTree as ET,openpyxl
from PIL import Image,ImageOps,ImageDraw

root=pathlib.Path.cwd()
target=root/'outputs/20261014-kazan/Казань — результаты опроса.xlsx'
d=json.loads((root/'work/prepared.json').read_text(encoding='utf-8'))
w=openpyxl.load_workbook(target,data_only=True)
raw=w['Данные']
for i,r in enumerate(d['rows'],6):
 for j,v in enumerate(r[:73],1):
  assert raw.cell(i,j).value==v,(i,j,raw.cell(i,j).value,v)
 assert raw.cell(i,78).value==f'R{i-5:03}'
assert w['Обзор']['B7'].value==74 and w['Обзор']['B8'].value==63
assert w['Туризм']['B36'].value==61
validation=json.loads((root/'work/validation.json').read_text())
assert not validation['mismatches']
for e in validation.get('items',[]): pass
errors=[]
for s in w:
 for row in s.iter_rows():
  errors.extend((s.title,c.coordinate,c.value) for c in row if c.data_type=='e')
assert not errors,errors
z=zipfile.ZipFile(target)
chartfiles=[n for n in z.namelist() if '/charts/chart' in n and n.endswith('.xml')]
assert len(chartfiles)==17
ns={'c':'http://schemas.openxmlformats.org/drawingml/2006/chart','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
colors=[]
for n in chartfiles:
 t=ET.fromstring(z.read(n))
 assert t.find('.//c:barDir',ns).attrib['val']=='bar'
 color=t.find('.//c:ser/c:spPr/a:solidFill/a:srgbClr',ns)
 assert color is not None and color.attrib['val'] in ['245A81','247A72'],(n,ET.tostring(t).decode()[:500])
 colors.append(color.attrib['val'])
 refs=[e.text for e in t.findall('.//c:f',ns)]
 assert len(refs)>=2 and any('!' in r for r in refs)
 print('CHART',n,refs)

def read(name):
 with (root/'work/gis'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
rs=read('respondents.csv');registry=read('place_registry.csv');mentions=read('spatial_mentions.csv');answers=read('spatial_answers.csv');counts=read('place_counts.csv')
assert len(rs)==74 and sum(int(r['resident']) for r in rs)==63
assert len(registry)==30 and all(not p['longitude'] and not p['latitude'] for p in registry)
pids={p['place_id'] for p in registry};rids={r['resp_id'] for r in rs}
assert all(r['place_id'] in pids and r['resp_id'] in rids for r in mentions)
assert len(mentions)==len({(r['resp_id'],r['q_code'],r['place_id']) for r in mentions})
assert len(answers)==len({(r['resp_id'],r['q_code']) for r in answers})
for r in counts:
 match=[m for m in mentions if m['q_code']==r['q_code'] and m['place_id']==r['place_id']]
 nr=sum(int(m['resident']) for m in match)
 assert len(match)==int(r['n_all']) and nr==int(r['n_res'])
 assert abs(float(r['share_res'])-nr/63)<1e-12 and abs(float(r['share_all'])-len(match)/74)<1e-12
outzip=root/'outputs/20261014-kazan/Казань — таблицы для ГИС.zip'
with zipfile.ZipFile(outzip,'w',zipfile.ZIP_DEFLATED) as zz:
 for p in sorted((root/'work/gis').iterdir()):zz.write(p,p.name)
assert zipfile.ZipFile(outzip).testzip() is None

manifest=json.loads((root/'work/chart-manifest.json').read_text(encoding='utf-8'))
for prefix in ['Повседневность','Туризм','Образ и места','Обзор']:
 jobs=[j for j in manifest if j['sheet']==prefix]
 thumbs=[]
 for job in jobs:
  im=Image.open(root/f"work/previews/{job['id']}.png").convert('RGB')
  im.thumbnail((900,480))
  canvas=Image.new('RGB',(920,510),'#ffffff')
  canvas.paste(im,((920-im.width)//2,20))
  thumbs.append(canvas)
 montage=Image.new('RGB',(1840,510*((len(thumbs)+1)//2)),'#E6EAF0')
 for i,im in enumerate(thumbs):montage.paste(im,((i%2)*920,(i//2)*510))
 montage.save(root/f'work/previews/montage-{prefix}.png')
print('VERIFIED',{'charts':len(chartfiles),'source_cells':74*73,'counts':validation['expectedCount'],'answers':len(answers),'mentions':len(mentions),'place_registry':len(registry),'output_size':target.stat().st_size,'gis_zip_size':outzip.stat().st_size})
