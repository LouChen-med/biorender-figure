# %%
"""Read-only local search or explicit extraction. No network or Office automation."""
import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'private.json'


def records(root):
    for index in sorted(root.glob('*.csv')):
        with index.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = set(reader.fieldnames or [])
            if not ({'类型', '编号', '来源链接'} <= fields or
                    {'kind', 'cat', 'file', 'sha256'} <= fields or
                    {'category', 'kind', 'title', 'address'} <= fields):
                continue
            for r in reader:
                def value(*keys):
                    return next((r[k] for k in keys if r.get(k)), '')

                yield dict(index=index.name, code=value('编号'), asset=value('素材ID', '来源素材ID'),
                           kind=value('类型', 'kind'), category=value('全部领域', '分类', 'cat', 'category'),
                           title=value('中文名称', '中文名'), english=value('英文名称', '英文名', 'title'),
                           url=value('BioRender详情', '来源链接', 'url', 'address'),
                           note=value('说明', 'notes'), keywords=value('keywords'),
                           page=value('全部页码', '页码'), status=value('状态', '质检状态'),
                           original=value('原图', '本地图片', 'file'), sha=value('SHA256', 'sha256'),
                           hd=value('同源大图', '同源高清图'), hd_sha=value('大图SHA256'),
                           svg=value('SVG', 'SVG描摹版', 'vector'), ai=value('AI', 'AI路径'),
                           potx=value('可编辑模板', 'potx'))

    db = root / 'catalog.sqlite'
    if db.is_file():
        connection = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)
        for cat, kind, title, address, words, notes in connection.execute('SELECT * FROM bookmarks'):
            yield dict(index=db.name, code='', asset='', kind=kind, category=cat, title='', english=title,
                       url=address, keywords=words, note=notes, original='')
        connection.close()


def search(root, args):
    query = args.query.casefold()
    hits = []
    seen = set()
    for item in records(root):
        if args.kind and item['kind'] != args.kind:
            continue
        text = ' '.join(item.values()).casefold()
        if not all(term in text for term in query.split()):
            continue
        key = item['original'] or (item['url'], item['english'], item['category'])
        if key in seen:
            continue
        seen.add(key)
        exact = any(query == item[k].casefold() for k in ('code', 'asset', 'title', 'english'))
        hits.append(((not exact, not item['original']), item))
    hits.sort(key=lambda pair: pair[0])
    plan = dict(query=args.query, total=len(hits), results=[row for _, row in hits[:args.limit]])
    data = json.dumps(plan, ensure_ascii=False, indent=2)
    if args.save:
        with args.save.open('x', encoding='utf-8') as stream:
            stream.write(data)
    print(data)


# %%
def extract(root, args):
    if args.plan:
        results = json.loads(args.plan.read_text(encoding='utf-8-sig'))['results']
        if not args.pick or not all(1 <= n <= len(results) for n in args.pick):
            raise ValueError('Select results with --pick 1 2 ... (one-based)')
        chosen = [results[n - 1] for n in args.pick]
        current = list(records(root))
        if any(row not in current for row in chosen):
            raise ValueError('Selection does not match the current local index')
    else:
        if args.pick or not args.id.strip():
            raise ValueError('Provide one exact ID. Use --pick only with --plan')
        chosen = [row for row in records(root)
                  if args.id in (row['code'], row['asset']) and row['original']]
        if len(chosen) != 1:
            raise ValueError(f'{len(chosen)} matches for {args.id}. Use search --save and extract --plan --pick')

    extensions = {'original': {'.png', '.jpg', '.jpeg'}, 'hd': {'.png', '.jpg', '.jpeg'},
                  'svg': {'.svg'}, 'ai': {'.ai'}, 'potx': {'.potx'}}
    files = []
    for row in chosen:
        source = (root / row.get(args.format, '')).resolve()
        if not source.is_relative_to(root) or source.suffix.lower() not in extensions[args.format]:
            raise ValueError(f"No local {args.format} for {row['english']} in this library")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        checksum = {'original': 'sha', 'hd': 'hd_sha'}.get(args.format)
        if checksum and row.get(checksum) and digest != row[checksum].lower():
            raise ValueError(f'Indexed checksum mismatch: {source.name}')
        files.append((source, digest))

    args.output.mkdir()
    exported = []
    for number, (source, digest) in enumerate(files, 1):
        dest = args.output / f'{number:03d}-{source.name}'
        with dest.open('xb') as stream:
            stream.write(source.read_bytes())
        if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Copy mismatch: {dest.name}')
        exported.append(dict(file=dest.name, sha256=digest, record=chosen[number-1]))
    (args.output / 'selection.json').write_text(json.dumps(exported, ensure_ascii=False, indent=2),
                                                encoding='utf-8')
    print('Extracted', len(exported), 'files to', args.output)


# %%
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    find = modes.add_parser('search', help='Search local indexes without copying media')
    find.add_argument('query')
    find.add_argument('--kind', help='Exact kind from the index, e.g. 图标 or 模板')
    find.add_argument('--limit', type=int, default=20)
    find.add_argument('--save', type=Path, help='Optionally save the displayed results as new JSON')
    get = modes.add_parser('extract', help='Extract a deck or copy explicit local selections')
    get.add_argument('output', type=Path, help='New directory in the chosen workspace')
    sources = get.add_mutually_exclusive_group(required=True)
    sources.add_argument('--deck', type=Path, help='Local PPTX or POTX')
    sources.add_argument('--plan', type=Path, help='Saved search results')
    sources.add_argument('--id', help='Unique local code or BioRender asset ID')
    get.add_argument('--pick', nargs='+', type=int, help='Result numbers starting at 1')
    get.add_argument('--format', choices=['original', 'hd', 'svg', 'ai', 'potx'], default='original')
    for mode in (find, get):
        mode.add_argument('--library', type=Path, help='Override the configured local library')
    args = parser.parse_args()
    if args.mode == 'extract' and args.deck:
        if args.pick or args.library or args.format != 'original':
            parser.error('--deck extracts embedded media directly. Do not combine with library options')
        from batch_parse import parse
        parse(args.deck, args.output, 0)
    else:
        library = args.library or Path(json.loads(CONFIG.read_text(encoding='utf-8-sig'))['library'])
        if args.mode == 'search':
            search(library.resolve(), args)
        else:
            extract(library.resolve(), args)
