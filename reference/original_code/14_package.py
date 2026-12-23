"""Archive the active maps, QGIS project, and inputs used by the pipeline."""
import argparse
import json
from pathlib import Path
import zipfile

from common import digest,save


def package(out):
    suffixes={".md",".json",".psv",".py",".ps1",".mjs",".csv",".gpkg",".qgz",".pdf",".png",".xlsx",".html"}
    manifest_path=out/"Манифест_SHA256.json"
    paths=[p for p in sorted(out.rglob("*")) if p.is_file() and p.suffix in suffixes
           and "__pycache__" not in p.parts and p!=manifest_path]
    manifest={p.relative_to(out).as_posix():digest(p) for p in paths}
    save(manifest_path,manifest)
    destination=out/"НИР-3_Т1–Т4.zip"
    temporary=destination.with_suffix(".partial")
    with zipfile.ZipFile(temporary,"w",zipfile.ZIP_DEFLATED,compresslevel=2) as archive:
        for path in paths:
            archive.write(path,path.relative_to(out).as_posix())
        archive.write(manifest_path,manifest_path.name)
    with zipfile.ZipFile(temporary) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist())=={*manifest,manifest_path.name}
        assert json.loads(archive.read(manifest_path.name))==manifest
    temporary.replace(destination)
    print(destination.name,destination.stat().st_size,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    package(parser.parse_args().out)
