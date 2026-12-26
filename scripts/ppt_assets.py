# %%
"""Index PPTX media privately, then bind selected originals into an SVG layout."""
import argparse
import base64
import hashlib
import html
import io
import json
import posixpath
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

NS = dict(p="http://schemas.openxmlformats.org/presentationml/2006/main",
          a="http://schemas.openxmlformats.org/drawingml/2006/main",
          r="http://schemas.openxmlformats.org/officeDocument/2006/relationships")
SVG = "http://www.w3.org/2000/svg"
LINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", LINK)


def relationships(book, part):
    folder, name = posixpath.split(part)
    file = posixpath.join(folder, "_rels", name + ".rels")
    return {r.get("Id"): posixpath.normpath(posixpath.join(folder, r.get("Target"))).lstrip("/")
            for r in ET.fromstring(book.read(file)) if r.get("TargetMode") != "External"}


def as_uri(kind, data):
    return "data:image/" + kind + ";base64," + base64.b64encode(data).decode("ascii")


def identify(data):
    return hashlib.sha256(data).hexdigest()


# %%
def index(book, prefix):
    assets = {}
    thumbs = {}
    presentation = "ppt/presentation.xml"
    order = relationships(book, presentation)
    slides = ET.fromstring(book.read(presentation)).findall("p:sldIdLst/p:sldId", NS)
    pictures = 0
    skipped = []
    for page, slide in enumerate(slides, 1):
        part = order[slide.get("{%s}id" % NS["r"])]
        links = relationships(book, part)
        root = ET.fromstring(book.read(part))
        parent = {child: node for node in root.iter() for child in node}
        for picture in root.iterfind(".//p:pic", NS):
            meta = picture.find("p:nvPicPr/p:cNvPr", NS)
            blip = picture.find("p:blipFill/a:blip", NS)
            target = links.get(blip.get("{%s}embed" % NS["r"]), "")
            if not target.lower().endswith((".png", ".jpg", ".jpeg")):
                skipped.append([page, meta.get("id"), target or "external"])
                continue
            data = book.read(target)
            digest = identify(data)
            key = digest[:16]
            if key not in assets:
                with Image.open(io.BytesIO(data)) as im:
                    w, h = im.size
                    thumb = im.convert("RGBA")
                    thumb.thumbnail((136, 116), Image.Resampling.LANCZOS)
                    stream = io.BytesIO()
                    thumb.save(stream, "PNG")
                    thumbs[key] = as_uri("png", stream.getvalue())
                assets[key] = dict(media=target, sha256=digest, px=[w, h], uses=[])
            group = parent[picture]
            groups = []
            while group.tag == "{%s}grpSp" % NS["p"]:
                groups.append(group.find("p:nvGrpSpPr/p:cNvPr", NS).get("id"))
                group = parent[group]
            transform = picture.find("p:spPr/a:xfrm", NS)
            crop = picture.find("p:blipFill/a:srcRect", NS)
            assets[key]["uses"].append(dict(slide=page, shape=meta.get("id"),
                name=meta.get("name"), alt=meta.get("descr"), groups=groups[::-1],
                crop=crop.attrib if crop is not None else {},
                xfrm=ET.tostring(transform, encoding="unicode") if transform is not None else "",
                native_svg=blip.find(".//{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip") is not None))
            pictures += 1
    report = dict(slides=len(slides), pictures=pictures, unique=len(assets), skipped=skipped)
    print(json.dumps(report, ensure_ascii=False))
    with prefix.with_suffix(".json").open("x", encoding="utf8") as f:
        json.dump(dict(report=report, assets=assets), f, ensure_ascii=False, indent=2)

    cards = []
    for key, obj in assets.items():
        uses = obj["uses"]
        locations = " ".join("P%s.%s" % (u["slide"], u["shape"]) for u in uses)
        words = " ".join(sorted({str(u["name"]) + " " + str(u["alt"]) for u in uses}))
        flags = " · 检查组合/裁剪" if any(u["groups"] or u["crop"] for u in uses) else ""
        cards.append(f'<article data-q="{html.escape(locations+" "+words+" "+key)}">'
                     f'<img loading="lazy" src="{thumbs[key]}"><code>{key}</code>'
                     f'<div>{obj["px"][0]} × {obj["px"][1]} px · {len(uses)} 处{flags}</div>'
                     f'<details><summary>{locations.split()[0]}</summary>{locations}</details></article>')
    with prefix.with_suffix(".html").open("x", encoding="utf8") as f:
        f.write("""<!doctype html><html lang="zh"><meta charset="UTF-8"><title>PPT 素材索引</title>
<style>body{font:14px system-ui;color:#213948;background:#f4f7f8;margin:0}
header{position:sticky;top:0;padding:20px;background:#153d48;color:white;font-size:17px}
input{margin-left:24px;padding:9px 12px;width:32%;border:none;border-radius:5px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(185px,1fr));gap:12px;padding:20px}
article{padding:14px;background:white;border-radius:8px;line-height:1.7;overflow-wrap:anywhere}
img{display:block;margin:auto;width:136px;height:116px;object-fit:contain}
code{color:#007874;user-select:all}summary{cursor:pointer}</style>""")
        f.write(f'<header>{len(slides)} 页 · {pictures} 次图片引用 · {len(assets)} 张去重原图'
                '<input id="q" placeholder="P2. 查第 2 页，或输入素材键、原名称"><output></output></header>')
        f.write("<main>" + "".join(cards) + """</main><script>
const q=document.querySelector('input'), cards=[...document.querySelectorAll('article')];
q.oninput=()=>{let count=0;for(const c of cards){
c.hidden=!c.dataset.q.toLowerCase().includes(q.value.trim().toLowerCase());if(!c.hidden)count++}
document.querySelector('output').textContent='  '+count+' 项'}</script></html>""")


