"""Bundles the many small files (voice clips, frames of the robot turning) into two scripts, so the page makes few requests.
Run from the simulator folder after changing anything in voice/ or robot/:  python tools/pack.py"""
import base64, json, pathlib
out = pathlib.Path('packs'); out.mkdir(exist_ok=True)
for name, var, files in (('voice', 'CLIPS', sorted(pathlib.Path('voice').glob('*.mp3'))), ('robot', 'FRAMES', sorted(pathlib.Path('robot').glob('*_*[0-9].webp')))):
    data = {f.stem: base64.b64encode(f.read_bytes()).decode() for f in files}
    (out / f'{name}.js').write_text(f'window.{var}={json.dumps(data, separators=(",", ":"))};\n', 'utf-8')
    print(name, len(data), 'files', round((out / f'{name}.js').stat().st_size / 1e6, 2), 'MB')
