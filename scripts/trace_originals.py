# %%
"""Trace flat-color original or independently licensed drawings to SVG paths."""
import argparse
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image

cv2.setNumThreads(1)


# %%
def trace(item):
    src, folder, colors = item
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    out = folder / f'{src.stem}-{digest}-{colors}.svg'
    if out.exists():
        return 'cached'
    rgba = Image.open(src).convert('RGBA')
    pixels = np.array(rgba)
    if not pixels[:,:,3].any():
        return 'transparent'
    rgb = rgba.convert('RGB').quantize(colors, dither=Image.Dither.NONE)
    palette = rgb.getpalette()
    mask = np.array(rgb)
    h, w = mask.shape
    paths = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">']
    for idx in np.unique(mask):
        alpha = pixels[:,:,3]
        region = np.uint8((mask == idx) & (alpha >= min(85, int(alpha.max()))))
        if not region.any():
            continue
        # Trace at double resolution; alternating loops preserve transparent holes.
        doubled = cv2.resize(region,None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST)
        contours, _ = cv2.findContours(doubled, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        shapes = []
        for contour in contours:
            points = cv2.approxPolyDP(contour, 0.65 if len(contour)<=8 else 1.0, True).reshape(-1,2)
            if len(points) < 3:
                continue
            shapes.append('M' + ' '.join(f'{x/2+.25:g},{y/2+.25:g}' for x,y in points) + 'Z')
        start = int(idx)*3
        color = bytes(palette[start:start+3]).hex()
        if shapes:
            opacity = np.median(alpha[region > 0]) / 255
            paths.append(f'<path fill="#{color}" stroke="#{color}" stroke-width=".55" stroke-linejoin="round" opacity="{opacity:.3f}" fill-rule="evenodd" d="{"".join(shapes)}"/>')
    if len(paths) == 1:
        raise ValueError('No vector area: ' + src.name)
    paths.append('</svg>')
    with out.open('x',encoding='utf8') as f:
        f.write('\n'.join(paths))
    return 'created'


# %%
if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('folder',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--colors',type=int,default=12)
    cli.add_argument('--jobs',type=int,default=min(8,os.cpu_count()))
    args = cli.parse_args()
    files = sorted(args.folder.glob('*.png'))
    start = perf_counter()
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(trace, [(src,args.output,args.colors) for src in files]))
    print(dict(jobs=args.jobs, inputs=len(files), created=results.count('created'),
               cached=results.count('cached'), seconds=round(perf_counter()-start,4)))