# %%
def bind(records, layout, output):
    root = ET.parse(layout).getroot()
    vb = list(map(float, root.get("viewBox").replace(",", " ").split()))
    units_per_in = vb[2] * 25.4 / float(root.get("width").removesuffix("mm"))
    used = []
    for node in root.iter("{%s}image" % SVG):
        key = node.attrib.pop("data-ppt")
        book, rec = records[key]
        data = book.read(rec["media"])
        if identify(data) != rec["sha256"]:
            raise ValueError("PPTX changed, rebuild the index: " + key)
        kind = "png" if rec["media"].lower().endswith(".png") else "jpeg"
        node.attrib.pop("href", None)
        node.set("{%s}href" % LINK, as_uri(kind, data))
        node.set("preserveAspectRatio", "xMidYMid meet")
        w, h = rec["px"]
        ppi = max(w / float(node.get("width")), h / float(node.get("height"))) * units_per_in
        used.append([key, round(ppi)])
    with output.open("xb") as f:
        ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=True)
    print(json.dumps(dict(image_count=len(used), source_ppi_before_transforms=used)))


# %%
if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    actions = cli.add_subparsers(dest="action", required=True)
    for name, args in [("index", ["pptx", "prefix"]), ("bind", ["pptx", "catalog", "layout", "output"])]:
        action = actions.add_parser(name)
        for arg in args:
            action.add_argument(arg, type=Path)
        if name == "bind":
            action.add_argument("--also", nargs=2, action="append", type=Path, default=[], metavar=("PPTX", "CATALOG"))
    args = cli.parse_args()
    if args.action == "index":
        with ZipFile(args.pptx) as ppt:
            index(ppt, args.prefix)
    else:
        with ExitStack() as stack:
            records = {}
            for deck, catalog in [(args.pptx, args.catalog), *args.also]:
                book = stack.enter_context(ZipFile(deck))
                assets = json.loads(catalog.read_text(encoding="utf8"))["assets"]
                for key, rec in assets.items():
                    records.setdefault(key, (book, rec))
            bind(records, args.layout, args.output)
