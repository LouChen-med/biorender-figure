# %%
"""Collect authorized PNG/JPEG originals and simple picture assemblies from a PPTX."""
import argparse
import csv
import re
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile

from PIL import Image

from ppt_assets import NS, relationships


def filename(name):
    if (not name or name.endswith((" ", ".")) or PureWindowsPath(name).is_reserved()
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)):
        raise ValueError(f"Unsafe filename: {name!r}")
    return name


def pictures(book, part, media):
    links = relationships(book, part)
    tree = ET.fromstring(book.read(part)).find("p:cSld/p:spTree", NS)
    layers = []
    for pic in tree.iterfind(".//p:pic", NS):
        blip = pic.find("p:blipFill/a:blip", NS)
        target = links.get(blip.get("{%s}embed" % NS["r"]))
        if target in media:
            layers.append((target, pic, blip))
    missing = set(media) - {target for target, _, _ in layers}
    if missing:
        raise ValueError(f"{part} does not reference {sorted(missing)}")
    return tree, layers


# %%
def bounds(tree, pic, blip):
    shape = pic.find("p:spPr", NS)
    xfrm = shape.find("a:xfrm", NS)
    fill = pic.find("p:blipFill", NS)
    if pic not in tree or xfrm is None:
        raise ValueError("Expected an ungrouped picture with slide coordinates")
    if int(xfrm.get("rot", 0)) or any(xfrm.get(k, "0") not in ("0", "false") for k in ("flipH", "flipV")):
        raise ValueError("Rotated or flipped picture")
    for rect in fill.findall("a:srcRect", NS) + fill.findall("a:stretch/a:fillRect", NS):
        if any(int(v.rstrip("%")) for v in rect.attrib.values()):
            raise ValueError("Cropped or inset picture")
    if fill.find("a:tile", NS) is not None or shape.find("a:custGeom", NS) is not None:
        raise ValueError("Tiled picture or custom geometry")
    geometry = shape.find("a:prstGeom", NS)
    if geometry is not None and geometry.get("prst") != "rect":
        raise ValueError("Non-rectangular picture")
    line = shape.find("a:ln", NS)
    if line is not None and line.find("a:noFill", NS) is None and line.get("w") != "0":
        raise ValueError("Picture outline")
    if (any(node.tag != "{%s}extLst" % NS["a"] for node in blip)
            or blip.find(".//{*}svgBlip") is not None or shape.findall("a:effectLst/*", NS)
            or any(shape.find("a:" + tag, NS) is not None for tag in ("effectDag", "scene3d", "sp3d"))):
        raise ValueError("Picture effects or SVG replacement")
    pos = xfrm.find("a:off", NS)
    size = xfrm.find("a:ext", NS)
    return int(pos.get("x")), int(pos.get("y")), int(size.get("cx")), int(size.get("cy"))


def compose(tree, layers, originals):
    images = {key: Image.open(BytesIO(data)).convert("RGBA") for key, data in originals.items()}
    boxes = [(images[key], *bounds(tree, pic, blip)) for key, pic, blip in layers]
    scale = max(max(im.width / w, im.height / h) for im, x, y, w, h in boxes)
    left = min(x for _, x, y, w, h in boxes)
    top = min(y for _, x, y, w, h in boxes)
    right = max(x + w for _, x, y, w, h in boxes)
    bottom = max(y + h for _, x, y, w, h in boxes)
    canvas = Image.new("RGBA", (round((right - left) * scale), round((bottom - top) * scale)))
    for image, x, y, w, h in boxes:
        x0, y0 = round((x - left) * scale), round((y - top) * scale)
        x1, y1 = round((x + w - left) * scale), round((y + h - top) * scale)
        layer = image.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        canvas.alpha_composite(layer, (x0, y0))
    data = BytesIO()
    canvas.save(data, "PNG")
    return data.getvalue()


# %%
def collect(book, rows, root):
    presentation = "ppt/presentation.xml"
    order = relationships(book, presentation)
    ids = ET.fromstring(book.read(presentation)).findall("p:sldIdLst/p:sldId", NS)
    pages = {i: order[node.get("{%s}id" % NS["r"])] for i, node in enumerate(ids, 1)}
    for row in rows:
        category = root / "图标" / filename(row["category"])
        title = filename(row["title"])
        icon_dir = category / title
        media = row["media"].split("|")
        for key in media:
            if not key.startswith("ppt/media/") or not key.lower().endswith((".png", ".jpg", ".jpeg")):
                raise ValueError(f"Expected PNG or JPEG in ppt/media/: {key}")
            filename(key.removeprefix("ppt/media/"))
        tree, layers = pictures(book, pages[int(row["page"])], media)
        originals = {key: book.read(key) for key in media}
        if len(media) == 1:
            files = {icon_dir / (title + Path(media[0]).suffix): originals[media[0]]}
        else:
            files = {icon_dir / (title + ".png"): compose(tree, layers, originals)}
            folder = icon_dir / "组件"
            for key, data in originals.items():
                files[folder / Path(key).name] = data
        for path in files:
            if root not in path.resolve().parents:
                raise ValueError(f"Path outside output: {path}")
            if path.exists():
                raise FileExistsError(path)
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, metavar="SOURCE.pptx")
    cli.add_argument("plan", type=Path, metavar="PLAN.csv", help="category,title,media,page (1-based; join media with |)")
    cli.add_argument("output", type=Path, metavar="OUTPUT")
    args = cli.parse_args()
    with ZipFile(args.source) as book, args.plan.open(encoding="utf-8-sig", newline="") as plan:
        collect(book, csv.DictReader(plan), args.output.resolve())
