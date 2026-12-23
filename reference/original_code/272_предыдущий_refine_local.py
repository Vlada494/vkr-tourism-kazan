from pathlib import Path
src=Path(__file__).with_name('export.py').read_text(encoding='utf-8')
exec(compile(src[:src.index('# Приоритетный выпуск:')],str(Path(__file__).with_name('export.py')),'exec'))
previous_records=load(QA/'map_records.json')
exec(compile(src[src.index('# Равные площади секторов:'):src.index("R05=diagnosis(")],str(Path(__file__).with_name('export.py')),'exec'))
line=next(line for line in src.splitlines()if line.startswith('R05=diagnosis('));exec(line)
exec(compile(src[src.index('# R04: ресурсы имеют'):src.index('# R07: улица как ориентир')],str(Path(__file__).with_name('export.py')),'exec'))
exec(compile(src[src.index("for code,ids,title in [('A08_"):src.index('# Готовые задачи используются')],str(Path(__file__).with_name('export.py')),'exec'))
exec(compile(src[src.index("for code,ext,title in [('R05_a'"):src.index('for code,paint in')],str(Path(__file__).with_name('export.py')),'exec'))
replace={r['code']:r for r in records}
dump(QA/'map_records.json',[replace.get(r['code'],r)for r in previous_records])
