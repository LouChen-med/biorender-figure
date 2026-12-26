# %%
"""Assemble a Responder layout using only the supplied PNGs and optional antibody paths."""
import argparse
import base64
import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

# Original layer positions on a 672 by 504 point artboard.
slots = [
    ('DRG_19',317.36,41.91,112.78,29.36), ('DRG_18',319.69,41.07,114.89,25.13),
    ('DRG_17',316.31,54.16,106.23,22.39), ('DRG_16',240.06,50.78,130.31,84.69),
    ('Breast_anterior',102,109.31,314,379.38), ('Patient',398.42,122.83,251.16,278.34),
    ('Breast_tumor',215.58,307.04,88.83,81.91), ('DC_1',143,271.83,50,52.35),
    ('DC_2',296.5,338.87,27,28.28), ('T_cell_1',176.27,370.56,43.45,44.88),
    ('T_cell_4',299.23,377.74,29.54,30.51), ('T_cell_3',304.58,211.91,40.85,42.2),
    ('T_cell_2',228.83,290.43,24.32,25.12), ('NK_cell_1',235.52,375.52,44.96,44.96),
    ('NK_cell_2',191.39,323.39,29.21,29.21), ('Rimegepant_symbol',308.54,307.08,50.92,19.84)
]


def picture(key, path, x, y, w, h, flip=False):
    with Image.open(path) as im:
        if im.format != 'PNG':
            raise ValueError('Use transparent PNG for ' + key)
    data = base64.b64encode(path.read_bytes()).decode('ascii')
    opacity = {'Breast_anterior':0.86, 'Patient':0.66}.get(key, 1)
    scale = -1 if flip else 1
    return (f'<g id="{key}" opacity="{opacity}" transform="translate({x} {y}) scale({scale} 1)">'
            f'<image width="{w}" height="{h}" preserveAspectRatio="xMidYMid meet" '
            f'xlink:href="data:image/png;base64,{data}"/></g>')


# %%
def assemble(images, antibody_source):
    xml = ['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           'width="672pt" height="504pt" viewBox="0 0 672 504">',
           '<rect width="672" height="504" fill="#f4f8fc"/>']
    if 'DRG' in images:
        xml.append(picture('DRG',images['DRG'],110,41,210,94))
    for key,x,y,w,h in slots:
        if key.startswith('DRG_') and 'DRG' in images:
            continue
        role = key if key in images else re.sub(r'_\d+$','',key)
        xml.append(picture(key,images[role],x,y,w,h,key.startswith('DRG_')))
    if antibody_source:
        paths = [p for p in ET.parse(antibody_source).iter('{http://www.w3.org/2000/svg}path')
                 if p.get('id','').startswith('Anti-PD-1_')]
        if not paths:
            raise ValueError('No Anti-PD-1 paths in the supplied artwork')
        for p in paths:
            d = ' '.join(p.get('d').split())
            if not re.fullmatch(r'[a-zA-Z0-9 .,+-]+',d):
                raise ValueError('Invalid path')
            style = re.sub(r'clip-path:[^;]+;','',p.get('style',''))
            if 'url(' in style or '"' in style:
                raise ValueError('Use self-contained antibody paths')
            xml.append(f'<path style="{style}" d="{d}"/>')
    else:
        for i,(x,y,a) in enumerate([(374,360,-31),(356,398,-70),(388,394,97),(342,420,-31)]):
            xml.append(f'<g transform="translate({x} {y}) rotate({a})">')
            xml.append(picture(f'Antibody_{i}',images['Antibody'],-14,-15,28,30))
            xml.append('</g>')
    xml.append('''<g fill="none" stroke-linecap="round">
    <path d="M256 53c28 6 72 21 81 52c12 39-37 59-56 80c-13 28-17 93-16 132" stroke="#8f9399" stroke-width="4"/>
    <path d="M250 330L265 317 278 330" stroke="#8f9399" stroke-width="3.6"/>
    <path d="M258 323L273 309M258 309L273 323" stroke="#b93837" stroke-width="5"/>
    <path d="M175 156L217 134 251 75 262 61" stroke="#955750" stroke-width=".9"/>
    </g>
    <circle cx="262" cy="61" r="1.9" fill="#955750"/>
    <circle cx="497" cy="305" r="9" fill="#e37e83" opacity=".32"/>
    <circle cx="497" cy="305" r="4" fill="#cf434b" opacity=".82"/>''')
    for text,x,y,size,color,bold in [
            ('Responder',269.79,28.54,23,'142f40',True), ('Dorsal root ganglion',23.67,165.61,15,'8a4039',True),
            ('Rimegepant',310.78,290.07,19,'195c96',False), ('anti-PD-1',365.88,458.07,19,'195c96',False),
            ('DCs',135.42,336,15,'182c3b',False), ('T cells',121.47,398,15,'182c3b',False),
            ('NK cells',224.49,446,15,'182c3b',False)]:
        weight = 'bold' if bold else 'normal'
        xml.append(f'<text x="{x}" y="{y}" font-family="Arial" font-size="{size}" '
                   f'font-weight="{weight}" fill="#{color}">{text}</text>')
    return '\n'.join(xml+['</svg>'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--antibody-source',type=Path,help='Optional personal artwork with named Anti-PD-1 paths')
    args = parser.parse_args()
    with args.plan.open(encoding='utf-8-sig',newline='') as f:
        images = {r['role']:args.plan.parent/r['file'] for r in csv.DictReader(f)}
    svg = assemble(images,args.antibody_source)
    ET.fromstring(svg)
    with args.output.open('x',encoding='utf8') as out:
        out.write(svg)
    print(svg.count('<image '),'images,',svg.count('<text '),'editable text labels')
