from pathlib import Path
import json,sqlite3
from qgis.core import *
ROOT=Path('outputs/Оценки_туристского_опыта_Казани_2026-12-08');app=QgsApplication([],False);app.initQgis();proj=QgsProject.instance();dest=ROOT/'Туристский_опыт_Казань.gpkg'
for filename,key in [('Оценки_туристского_опыта_точки.geojson','experience_places'),('Оценки_по_ячейкам.geojson','experience_hex_summary')]:
 l=QgsVectorLayer(str(ROOT/filename),key,'ogr');assert l.isValid()
 opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.layerName=key;opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if dest.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
 r=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(dest),proj.transformContext(),opt);assert r[0]==QgsVectorFileWriter.NoError,r
rows=json.loads((ROOT/'Оценки_для_карты.json').read_text(encoding='utf-8'));db=sqlite3.connect(dest);keys=list(rows[0]);db.execute('DROP TABLE IF EXISTS experience_evidence');db.execute('CREATE TABLE experience_evidence ('+','.join('"'+k+'" TEXT' for k in keys)+')');db.executemany('INSERT INTO experience_evidence VALUES ('+','.join('?' for k in keys)+')',[[json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],(list,dict)) else str(r[k]) for k in keys] for r in rows]);db.execute("DELETE FROM gpkg_contents WHERE table_name='experience_evidence'");db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,description,srs_id) VALUES ('experience_evidence','attributes','experience_evidence','Quoted source evidence; author validation pending',NULL)");db.commit();assert db.execute('pragma integrity_check').fetchone()[0]=='ok';db.close();print('EXPERIENCE_GPKG_SAVED')
