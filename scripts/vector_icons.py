# %%
"""Trace authorized local icon variants, keeping originals and a digest per variant."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from trace_originals import trace


def run(root, colors, jobs):
    images = sorted(p for p in (root/'图标').glob('*/*/*') if p.suffix.lower() in ('.png','.jpg','.jpeg'))
    tasks = []
    for src in images:
        folder = src.parent/'矢量化'
        folder.mkdir(exist_ok=True)
        tasks.append((src, folder, colors))
    with ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(trace, tasks))
    print(len(images), 'icons,', results.count('created'), 'created,', results.count('cached'), 'cached,',
          results.count('transparent'), 'fully transparent skipped')


# %%
if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('root', type=Path)
    cli.add_argument('--colors', type=int, default=24)
    cli.add_argument('--jobs', type=int, default=6)
    args = cli.parse_args()
    run(args.root, args.colors, args.jobs)
