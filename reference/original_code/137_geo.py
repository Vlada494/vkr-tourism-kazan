"""Read and write the original grid and evidence geometries through PyQGIS."""
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from qgis.PyQt.QtCore import QVariant
from qgis.core import (NULL,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsField,QgsGeometry,
                       QgsProject,QgsVectorFileWriter,QgsVectorLayer)
from shapely import from_wkb, make_valid
from shapely.geometry import MultiLineString,MultiPoint,MultiPolygon,box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from model import OLD_DB,P1P4

CRS=QgsCoordinateReferenceSystem('EPSG:32639')
GEOM_TYPES={'point':'MultiPoint','line':'MultiLineString','area':'MultiPolygon'}


def layer(db, name):
    obj=QgsVectorLayer(f'{db}|layername={name}',name,'ogr')
    if not obj.isValid():
        raise ValueError((str(db),name))
    return obj


def fields(feature):
    return {key:None if value==NULL else value for key,value in zip(feature.fields().names(),feature.attributes())}


def geo_reader(v):
    transform=QgsCoordinateTransform(v.crs(),CRS,QgsProject.instance()) if v.crs()!=CRS else None
    def read(feature):
        g=feature.geometry()
        if g.isNull() or g.isEmpty():
            return None
        if transform:
            g.transform(transform)
        return from_wkb(bytes(g.asWkb()))
    return read


def input_projects(work):
    with ZipFile(P1P4) as z:
        qgz=next(n for n in z.namelist() if n.endswith('.qgz'))
        p=work/'Пространственные_источники.qgz'
        p.write_bytes(z.read(qgz))
    project=QgsProject.instance()
    assert project.read(str(p))
    paths={}
    for v in project.mapLayers().values():
        if v.isValid() and '|layername=' in v.source():
            db, info=v.source().split('|layername=',1)
            paths[info.split('|')[0]]=Path(db)
    return paths


def family(g):
    t=g.geom_type if g is not None else ''
    return 'point' if 'Point' in t else 'line' if 'LineString' in t else 'area' if 'Polygon' in t else ''


def normalize_geometry(g, kind):
    if g is None or g.is_empty:
        return None
    if not g.is_valid:
        g=make_valid(g)
    if g.geom_type=='GeometryCollection':
        accepted=[x for x in g.geoms if family(x)==kind]
        if not accepted:
            return None
        g=unary_union(accepted)
    return g if family(g)==kind and not g.is_empty else None


class Grid:
    def __init__(self):
        self.layer=layer(OLD_DB,'hex_250_types')
        self.features={f['hex_id']:f for f in self.layer.getFeatures()}
        self.keys=list(self.features)
        read=geo_reader(self.layer)
        self.geom={key:read(f) for key,f in self.features.items()}
        self.index=STRtree(list(self.geom.values()))
        self.diagnostics={key:fields(f) for key,f in self.features.items()}
        assert len(self.keys)==len(set(self.keys))==11572 and self.layer.crs()==CRS

    def intersect(self,g):
        kind=family(g)
        if not kind:
            return {}
        hits={}
        for i in self.index.query(g,predicate='intersects'):
            key=self.keys[int(i)]
            cell=self.geom[key]
            if kind=='point':
                hits[key]=(1,'точка')
            else:
                section=cell.intersection(g)
                measure=section.area if kind=='area' else section.length
                if measure>.01:
                    hits[key]=(round(measure,3),'м²' if kind=='area' else 'м')
        # Deterministic assignment of a point exactly on a shared boundary.
        if kind=='point' and len(hits)>1 and g.geom_type=='Point':
            return {min(hits):hits[min(hits)]}
        return hits


def qgs_geom(g):
    if g is None:
        return None
    if g.geom_type=='Polygon':
        g=MultiPolygon([g])
    elif g.geom_type=='LineString':
        g=MultiLineString([g])
    elif g.geom_type=='Point':
        g=MultiPoint([g])
    result=QgsGeometry()
    result.fromWkb(bytes(g.wkb))
    return result


def partition(g,n):
    if n==1:
        return [g]
    x0,y0,x1,y1=g.bounds
    cuts=[x0]
    for i in range(1,n):
        lo,hi=x0,x1
        for _ in range(34):
            mid=(lo+hi)/2
            if g.intersection(box(x0-1,y0-1,mid,y1+1)).area<g.area*i/n:
                lo=mid
            else:
                hi=mid
        cuts.append((lo+hi)/2)
    cuts.append(x1)
    parts=[normalize_geometry(g.intersection(box(a,y0-1,b,y1+1)),'area') for a,b in zip(cuts,cuts[1:])]
    assert all(p is not None for p in parts)
    assert abs(sum(p.area for p in parts)-g.area)<.001
    return parts


def write_layer(db, name, geom_type, rows, geometries=None, int_fields=(), float_fields=(), schema=None):
    attributes=list(schema or dict.fromkeys(k for row in rows for k in row))
    def field_type(key):
        values=[r[key] for r in rows if r.get(key) is not None]
        if key in int_fields or (values and all(isinstance(v,int) for v in values)):
            return QVariant.Int
        if key in float_fields or (values and all(isinstance(v,(int,float)) for v in values)):
            return QVariant.Double
        return QVariant.String
    mem=QgsVectorLayer((geom_type+'?crs=EPSG:32639') if geom_type!='None' else 'None',name,'memory')
    provider=mem.dataProvider()
    types=[field_type(k) for k in attributes]
    assert provider.addAttributes([QgsField(k,t) for k,t in zip(attributes,types)]),name
    mem.updateFields()
    fs=[]
    if geometries is None:
        geometries=[None]*len(rows)
    for row,g in zip(rows,geometries,strict=True):
        f=QgsFeature(mem.fields())
        f.setAttributes([row.get(k) for k in attributes])
        if g is not None:
            f.setGeometry(g if isinstance(g,QgsGeometry) else qgs_geom(g))
        fs.append(f)
    assert provider.addFeatures(fs)[0],name
    save(db,mem,name)


def save(db,v,name):
    options=QgsVectorFileWriter.SaveVectorOptions()
    options.driverName='GPKG'
    options.layerName=name
    if db.exists():
        options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    result=QgsVectorFileWriter.writeAsVectorFormatV3(v,str(db),QgsProject.instance().transformContext(),options)
    assert result[0]==QgsVectorFileWriter.NoError,result
