"""Makes the papers again from their sources. First looks, then writes:

    python build.py            fills in every number and makes the papers in making/prod/stage, changes nothing else
    python build.py --go       the same, then puts them into docs/, writes README.md and makes the zip

The drawings and the wiring pictures are made by their own scripts first, see README.md in this folder."""
import pathlib, shutil, subprocess, sys
M = pathlib.Path(__file__).resolve().parent; P = M.parent; D = M / 'prod/docs'; O = M / 'prod/stage/docs'
def run(*a): print('>', *[pathlib.Path(x).name for x in a[:3]]); subprocess.run([sys.executable, '-X', 'utf8', *map(str, a)], cwd=D, check=True)
if O.exists(): shutil.rmtree(O)
shutil.copytree(P / 'docs', O)
run('fillin.py', O)
run('../partslist/make.py', 'parts-final.json', 'extra.json', O / 'parts-list.xlsx'); run('../partslist/fill.py', O / 'parts-list.xlsx')
run('sheets.py', 'values.json', O)
run(M / 'makepdf.py', O / 'SPEC.md', O / 'SPEC.pdf', 'Desk Buddy specification')
run(M / 'makepdf.py', O / 'BUILD-GUIDE.md', O / 'BUILD-GUIDE.pdf', 'Desk Buddy build guide')
run('../finish.py', M, P, *sys.argv[1:])
