from pathlib import Path
src=Path(__file__).with_name('export.py').read_text(encoding='utf-8')
exec(compile(src[:src.index('# Приоритетный выпуск:')],str(Path(__file__).with_name('export.py')),'exec'))
old=load(QA/'map_records.json')
exec(compile(src[src.index('# Кингисепп: свой масштаб'):src.index('# Схема только до интерпретации')],str(Path(__file__).with_name('export.py')),'exec'))
replace={r['code']:r for r in records}
dump(QA/'map_records.json',[replace.get(r['code'],r)for r in old])
