# %%
"""Build a local thumbnail browser from classified media, without network access."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from PIL import Image


def origin(path):
    url_file = path.with_suffix('.url')
    if not url_file.is_file():
        return ''
    url = next(s[4:] for s in url_file.read_text(encoding='utf-8-sig').splitlines() if s.startswith('URL='))
    u = urlsplit(url)
    if u.scheme != 'https' or u.hostname not in ('www.biorender.com', 'app.biorender.com', 'biorender.com') or u.username:
        raise ValueError(url_file)
    return url


def components(potx):
    folder = potx.parent / (potx.stem + ' · 组件')
    with ZipFile(potx) as book:
        for member in book.namelist():
            path = Path(member)
            if path.parent.as_posix() != 'ppt/media' or path.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
                continue
            folder.mkdir(exist_ok=True)
            dest = folder / path.name
            data = book.read(member)
            if dest.exists() and dest.read_bytes() == data:
                continue
            with dest.open('xb') as f:
                f.write(data)


# %%
def build(root, name, extract):
    rows = []
    for kind in ('图标', '模板'):
        pattern = '*/*/*' if kind == '图标' else '*/*'
        for path in sorted((root / kind).glob(pattern)):
            if path.suffix.lower() not in ('.png', '.jpg', '.jpeg'):
                continue
            potx = path.with_suffix('.potx')
            if kind == '模板' and extract:
                components(potx)
            stem = path.stem
            folder = path.parent / ('组件' if kind=='图标' else stem + ' · 组件')
            children = sorted(p for p in folder.glob('*') if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
            main = path.relative_to(root).as_posix()
            url = origin(path)
            if not url and kind == '图标':
                url = origin(path.parent / (path.parent.name + '.png'))
            for file in [path] + children:
                top = file == path
                with Image.open(file) as im:
                    w, h = im.size
                    im.verify()
                digest = hashlib.sha256(file.read_bytes()).hexdigest()
                vector = next((p.relative_to(root).as_posix() for p in (file.parent/'矢量化').glob('*.svg')
                               if p.name.startswith(file.stem+'-'+digest[:16]+'-')), '')
                rows.append(dict(kind=kind if top else kind+'组件', cat=path.relative_to(root).parts[1],
                    title=stem if top else file.stem, cn=stem if top else file.stem, source=path.name,
                    file=file.relative_to(root).as_posix(), width=w, height=h, page='', no='', url=url,
                    how='本地原图' if top else '独立组件', note='', code='', keyword=stem,
                    potx=potx.relative_to(root).as_posix() if top and potx.is_file() else '',
                    parents=[] if top else [main],
                    children=[p.relative_to(root).as_posix() for p in children] if top else [],
                    sha256=digest,vector=vector))
    view = Path(__file__).resolve().parents[1] / 'references' / 'offline.html'
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<',r'\u003c')
    html = view.read_text(encoding='utf-8').replace('__DATA__', data)
    html = html.replace('图库匹配清单.csv', name+'.csv')
    if not (root/'素材总库.html').is_file():
        html = html.replace('<a href="素材总库.html">原书签库 ↗</a>', '')
    with (root/(name+'.csv')).open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['kind','cat','title','file','potx','vector','width','height','url','sha256'], extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    with (root/(name+'.html')).open('x', encoding='utf-8') as f:
        f.write(html)
    print(len(rows), 'local files')


# %%
if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('root', type=Path)
    cli.add_argument('--name', default='独立图库')
    cli.add_argument('--components', action='store_true', help='Also save permitted embedded PNG/JPEG media from POTX files.')
    args = cli.parse_args()
    if not args.name.replace('-', '').replace('_', '').isalnum():
        cli.error('Use a simple output basename')
    build(args.root, args.name, args.components)
