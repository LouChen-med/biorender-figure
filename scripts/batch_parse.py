# %%
import argparse
import base64
import hashlib
import json
import math
import posixpath
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote_to_bytes
from zipfile import ZipFile

from PIL import Image

REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
PPT = '{http://schemas.openxmlformats.org/presentationml/2006/main}'


def relations(book, path):
    directory, name = posixpath.split(path)
    rel = ET.fromstring(book.read(f'{directory}/_rels/{name}.rels'))
    return {r.get('Id'): posixpath.normpath(posixpath.join(directory, r.get('Target'))).lstrip('/')
            for r in rel if r.get('TargetMode') != 'External'}


def save_media(folder, data, suffix):
    digest = hashlib.sha256(data).hexdigest()
    dest = folder / 'parse_media' / (digest + suffix)
    if not dest.exists():
        dest.write_bytes(data)
    return dest.relative_to(folder).as_posix()


def bio_svg(folder, obj):
    uri = obj.get('image', {}).get('url', '')
    if not uri.startswith('data:image/svg+xml'):
        return ''
    head, body = uri.split(',', 1)
    raw = unquote_to_bytes(body)
    if ';base64' in head:
        raw = base64.b64decode(raw)
    return save_media(folder, raw, '.svg')


def raster(folder, book, media):
    data = book.read(media)
    file = save_media(folder, data, Path(media).suffix.lower())
    with Image.open(BytesIO(data)) as im:
        box = im.convert('RGBA').getchannel('A').getbbox()
        side = max(box[2] - box[0], box[3] - box[1]) if box else 0
        return dict(file=file, sha=Path(file).stem, width=im.width, height=im.height, effective=side)


# %%
def descendants(objects):
    children = defaultdict(list)
    for obj in objects.values():
        if 'parent' in obj:
            children[obj['parent']['parentId']].append(obj)

    def visit(key):
        for child in children[key]:
            yield child
            yield from visit(child['id'])
    return visit


def describe(folder, tags, objects, visit):
    selected = tags.get('SELECTIONIDS', '')
    ids = re.findall(r'[\w-]+', selected)
    roots = [objects[key] for key in ids if key in objects]
    obj = roots[0] if len(ids) == len(roots) == 1 else {}
    items = [] if obj else roots.copy()
    for root in roots:
        items.extend(visit(root['id']))
    kind = 'unknown'
    if len(ids) > 1 or items or 'group' in obj:
        kind = 'group'
    elif obj:
        kind = next((key for key in ('image', 'text', 'path') if key in obj), 'unknown')
    nested_items = [dict(title=v.get('name', ''), asset=v.get('source', {}).get('id', ''),
                         native=bio_svg(folder, v), id=v['id']) for v in items if 'image' in v]
    return dict(kind=kind, bio_type=obj.get('type', ''), title=obj.get('name', ''),
                asset=obj.get('source', {}).get('id', ''), selection=selected, tagged=bool(tags),
                nested=[v['title'] for v in nested_items], nested_items=nested_items,
                text=any('text' in v for v in items), child_count=len(items), native=bio_svg(folder, obj))


# %%
def rect(transform, prefix=''):
    offset = transform.find('{*}' + ('chOff' if prefix else 'off'))
    extent = transform.find('{*}' + ('chExt' if prefix else 'ext'))
    return int(offset.get('x')), int(offset.get('y')), int(extent.get('cx')), int(extent.get('cy'))


def center(pic, parents, size):
    transform = pic.find('{*}spPr/{*}xfrm')
    if transform is None:
        return None, None
    x, y, w, h = rect(transform)
    x += w / 2
    y += h / 2
    for group in reversed(parents):
        tr = group.find('{*}grpSpPr/{*}xfrm')
        if tr is None:
            continue
        left, top, w, h = rect(tr)
        sx, sy, sw, sh = rect(tr, 'ch')
        dx = ((x - sx) / sw - .5) * w
        dy = ((y - sy) / sh - .5) * h
        if tr.get('flipH') in ('1', 'true'):
            dx = -dx
        if tr.get('flipV') in ('1', 'true'):
            dy = -dy
        angle = math.radians(int(tr.get('rot', 0)) / 60000)
        x = left + w / 2 + dx * math.cos(angle) - dy * math.sin(angle)
        y = top + h / 2 + dx * math.sin(angle) + dy * math.cos(angle)
    return x / size[0], y / size[1]


def pictures(tree, parents=()):
    for node in tree:
        if node.tag == PPT + 'pic':
            yield node, parents
        else:
            groups = parents + (node,) if node.tag == PPT + 'grpSp' else parents
            yield from pictures(node, groups)


# %%
def extract(book, path, page, size, folder, cache):
    slide = ET.fromstring(book.read(path))
    links = relations(book, path)
    tags, objects = {}, {}
    for rid, member in links.items():
        if '/tags/' in member:
            tags[rid] = {t.get('name'): t.get('val') for t in ET.fromstring(book.read(member))}
            if tags[rid].get('BIOJSON'):
                objects.update(json.loads(tags[rid].pop('BIOJSON'))['objects'])
    visit = descendants(objects)
    rows = []
    for no, (pic, parents) in enumerate(pictures(slide), 1):
        tag = pic.find('.//{*}tags')
        fields = tags[tag.get(REL + 'id')] if tag is not None else {}
        row = describe(folder, fields, objects, visit)
        blip = pic.find('{*}blipFill/{*}blip')
        media = links[blip.get(REL + 'embed')]
        if media not in cache:
            cache[media] = raster(folder, book, media)
        svg = blip.find('.//{*}svgBlip')
        if svg is not None:
            embedded = save_media(folder, book.read(links[svg.get(REL + 'embed')]), '.svg')
            row['ppt_svg'] = embedded
            row['native'] = row['native'] or embedded
        x, y = center(pic, parents, size)
        row.update(cache[media], page=page, no=no, media=media, x=x, y=y, ppt_group_depth=len(parents))
        rows.append(row)
    print(page, len(rows), dict(Counter(r['kind'] for r in rows)))
    return rows


def parse(path, folder, skip):
    folder.mkdir()
    (folder / 'parse_media').mkdir()
    cache, rows = {}, []
    with ZipFile(path) as book:
        root = ET.fromstring(book.read('ppt/presentation.xml'))
        links = relations(book, 'ppt/presentation.xml')
        dims = root.find('{*}sldSz')
        size = int(dims.get('cx')), int(dims.get('cy'))
        slides = root.findall('{*}sldIdLst/{*}sldId')
        for page, ref in enumerate(slides[skip:], 1):
            pictures_on_slide = extract(book, links[ref.get(REL + 'id')], page, size, folder, cache)
            for row in pictures_on_slide:
                row['ppt_page'] = page + skip
            rows.extend(pictures_on_slide)
    (folder / 'parse_items.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf8')
    print('pictures', len(rows), 'unique', len({r['sha'] for r in rows}), 'native', sum(bool(r['native']) for r in rows))
    return rows


# %%
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Parse pictures from BioRender Editable PPTX slides')
    parser.add_argument('pptx', type=Path)
    parser.add_argument('output', type=Path, help='New output directory')
    parser.add_argument('--skip', type=int, default=0, help='Number of leading slides to omit')
    args = parser.parse_args()
    parse(args.pptx, args.output, args.skip)
