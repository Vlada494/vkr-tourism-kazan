from pathlib import Path
src=Path(__file__).with_name('export.py').read_text(encoding='utf-8')
exec(compile(src[:src.index('# Приоритетный выпуск:')],str(Path(__file__).with_name('export.py')),'exec'))
previous_records=load(QA/'map_records.json')
exec(compile(src[src.index('# Равные площади секторов:'):src.index('R05=diagnosis(')],str(Path(__file__).with_name('export.py')),'exec'))
exec(next(line for line in src.splitlines()if line.startswith('R05=diagnosis(')))
updated={r['code']:r for r in records};dump(QA/'map_records.json',[updated.get(r['code'],r)for r in previous_records])
