# %%
"""Local project-spanning bookmark + original artwork register. No HTTP requests."""
import argparse
import csv
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

CONFIG = Path(__file__).resolve().parents[1] / 'private.json'


def setup(args):
    url = urlsplit(args.folder_url)
    prefix = '/gallery/illustrations/folder/'
    key = url.path.removeprefix(prefix)
    if url.scheme != 'https' or url.netloc != 'app.biorender.com' or len(key) != 24 or not url.path.startswith(prefix):
        raise ValueError('Open a personal folder, not a share link')
    int(key, 16)
    if args.folder in ('My files', 'Shared with me', 'Public'):
        raise ValueError('Select a dedicated private folder')
    config = dict(folder=args.folder, folderId=key, owner=args.owner, library=str(args.library.resolve()))
    with CONFIG.open('x', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


# %%
def catalogue(args):
    root = args.stage or Path(json.loads(CONFIG.read_text(encoding='utf8'))['library'])
    if args.stage and (Path.cwd()/'tmp').resolve() not in root.resolve().parents:
        raise ValueError('Stage must be under project tmp')
    dbfile = (root / 'catalog.sqlite').resolve()
    if args.action == 'add':
        db = sqlite3.connect(dbfile)
        db.execute('CREATE TABLE IF NOT EXISTS bookmarks (category TEXT, kind TEXT, title TEXT, address TEXT, keywords TEXT, notes TEXT, UNIQUE(category,kind,title,address,keywords,notes))')
    if args.action == 'add':
        with args.csv.open(encoding='utf-8-sig', newline='') as f, db:
            rows = csv.DictReader(f)
            for row in rows:
                url = urlsplit(row['address'])
                if url.scheme and (url.scheme != 'https' or url.hostname not in ('biorender.com','www.biorender.com','app.biorender.com')):
                    raise ValueError('Use a BioRender bookmark or a local relative artwork path')
                if url.username or url.fragment or (url.query and (set(parse_qs(url.query,keep_blank_values=True)) != {'q'} or url.path != '/library')):
                    raise ValueError('Bookmark must be clean')
                if not url.scheme and (url.netloc or root.resolve() not in (root / row['address']).resolve().parents):
                    raise ValueError('Target outside library')
                db.execute('INSERT OR IGNORE INTO bookmarks VALUES (:category,:kind,:title,:address,:keywords,:notes)', row)
        print('Added', db.total_changes)
    else:
        db = sqlite3.connect(dbfile.as_uri()+'?mode=ro', uri=True)
    records = db.execute('SELECT * FROM bookmarks ORDER BY category,kind,title').fetchall()
    db.close()
    if args.action == 'find':
        matches = [r for r in records if all(w in ' '.join(r).casefold() for w in args.words.casefold().split())]
        print(json.dumps(matches[:args.limit], ensure_ascii=False, indent=2))
        print(len(matches), 'matches')
    if args.action == 'view':
        if Path(args.name).name != args.name or not args.name.endswith('.html'):
            raise ValueError('Expected an HTML basename')
        template = Path(__file__).resolve().parents[1] / 'references' / 'catalog.html'
        rows = json.dumps(records, ensure_ascii=False).replace('<', r'\u003c')
        with (root / args.name).open('x', encoding='utf8') as f:
            f.write(template.read_text(encoding='utf8').replace('/*CATALOG*/[]', rows))
        print(len(records), 'entries')


# %%
if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--stage',type=Path, help='Isolated build directory')
    actions = cli.add_subparsers(dest='action', required=True)
    new = actions.add_parser('setup')
    new.add_argument('folder_url')
    new.add_argument('folder')
    new.add_argument('owner')
    new.add_argument('library', type=Path)
    actions.add_parser('add').add_argument('csv', type=Path)
    query = actions.add_parser('find')
    query.add_argument('words')
    query.add_argument('--limit', type=int, default=8)
    actions.add_parser('view').add_argument('name')
    options = cli.parse_args()
    if options.action == 'setup':
        setup(options)
    else:
        catalogue(options)