"""Group the QGIS PDFs and verify page size, output integrity and two reading scales."""
import argparse
from collections import defaultdict
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
import pypdfium2 as pdf
from pypdf import PdfWriter,PdfReader
from common import read,save

def check(out,scratch):
    qa=read(out/"Картографический_контроль.json")
    root=out/"Карты";tmp=scratch/"pdf"; images=scratch/"previews"
    images.mkdir(parents=True,exist_ok=True)
    groups=defaultdict(list)
    for j,l in enumerate(qa["layouts"],1):
        stem=l["stem"];groups[l["series"]].append(stem)
        with Image.open(root/(stem+".png")) as im:
            assert im.size==(3968,2806)
            im.verify()
    checks=[]
    def preview(file,tag,index):
        d=pdf.PdfDocument(file)
        assert len(d)>0
        for i in range(len(d)):
            pg=d[i];w,h=pg.get_size()
            assert abs(w-1190.55)<1 and abs(h-841.89)<1
            # A4 landscape at 150 dpi and a 1280x720 slide: the complete page is fit without stretching.
            im=pg.render(scale=1.48).to_pil().convert("RGB")
            im.save(images/f"{tag}{index+i:02d}_A4.png")
            slide=Image.new("RGB",(1280,720),"#E7ECE9")
            fit=ImageOps.contain(im,(1280,720),Image.Resampling.LANCZOS)
            slide.paste(fit,((1280-fit.width)//2,(720-fit.height)//2))
            slide.save(images/f"{tag}{index+i:02d}_slide.png")
            pg.close()
        count=len(d);d.close()
        checks.append(dict(file=str(file.relative_to(out)),pages=count,a3=True))
        return count
    page=1
    for sect,stems in groups.items():
        w=PdfWriter()
        for stem in stems:
            r=PdfReader(tmp/(stem+".pdf"))
            assert len(r.pages)==1
            w.add_page(r.pages[0])
        w.add_metadata({"/Title":f"НИР-3 / {sect} / Версия 2","/Subject":"Обзор по полной административной границе Казани"})
        file=root/(sect.replace(".","_")+"_v2.pdf")
        with file.open("wb") as f:w.write(f)
        page+=preview(file,"map",page)
    for i,file in enumerate(sorted((out/"Диаграммы").glob("*.pdf")),1):
        preview(file,"chart",i)
        with Image.open(file.with_suffix(".png")) as im:
            assert im.size==(4960,3507);im.verify()
    for tag,n in (("map",page-1),("chart",3)):
        for s in range(1,n+1,4):
            sheet=Image.new("RGB",(1440,880),"#E7ECE9");d=ImageDraw.Draw(sheet)
            for j in range(s,min(n+1,s+4)):
                with Image.open(images/f"{tag}{j:02d}_A4.png") as im:
                    im.thumbnail((692,405))
                    x=15+((j-s)%2)*715;y=19+((j-s)//2)*435
                    sheet.paste(im,(x,y+16));d.text((x,y),str(j),fill="#23372E")
            sheet.save(images/f"contact_{tag}_{s:02d}.png")
    save(out/"Контроль_PDF_PNG.json",dict(files=checks,map_pages=page-1,png_map_size=[3968,2806],
        chart_pages=3,png_chart_size=[4960,3507],preview_scales=["1280×720 / fit","A4 / 150 dpi"]))
    print("PDF and PNG:",page-1,"map pages and three charts.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("out","scratch"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();check(a.out,a.scratch)
