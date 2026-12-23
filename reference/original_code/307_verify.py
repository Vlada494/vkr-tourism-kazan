"""Сверка выгруженного Excel, исходной анкеты и связей комплекта."""
import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_from_string
from sources import PACKAGE, DATA, file
from survey import GROUPS

expected = json.loads((DATA/"tables.json").read_text("utf-8"))["sheets"]
output = PACKAGE/"Л1_Локальные_данные.xlsx"
with ZipFile(output) as archive:
    assert archive.testzip() is None

book = load_workbook(output, read_only=False, data_only=False)
assert book.sheetnames == list(expected)
assert len(book.sheetnames) == 19
for name, rows in expected.items():
    sheet = book[name]
    assert sheet.freeze_panes == "A2", name
    assert len(sheet.tables) >= 1, name
    for excel_row, expected_row in zip(sheet.values, rows, strict=True):
        actual = list(excel_row[:len(expected_row)])
        assert all(
            (a in ("",None) if b in ("",None) else abs(a-b)<1e-12 if isinstance(b,float) else a==b)
            for a,b in zip(actual,expected_row,strict=True)
        ), (name, actual, expected_row)

original = load_workbook(file("S01"),read_only=False,data_only=True).active
lookup = {}
for r in range(2,76):
    target=book["02_Участники"]
    rid,sid,row,group=[target.cell(r,i).value for i in range(1,5)]
    assert sid==str(original[f"A{r}"].value) and row==r
    assert group==GROUPS[original[f"E{r}"].value]
    lookup[rid]=(r,group)
answers=list(book["14_Ответы_и_статусы"].values)[1:]
assert all(r[5] in (None,"[значение исключено]") for r in answers if r[2] in ("Q_G","Q_BW"))
evidence=list(book["04_Опрос_свидетельства"].values)[1:]
redacted = Counter()
for e in evidence:
    rid, group, addr, fragment = e[1],e[2],e[4],e[6]
    assert lookup[rid]==(coordinate_from_string(addr)[1],group)
    if "[номер изъят]" in fragment or "[адрес изъят]" in fragment or "[контакт изъят]" in fragment:
        redacted[addr]+=1
    else:
        assert fragment in str(original[addr].value), (addr,fragment)

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets=set()
        self.ids=set()

    def handle_starttag(self, tag, attrs):
        for key,val in attrs:
            if key in ("src","href"):
                self.targets.add(val)
            if key=="id":
                self.ids.add(val)

links=Links()
links.feed((PACKAGE/"Л1_Отчёт.html").read_text("utf-8"))
for target in links.targets:
    if target.startswith("#"):
        assert target[1:] in links.ids
    else:
        assert (PACKAGE/target).is_file(), target

print(f"Проверены {len(book.sheetnames)} листов и {len(evidence)} фрагментов Excel. "
      f"Ячейки с изъятиями сверяются по локатору. "
      f"Проверены {len(links.targets)} локальных ссылок HTML.")
