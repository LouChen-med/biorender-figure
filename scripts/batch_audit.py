# %%
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


# %%
def audit(slides, items, min_side):
    by_page = defaultdict(list)
    media = defaultdict(list)
    for row in items:
        by_page[row["page"]].append(row)
        media[row["sha"]].append([row["page"], row["no"]])

    pages = []
    for slide in slides:
        page = slide["page"]
        rows = by_page.get(page, [])
        kinds = Counter(r["kind"] for r in rows)

        nested = [dict(parent=r["no"], asset=i["asset"], title=i["title"])
                  for r in rows for i in r["nested_items"]]
        raster = [[r["no"], r["width"], r["height"], r["effective"]]
                  for r in rows if r["kind"] == "image" or r["nested_items"]]
        result = dict(
            page=page, category=slide["cat"], title=slide["title"],
            pictures=len(rows), kinds=dict(kinds),
            group_nos=[r["no"] for r in rows if r["kind"] == "group"],
            unknown_nos=[r["no"] for r in rows if r["kind"] == "unknown"],
            text_picture_nos=[r["no"] for r in rows if r["kind"] == "text"],
            mixed_nos=[r["no"] for r in rows if r["text"] and r["nested_items"]],
            ppt_grouped_nos=[r["no"] for r in rows if r["ppt_group_depth"]],
            nested=nested, unique_sha=len({r["sha"] for r in rows}),
            raster_px=raster, low_px_nos=[p[0] for p in raster if p[3] < min_side],
        )
        if "icons" in slide:
            expected = Counter(i["id"] for i in slide["icons"])
            outer = [r for r in rows if r["kind"] in ("image", "group") and not r["ppt_group_depth"]]
            actual = Counter(r["asset"] for r in outer if r["asset"])
            unidentified = result["unknown_nos"] + [r["no"] for r in outer if not r["asset"]]
            result.update(
                expected_ids=dict(expected), actual_ids=dict(actual),
                outer_group_ids=[r["asset"] for r in outer if r["kind"] == "group" and r["asset"]],
                order_match=[r["asset"] for r in outer] == [v["id"] for v in slide["icons"]],
                missing=dict(expected - actual), extra=dict(actual - expected),
                unidentified_nos=unidentified,
                ids_match=expected == actual and not unidentified and not result["ppt_grouped_nos"],
            )
        else:
            result["planned_template_id"] = slide["templateId"]
        pages.append(result)

    planned = [slide["page"] for slide in slides]
    return dict(
        pages=pages, pictures=len(items), unique_sha=len(media),
        repeated_sha={sha: refs for sha, refs in media.items() if len(refs) > 1},
        duplicate_plans=[p for p, n in Counter(planned).items() if n > 1],
        pages_without_pictures=sorted(set(planned) - set(by_page)),
        unplanned_pages=sorted(set(by_page) - set(planned)),
        id_mismatch_pages=[p["page"] for p in pages if p.get("ids_match") is False],
        min_side=min_side,
    )


# %%
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Read-only BioRender batch audit")
    parser.add_argument("slides", type=Path)
    parser.add_argument("items", type=Path)
    parser.add_argument("--min-long-side", type=int, default=128)
    args = parser.parse_args()
    slides = [json.loads(line) for line in args.slides.read_text(encoding="utf-8-sig").splitlines()]
    items = json.loads(args.items.read_text(encoding="utf-8-sig"))
    print(json.dumps(audit(slides, items, args.min_long_side)))
