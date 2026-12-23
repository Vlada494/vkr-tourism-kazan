from pathlib import Path
import sys
import sqlite3
import json
from osgeo import ogr, osr

DATA=Path.home()/'Documents/Codex/2026-10-28/x20/work/nir3_review_maps/services'
sys.path.insert(0,str(DATA/'vendor'))
import osmium

ROOT=Path('outputs/NIR-3-Framework')
GIS=ROOT/'01_QGIS'
BASE=GIS/'osm_full_context.gpkg'
WORK=Path('work/framework')
BOX=(48.12,55.39,50.15,56.13)
HIGH={'motorway','trunk','primary','secondary','motorway_link','trunk_link','primary_link','secondary_link'}
STREET={'tertiary','tertiary_link','unclassified','residential','living_street','pedestrian','service','track','road'}
WALK={'footway','path','steps','cycleway','bridleway','corridor'}
CLOSED={'private','no','military'}


def reference(epsg):
    srs=osr.SpatialReference()
    srs.ImportFromEPSG(epsg)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return srs


def overlaps(g):
    left,right,bottom,top=g.GetEnvelope()
    return left<=BOX[2] and right>=BOX[0] and bottom<=BOX[3] and top>=BOX[1]


class Basemap(osmium.SimpleHandler):
    def __init__(self,db,existing=False):
        super().__init__()
        self.factory=osmium.geom.WKBFactory()
        self.layers={}
        self.seen={}
        self.transform=osr.CoordinateTransformation(reference(4326),reference(32639))
        for name in ('streets','waterways','water','green','settlement','buildings','closed','gates'):
            geom=ogr.wkbLineString if name in ('streets','waterways') else ogr.wkbPoint if name=='gates' else ogr.wkbMultiPolygon
            if existing:
                layer=db.GetLayerByName(name)
                self.seen[name]={f.GetField('osm_id') for f in layer}
                layer.ResetReading()
            else:
                layer=db.CreateLayer(name,reference(32639),geom)
                for key in ('osm_id','name','kind','bridge','foot','access'):
                    layer.CreateField(ogr.FieldDefn(key,ogr.OFTString))
                self.seen[name]=set()
            self.layers[name]=layer

    def write(self,layer,g,oid,tags,kind=''):
        if oid in self.seen[layer] or not overlaps(g):
            return
        if g.Transform(self.transform)!=0:
            raise RuntimeError(oid)
        l=self.layers[layer]
        item=ogr.Feature(l.GetLayerDefn())
        item.SetGeometry(g)
        for key,value in [('osm_id',oid),('name',tags.get('name:ru') or tags.get('name')),('kind',kind),
                          ('bridge',tags.get('bridge')),('foot',tags.get('foot')),('access',tags.get('access'))]:
            if value:
                item.SetField(key,value)
        assert l.CreateFeature(item)==0,(layer,oid)
        self.seen[layer].add(oid)

    def way(self,w):
        tags=w.tags
        road=tags.get('highway')
        kind='arterial' if road in HIGH else 'street' if road in STREET else 'walk' if road in WALK else None
        river=tags.get('waterway') in ('river','canal','stream')
        if not (kind or river):
            return
        if not any(n.location.valid() and BOX[0]-.04<=n.lon<=BOX[2]+.04 and BOX[1]-.04<=n.lat<=BOX[3]+.04 for n in w.nodes):
            return
        try:
            g=ogr.CreateGeometryFromWkb(bytes.fromhex(self.factory.create_linestring(w)))
        except (RuntimeError,ValueError):
            return
        oid='way/'+str(w.id)
        if kind:
            self.write('streets',g.Clone(),oid,tags,kind)
        if river:
            self.write('waterways',g,oid,tags,tags.get('waterway'))

    def node(self,n):
        tags=n.tags
        if tags.get('barrier') not in ('gate','lift_gate','swing_gate','kissing_gate','fence') or not (tags.get('foot') in CLOSED or tags.get('access') in CLOSED):
            return
        if not n.location.valid() or not (BOX[0]<=n.lon<=BOX[2] and BOX[1]<=n.lat<=BOX[3]):
            return
        g=ogr.Geometry(ogr.wkbPoint)
        g.AddPoint_2D(n.lon,n.lat)
        self.write('gates',g,'node/'+str(n.id),tags,tags.get('barrier'))

    def area(self,a):
        tags=a.tags
        land=tags.get('landuse')
        natural=tags.get('natural')
        options=[]
        if natural=='water' or land in ('reservoir','basin') or tags.get('waterway')=='riverbank':
            options.append(('water',tags.get('water') or tags.get('waterway') or land or 'water',0))
        if tags.get('leisure') in ('park','garden','nature_reserve','recreation_ground') or natural in ('wood','wetland','scrub','grassland') or land in ('forest','meadow','village_green','recreation_ground'):
            options.append(('green',natural or land or tags.get('leisure'),.00000004))
        if land in ('residential','commercial','retail','industrial','railway','construction'):
            options.append(('settlement',land,.00000010))
        if tags.get('building') not in (None,'no'):
            options.append(('buildings',tags.get('building'),0))
        if land=='military' or tags.get('military') or (tags.get('access') in CLOSED or tags.get('foot') in CLOSED) and tags.get('building') in (None,'no'):
            options.append(('closed',land or tags.get('leisure') or 'restriction',0))
        if not options:
            return
        try:
            g=ogr.CreateGeometryFromWkb(bytes.fromhex(self.factory.create_multipolygon(a)))
        except (RuntimeError,ValueError):
            return
        if not g or not overlaps(g):
            return
        oid=('way/' if a.from_way() else 'relation/')+str(a.orig_id())
        size=g.GetArea()
        for layer,kind,cut in options:
            if size>cut:
                self.write(layer,g.Clone(),oid,tags,kind)


def main():
    GIS.mkdir(parents=True,exist_ok=True)
    existing=BASE.exists()
    driver=ogr.GetDriverByName('GPKG')
    db=driver.Open(str(BASE.resolve()),1) if existing else driver.CreateDataSource(str(BASE.resolve()))
    handler=Basemap(db,existing)
    db.StartTransaction()
    source=DATA/'tatarstan_republic.osm.pbf'
    if not existing:
        handler.apply_file(str(source),locations=True,idx='flex_mem')
    for path in sorted(WORK.glob('*_republic.osm.pbf')):
        handler.apply_file(str(path),locations=True,idx='flex_mem')
    if (WORK/'volga_osm.json').exists():
        for item in json.loads((WORK/'volga_osm.json').read_text(encoding='utf-8')):
            g=ogr.ForceToMultiPolygon(ogr.CreateGeometryFromJson(json.dumps(item['geojson'])))
            handler.write('water',g,'relation/'+str(item['osm_id']),{'name':item['name']},'reservoir')
    db.CommitTransaction()
    for name,layer in handler.layers.items():
        n=layer.GetFeatureCount()
        assert n>0,(name,n)
        print(name,n,flush=True)
    db=None
    with sqlite3.connect(BASE) as d:
        d.execute('create index if not exists streets_osm_id on streets(osm_id)')


if __name__=='__main__':
    main()
