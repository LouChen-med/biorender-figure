# %%
"""Compare an original icon with a transparent, same-size render of its SVG."""
import argparse
import json

import cv2
import numpy as np
from PIL import Image


def measure(src, dst, min_long_side=128):
    original = np.asarray(Image.open(src).convert("RGBA"))
    rendered = np.asarray(Image.open(dst).convert("RGBA"))
    assert original.shape == rendered.shape, "Render the SVG on the original canvas at 1:1."
    a, b = [im[:, :, 3].astype("float32") / 255 for im in (original, rendered)]
    cut = a.max() * 0.45
    mask = (a > cut).astype("uint8")
    traced = (b > cut).astype("uint8")
    _, _, width, height = cv2.boundingRect(mask)
    union = np.maximum(a, b).sum()
    overlap = np.minimum(a, b).sum() / max(1e-9, float(union))

    # 允许一个像素的轮廓偏移，单独统计原图内部被描成透明的像素。
    kernel = np.ones((3, 3), np.uint8)
    edge = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, kernel)
    result = cv2.morphologyEx(traced, cv2.MORPH_GRADIENT, kernel)
    lost = int((edge * (1 - cv2.dilate(result, kernel))).sum())
    extra = int((result * (1 - cv2.dilate(edge, kernel))).sum())
    edge_error = (lost + extra) / max(1, int(edge.sum() + result.sum()))
    gaps = int(((a > cut * 1.75) & (b < cut * 0.25) & (cv2.erode(mask, kernel) > 0)).sum())

    delta = original[:, :, :3] * a[:, :, None] - rendered[:, :, :3] * b[:, :, None]
    dark = np.abs(delta).sum()
    light = np.abs(delta + 255 * (b - a)[:, :, None]).sum()
    weight = 3 * max(1.0, float(union))
    mae = (dark + light) / (2 * weight)
    flags = {
        "small_source": max(width, height) < min_long_side,
        "alpha_mismatch": overlap < 0.95,
        "edge_mismatch": edge_error > 0.02,
        "possible_gap": gaps > 0,
        "color_mismatch": mae > 10,
    }
    reasons = [name for name, flagged in flags.items() if flagged]
    return {
        "source": str(src), "render": str(dst),
        "ink_width": width, "ink_height": height, "ink_pixels": int(mask.sum()),
        "alpha_iou": round(float(overlap), 4), "edge_error": round(edge_error, 4),
        "lost_edge_pixels": lost, "extra_edge_pixels": extra, "gap_pixels": gaps,
        "dark_mae": round(float(dark / weight), 2), "light_mae": round(float(light / weight), 2),
        "mae": round(float(mae), 2), "review": bool(reasons), "reasons": reasons,
    }


# %%
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("render")
    parser.add_argument("--min-long-side", type=int, default=128)
    args = parser.parse_args()
    print(json.dumps(measure(args.source, args.render, args.min_long_side)))
