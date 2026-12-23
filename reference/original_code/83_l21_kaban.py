from pathlib import Path
import re,sys, json
import xml.etree.ElementTree as ET
from qgis.core import QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsProject,QgsVectorLayer,QgsFeatureRequest,QgsGeometry,QgsPointXY
from qgis.PyQt.QtGui import QImage,QPainter,QColor,QPen,QBrush,QFont,QPolygonF
from qgis.PyQt.QtCore import QPointF,Qt

a=QgsApplication([],False)
a.initQgis()
work=Path.cwd()/"work"
base=Path.home()/"Documents/Codex/2026-11-11/qgis-1-qgis-250-2-3/outputs/NIR-3-Completeness/01_QGIS/osm_full_context.gpkg"
water=QgsVectorLayer(str(base)+"|layername=water","water","ogr")
lake=next(water.getFeatures(QgsFeatureRequest().setFilterFid(1900))).geometry()
t=QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),water.crs(),QgsProject.instance())
b=lake.boundingBox()
b.grow(145)
width=950
height=round(width*b.height()/b.width())
def xy(p):
    return QPointF(width*(p.x()-b.xMinimum())/b.width(),height*(b.yMaximum()-p.y())/b.height())
def line(p,geom):
    for l in (geom.asMultiPolyline() if geom.isMultipart() else [geom.asPolyline()]):
        p.drawPolyline(QPolygonF([xy(v) for v in l]))
def draw_polygon(p, geom):
    for poly in geom.asMultiPolygon() if geom.isMultipart() else [geom.asPolygon()]:
        for ring in poly:
            p.drawPolygon(QPolygonF([xy(v) for v in ring]))

im=QImage(width,height,QImage.Format_RGB32)
im.fill(QColor("#fafafa"))
p=QPainter(im)
p.setRenderHint(QPainter.Antialiasing)
streets=QgsVectorLayer(str(base)+"|layername=streets","streets","ogr")
for f in streets.getFeatures(QgsFeatureRequest().setFilterRect(b)):
    if f["kind"]=="walk":
        continue
    p.setPen(QPen(QColor("#ababab"),3))
    line(p,f.geometry())
p.setPen(QPen(QColor("#88b8da"),1))
p.setBrush(QBrush(QColor("#bbdef2")))
draw_polygon(p,lake)
root=ET.parse(work/"l21_osm.osm").getroot()
nodes={n.get("id"):(float(n.get("lon")),float(n.get("lat"))) for n in root.findall("node")}
records=[]
for w in root.findall("way"):
    tags={z.get("k"):z.get("v") for z in w.findall("tag")}
    if tags.get("highway") not in {"path","pedestrian","footway","cycleway","steps","living_street","construction"}:
        continue
    refs=[n.get("ref") for n in w.findall("nd")]
    if len(refs)<2 or any(i not in nodes for i in refs):
        continue
    coords=[nodes[i] for i in refs]
    geom=QgsGeometry.fromPolylineXY([t.transform(QgsPointXY(*c)) for c in coords])
    if geom.distance(lake)>55 or geom.length()<17 or not geom.boundingBox().intersects(b):
        continue
    start,end=coords[0],coords[-1]
    records.append((w.get("id"),tags,round(geom.length()),round(geom.distance(lake),1),start,end,geom,coords,refs,w.get("version"),w.get("timestamp")))
records.sort(key=lambda r: -r[6].boundingBox().center().y())
for i,row in enumerate(records,1):
    _,tags,_,_,_,_,geom,*_=row
    col="#858585" if tags.get("highway")=="construction" else "#d43942" if tags.get("bridge") else "#445bbb"
    p.setPen(QPen(QColor(col),2))
    line(p,geom)
    if geom.length()>35:
        pos=xy(geom.interpolate(geom.length()*.50).asPoint())
        p.setPen(QPen(QColor("#382777"),1))
        p.setFont(QFont("Arial",11))
        p.drawText(pos,str(i))
for n,row in enumerate(records,1):
    print(n,*row[:6],sep=" | ")
p.end()
im.save(str(work/"l21_kaban_debug.png"))
with (work/"l21_kaban_choices.json").open("w",encoding="utf-8") as f:
    json.dump([{ "i":i,"way":r[0],"tags":r[1],"length":r[2],"dist":r[3],"coordinates":r[7],"nodes":r[8],"version":r[9],"timestamp":r[10]} for i,r in enumerate(records,1)],f,ensure_ascii=False)
