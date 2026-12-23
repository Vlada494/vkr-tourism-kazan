import collections, json, re, sys
from pathlib import Path
from PIL import Image, ImageOps
from pypdf import PdfReader
from openpyxl.utils import column_index_from_string

w=Path(__file__).parent
home=Path(r"C:\Users\Vlada")
desk=home/"Desktop"/"вкр"
maps=desk/"ментальные карты"
mode=sys.argv[1]
if mode=="maps":
    for file in [*desk.glob("**/*НИР*2*.pdf"),home/"Documents"/"НИР-2 готовый.pdf"]:
        if file.stat().st_size < 200000:
            continue
        d=PdfReader(file)
        for i in range(99,min(110,len(d.pages))):
            pg=d.pages[i]
            if re.search(r"Рисунок\s+Б\.1",pg.extract_text() or ""):
                print(file,i+1,len(d.pages))
                if i+1 in (104,108):
                    for j, im in enumerate([*pg.images,*d.pages[i+1].images][:3],1):
                        im.image.save(w/f"B{i+1}_{j}.png")
    for name in ("Адель.png","алина.png","ирина.png","Алена.jpg","Владимир.jpg","Данила.jpg","Алина районы.jpg"):
        im=ImageOps.exif_transpose(Image.open(maps/name))
        im.thumbnail((1000,1000))
        im.save(w/(Path(name).stem+"_view.png"))
elif mode=="answers":
    rows=json.loads((w/"survey.json").read_text("utf-8"))
    print("Dates",min(r[2] for r in rows[1:]),max(r[2] for r in rows[1:]),collections.Counter(r[4] for r in rows[1:]))
    for col in sys.argv[2:]:
        j=column_index_from_string(col)-1
        print("\n",col,rows[0][j])
        for i,r in enumerate(rows[1:],2):
            if r[j] is not None:
                print(f"{col}{i}",re.sub(r"\s+"," ",str(r[j])))
