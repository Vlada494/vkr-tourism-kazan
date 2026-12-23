from pathlib import Path
src=Path(__file__).with_name('assemble.py').read_text(encoding='utf-8')
exec(compile(src[:src.index('# Сверка первичной анкеты:')],str(Path(__file__).with_name('assemble.py')),'exec'))
R=sorted(R,key=lambda r:(0 if r['main']else 1,r['code']))
exec(compile(src[src.index("pdfmetrics.registerFont(TTFont('Arial'"):src.index("print('ASSEMBLED'")],str(Path(__file__).with_name('assemble.py')),'exec'))
print('Print and catalog rebuilt with final sources')
