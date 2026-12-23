"""Read the filled XLSX (using bundled openpyxl); write only manual inputs for evaluation."""
import argparse
from pathlib import Path
from openpyxl import load_workbook
from common import csv_out

def main(book,out):
    out.mkdir(parents=True,exist_ok=True)
    w=load_workbook(book,read_only=True,data_only=True)
    try:
        for tab,keys,file in (
            ("Разметка",("review_id","code","scope","object_id","quote","note"),"labels.csv"),
            ("Просмотрено",("review_id","completed"),"completed.csv"),
        ):
            it=w[tab].values;headers=next(it);ix=[headers.index(k) for k in keys]
            data=[{k:str(r[i]) if r[i] is not None else "" for i,k in zip(ix,keys)} for r in it]
            csv_out(out/file,[x for x in data if x["review_id"]],keys)
    finally:w.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--book",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();main(a.book,a.out)
