from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
import hashlib
base=Path('C:/Users/Vlada/Documents/Codex')
sources=[next(base.glob('2026-11-11/*/outputs/NIR3_LOCAL_STAGE2_4/*уточнённый.docx')),next(base.glob('2026-11-12/*/outputs/NIR3_P1_4_3/Раздел_4.3_НИР-3.docx'))]
for k,src in zip((42,43),sources):
 d=Document(src)
 lines=[str(src),hashlib.sha256(src.read_bytes()).hexdigest()]
 for i,p in enumerate(d.paragraphs):
  images=[d.part.related_parts[n.get(qn('r:embed'))].partname for n in p._p.xpath('.//a:blip')]
  lines.append(f'{i:03d} [{p.style.name}] {p.text} {images or ""}')
 for j,t in enumerate(d.tables):
  lines.append(f'TABLE {j}')
  for r in t.rows:
   lines.append(' | '.join(c.text for c in r.cells))
 lines.extend(f'{rel.reltype} {rel.target_ref}' for rel in d.part.rels.values() if rel.is_external)
 Path(f'work/source{k}.txt').write_text('\n'.join(lines),encoding='utf-8')
