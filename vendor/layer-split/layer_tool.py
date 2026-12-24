#!/usr/bin/env python3
"""Pixel side of the layer-split skill. Needs Pillow and numpy only.

  init     SRC WORK [--aspect auto|2:3|...]   pad the source to a supported aspect, write plan.json skeleton
  prompts  WORK                               write one prompt file per call into WORK/prompts/
  build    WORK [--no-refine] [--no-align]    key, align, split, refine, restack, contact sheet, export
  stack    WORK                               restack only (after hand edits of WORK/layers/*.png)

Conventions
  * canvas = the padded source (WORK/source.png). Every layer PNG is full-canvas RGBA.
  * plan["layers"] is ordered FRONT to BACK. z in layers.json counts from the back (0 = backmost).
  * generated images land in WORK/generated/<call>.<png|jpg> (run_agy.py or run_vertex.py does that).
"""
import argparse
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASPECTS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
CHROMA = {"magenta": (255, 0, 255), "green": (0, 255, 0)}


# ---------------------------------------------------------------- helpers
def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def save_rgba(arr, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").save(path)


def read_plan(work):
    with open(os.path.join(work, "plan.json"), encoding="utf-8-sig") as f:  # tolerate a BOM from Windows editors
        return json.load(f)


def write_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def ratio(s):
    a, b = s.split(":")
    return float(a) / float(b)


def erode(mask, px):
    if px <= 0:
        return mask
    im = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(px * 2 + 1))
    return np.asarray(im) > 127


def dilate(mask, px):
    if px <= 0:
        return mask
    im = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(px * 2 + 1))
    return np.asarray(im) > 127


def on_white(rgba):
    a = rgba[..., 3:4] / 255.0
    return rgba[..., :3] * a + 255.0 * (1 - a)


def components(mask):
    """4-connected labelling without scipy. Returns label image (0 = none) and count."""
    h, w = mask.shape
    labels = np.zeros((h, w), np.int32)
    n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if labels[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        labels[y0, x0] = n
        while stack:
            y, x = stack.pop()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not labels[yy, xx]:
                    labels[yy, xx] = n
                    stack.append((yy, xx))
    return labels, n


# ---------------------------------------------------------------- init
def cmd_init(args):
    src = Image.open(args.src).convert("RGBA")
    parent = None
    if args.crop:
        # work on a small region (a face) at a larger scale; build maps the parts back with --to-parent
        x0, y0, x1, y1 = [int(v) for v in args.crop.split(",")]
        parent = {"file": os.path.abspath(args.src), "size": list(src.size), "crop": [x0, y0, x1, y1], "scale": args.scale}
        src = src.crop((x0, y0, x1, y1))
        if args.scale != 1:
            src = src.resize((round(src.width * args.scale), round(src.height * args.scale)), Image.LANCZOS)
    w, h = src.size
    if args.aspect == "auto":
        aspect = min(ASPECTS, key=lambda s: abs(math.log(ratio(s) / (w / h))))
    else:
        aspect = args.aspect
    r = ratio(aspect)
    if w / h > r:  # too wide -> pad height
        W, H = w, round(w / r)
    else:
        W, H = round(h * r), h
    left, top = (W - w) // 2, (H - h) // 2
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.paste(src, (left, top))
    os.makedirs(args.work, exist_ok=True)
    canvas.save(os.path.join(args.work, "source.png"))
    opaque_bg = bool(np.asarray(src)[..., 3].min() == 255)
    plan = {
        "source": "source.png",
        "original": {"file": os.path.abspath(args.src), "size": [w, h], "offset": [left, top]},
        "canvas": [W, H],
        "aspect": aspect,
        "background": "alpha",
        "source_has_background": opaque_bg,
        "subject": "TODO: one line, e.g. 'full-body anime girl with wolf ears, cropped jacket, boots'",
        "calls": [
            {"name": "TODO_call", "keep": "TODO: exact parts kept in this image",
             "drop": "TODO: things that must be removed", "occluders": "TODO: what covered the kept parts"}
        ],
        "layers": [
            {"name": "TODO_layer", "call": "TODO_call"}
        ],
    }
    if parent:
        plan["parent"] = parent
    path = os.path.join(args.work, "plan.json")
    if os.path.exists(path) and not args.force:
        print("plan.json exists, kept (use --force to overwrite)")
    else:
        write_json(plan, path)
    print(f"canvas {W}x{H} aspect {aspect} (source {w}x{h} at {left},{top}); opaque background: {opaque_bg}")
    if opaque_bg:
        print("note: the source has an opaque background. Either cut it out first or add a 'background' layer at the back.")


# ---------------------------------------------------------------- prompts
TEMPLATE = """Layer separation of the attached illustration ({subject}).
Output exactly ONE image on the SAME canvas as the reference: aspect ratio {aspect}, the subject at the exact same position, scale and pose. Do not crop, zoom, recenter, reframe or flip.
KEEP ONLY: {keep}.
REMOVE completely: everything else{drop}.
Copy the kept parts from the reference exactly: same line art, colors, shading, highlights and details. Do not redraw, restyle, recolor, simplify, or add anything that is not in the reference (no new strands, accessories, straps or ornaments).
Where a kept part was hidden behind something that is now removed{occluders}, continue it naturally so it looks complete, matching the visible part; change nothing else.
{background}
No text, no watermark, no signature, no border, no drop shadow."""

BACKGROUND = {
    "alpha": "Background: TRUE transparent background, alpha channel, PNG, no checkerboard pattern.",
    "magenta": "Background: one flat solid pure magenta #FF00FF everywhere outside the kept parts. No gradient, no shadow, no texture.",
    "green": "Background: one flat solid pure green #00FF00 everywhere outside the kept parts. No gradient, no shadow, no texture.",
}


VARIANT = """Expression variant for a layered rig, based on the attached illustration ({subject}).
Output exactly ONE image on the SAME canvas as the reference: aspect ratio {aspect}, everything at the exact same position and scale. Do not crop, zoom, recenter, reframe or flip.
Draw ONLY: {draw}.
It must sit exactly where the original part is in the reference, at the same size, and match the reference's line weight, colors, skin tone and shading style exactly, as if the same artist drew it. Leave everything else out (fully transparent).
{background}
No text, no watermark, no signature, no border, no drop shadow."""


def build_prompt(plan, call):
    bg = call.get("background", plan.get("background", "alpha"))
    if call.get("mode") == "variant":
        return VARIANT.format(subject=plan.get("subject", "character"), aspect=plan["aspect"], draw=call["draw"],
                              background=BACKGROUND[bg])
    drop = f", including {call['drop']}" if call.get("drop") else ""
    occ = f" ({call['occluders']})" if call.get("occluders") else ""
    bg = call.get("background", plan.get("background", "alpha"))
    return TEMPLATE.format(subject=plan.get("subject", "character"), aspect=plan["aspect"], keep=call["keep"],
                           drop=drop, occluders=occ, background=BACKGROUND[bg])


def cmd_prompts(args):
    plan = read_plan(args.work)
    out = os.path.join(args.work, "prompts")
    os.makedirs(out, exist_ok=True)
    names = [c["name"] for c in plan["calls"]]
    if len(names) != len(set(names)):
        sys.exit("duplicate call names")
    for layer in plan["layers"]:
        if layer["call"] not in names:
            sys.exit(f"layer {layer['name']} points to unknown call {layer['call']}")
    for c in plan["calls"]:
        if "TODO" in json.dumps(c):
            sys.exit(f"call {c['name']} still has TODO fields")
        with open(os.path.join(out, c["name"] + ".txt"), "w", encoding="utf-8") as f:
            f.write(build_prompt(plan, c))
    print(f"{len(names)} prompts -> {out} (= {len(names)} image generations)")


# ---------------------------------------------------------------- build steps
def find_generated(work, name):
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = os.path.join(work, "generated", name + ext)
        if os.path.exists(p):
            return p
    return None


def key_image(path, bg, canvas):
    """Generated image -> RGBA float on the canvas size."""
    im = Image.open(path)
    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    real_alpha = has_alpha and arr[..., 3].min() < 250
    if real_alpha:
        arr[..., 3][arr[..., 3] < 8] = 0  # agy alpha PNGs carry faint 1..7 speckle
        how = "alpha"
    else:
        rgb = arr[..., :3]
        border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        key = np.median(border, axis=0) if bg == "alpha" else np.array(CHROMA[bg], np.float32)
        dist = np.sqrt(((rgb - key) ** 2).sum(-1))
        lo, hi = 40.0, 110.0  # JPEG noise below lo, full subject above hi
        a = np.clip((dist - lo) / (hi - lo), 0, 1)
        # despill: pull the key colour out of semi-transparent edge pixels
        af = np.maximum(a, 1e-3)[..., None]
        rgb = np.clip((rgb - key * (1 - af)) / af, 0, 255)
        # classic spill clamp in a band along the silhouette (JPEG smears the key colour 2..4 px inward)
        band = dilate(a < 0.98, 4) & (a > 0)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        kr, kg, kb = key / 255.0
        if kg > 0.6 and kr < 0.4 and kb < 0.4:      # green screen
            g[band] = np.minimum(g, np.maximum(r, b))[band]
        elif kr > 0.6 and kb > 0.6 and kg < 0.4:    # magenta screen
            over = np.maximum((r + b) / 2 - g, 0)
            r[band] = (r - over)[band]
            b[band] = (b - over)[band]
        arr = np.concatenate([rgb, (a * 255)[..., None]], -1)
        how = f"chroma {tuple(int(v) for v in key)}"
    W, H = canvas
    if (arr.shape[1], arr.shape[0]) != (W, H):
        src_ar, dst_ar = arr.shape[1] / arr.shape[0], W / H
        if abs(math.log(src_ar / dst_ar)) > 0.02:
            print(f"  warning: {os.path.basename(path)} aspect {src_ar:.3f} != canvas {dst_ar:.3f}; stretched")
        # premultiply so resampling does not bleed dark fringes
        a = arr[..., 3:4] / 255.0
        pm = np.concatenate([arr[..., :3] * a, arr[..., 3:4]], -1)
        pm = np.asarray(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((W, H), Image.LANCZOS)).astype(np.float32)
        a = np.maximum(pm[..., 3:4] / 255.0, 1e-3)
        arr = np.concatenate([np.clip(pm[..., :3] / a, 0, 255), pm[..., 3:4]], -1)
    return arr, how


def edge_map(gray):
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1] = gray[2:] - gray[:-2]
    return np.hypot(gx, gy)


def estimate_shift(layer, source, limit):
    """Translation (dx, dy) that best puts the generated layer on the source, by edge cross-correlation."""
    mask = dilate(layer[..., 3] > 127, 6)
    if mask.sum() < 400:
        return 0, 0, 0.0
    H, W = mask.shape
    s = min(1.0, 512 / max(W, H))
    size = (max(8, int(W * s)), max(8, int(H * s)))

    def prep(rgb):
        g = rgb.mean(-1)
        g = np.asarray(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).resize(size, Image.BILINEAR)).astype(np.float32)
        return edge_map(g)

    m = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize(size, Image.BILINEAR)).astype(np.float32) / 255
    a = prep(on_white(source)) * m
    b = prep(on_white(layer)) * m
    a -= a.mean()
    b -= b.mean()
    corr = np.fft.irfft2(np.fft.rfft2(a) * np.conj(np.fft.rfft2(b)), s=a.shape)
    dy, dx = np.unravel_index(np.argmax(corr), corr.shape)
    if dy > a.shape[0] // 2:
        dy -= a.shape[0]
    if dx > a.shape[1] // 2:
        dx -= a.shape[1]
    peak = corr.max() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6)
    dx, dy = round(dx / s), round(dy / s)
    if max(abs(dx), abs(dy)) > limit:
        return 0, 0, peak
    return dx, dy, peak


def pixel_agreement(layer, source):
    """Mean RGB difference between a layer and the source over the layer's solid core."""
    core = erode(layer[..., 3] > 200, 2) & (source[..., 3] > 200)
    if core.sum() < 100:
        return 1e9
    return float(np.abs(layer[..., :3] - source[..., :3]).mean(-1)[core].mean())


def shift(arr, dx, dy):
    if dx == 0 and dy == 0:
        return arr
    out = np.zeros_like(arr)
    H, W = arr.shape[:2]
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = arr[ys, xs]
    return out


def split_group(arr, members, canvas):
    """One generated image holding several non-overlapping parts -> one array per member, by box."""
    W, H = canvas
    # label on a reduced mask (pure-python flood fill), then scale labels back up
    s = min(1.0, 640 / max(W, H))
    small = (max(1, int(W * s)), max(1, int(H * s)))
    m = np.asarray(Image.fromarray(((arr[..., 3] > 24) * 255).astype(np.uint8)).resize(small, Image.BILINEAR)) > 60
    lab_small, n = components(m)
    labels = np.asarray(Image.fromarray(lab_small.astype(np.int32), "I").resize((W, H), Image.NEAREST)).astype(np.int32)
    labels = np.where(arr[..., 3] > 0, labels, 0)
    boxes = []
    for m in members:
        x0, y0, x1, y1 = m["box"]
        if max(x0, y0, x1, y1) <= 1.0:  # normalised box
            x0, x1, y0, y1 = x0 * W, x1 * W, y0 * H, y1 * H
        boxes.append((x0, y0, x1, y1))
    def box_dist(i, x, y):
        x0, y0, x1, y1 = boxes[i]
        dxb = np.maximum(np.maximum(x0 - x, 0), x - x1)
        dyb = np.maximum(np.maximum(y0 - y, 0), y - y1)
        # inside: prefer the box whose centre is nearer (overlapping boxes)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return dxb * dxb + dyb * dyb + 1e-3 * ((x - cx) ** 2 + (y - cy) ** 2)

    owner = np.zeros(n + 1, np.int32) - 1
    per_pixel = np.zeros(labels.shape, np.int32) - 1  # components that touch two parts (overlapping boots)
    for k in range(1, n + 1):
        ys, xs = np.nonzero(labels == k)
        d = np.stack([box_dist(i, xs, ys) for i in range(len(boxes))])
        votes = np.bincount(d.argmin(0), minlength=len(boxes)) / len(xs)
        order = np.argsort(-votes)
        if len(boxes) > 1 and votes[order[1]] > 0.15:
            per_pixel[ys, xs] = d.argmin(0)
            owner[k] = -2
        else:
            owner[k] = order[0]
    # soft edge pixels the reduced mask missed go to the owner of the nearest labelled pixel
    grown = labels.copy()
    for _ in range(int(2 / s) + 2):
        g = grown.copy()
        g[1:] = np.maximum(g[1:], grown[:-1]); g[:-1] = np.maximum(g[:-1], grown[1:])
        g[:, 1:] = np.maximum(g[:, 1:], grown[:, :-1]); g[:, :-1] = np.maximum(g[:, :-1], grown[:, 1:])
        grown = np.where(grown == 0, g, grown)
    # pixels of shared components: spread their per-pixel owner over the grown area too
    pp = per_pixel + 1
    for _ in range(int(2 / s) + 2):
        g = pp.copy()
        g[1:] = np.maximum(g[1:], pp[:-1]); g[:-1] = np.maximum(g[:-1], pp[1:])
        g[:, 1:] = np.maximum(g[:, 1:], pp[:, :-1]); g[:, :-1] = np.maximum(g[:, :-1], pp[:, 1:])
        pp = np.where(pp == 0, g, pp)
    shared = np.isin(grown, np.nonzero(owner == -2)[0])
    outs = []
    for i in range(len(members)):
        sel = np.isin(grown, np.nonzero(owner == i)[0]) | (shared & (pp - 1 == i))
        o = arr.copy()
        o[..., 3] = np.where(sel, o[..., 3], 0)
        outs.append(o)
    return outs


def color_match(gen, src, region):
    if region.sum() < 500:
        return gen
    out = gen.copy()
    for c in range(3):
        g, s = gen[..., c][region], src[..., c][region]
        gs, ss = g.std() + 1e-3, s.std() + 1e-3
        k = np.clip(ss / gs, 0.8, 1.25)
        out[..., c] = (gen[..., c] - g.mean()) * k + s.mean()
    out[..., :3] = np.clip(out[..., :3], 0, 255)
    return out


def checker(size, cell=16):
    W, H = size
    y, x = np.mgrid[0:H, 0:W]
    v = np.where(((x // cell) + (y // cell)) % 2 == 0, 205, 245).astype(np.uint8)
    return Image.fromarray(np.stack([v, v, v], -1), "RGB")


def contact_sheet(work, plan, layers):
    W, H = plan["canvas"]
    tw = 300
    th = round(tw * H / W)
    cols = min(5, len(layers))
    rows = math.ceil(len(layers) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), (32, 32, 36))
    d = ImageDraw.Draw(sheet)
    for i, (name, arr) in enumerate(layers):
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").resize((tw, th), Image.LANCZOS)
        bg = checker((tw, th), 10)
        bg.paste(im, (0, 0), im)
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        sheet.paste(bg, (x, y + 22))
        d.text((x + 6, y + 5), f"{i}: {name}", fill=(235, 235, 235))
    sheet.save(os.path.join(work, "contact_sheet.png"))


def restack(work, plan, layers, source):
    W, H = plan["canvas"]
    acc = np.zeros((H, W, 4), np.float32)
    for name, arr in reversed(layers):  # back to front
        a = arr[..., 3:4] / 255.0
        acc_a = acc[..., 3:4] / 255.0
        out_a = a + acc_a * (1 - a)
        rgb = (arr[..., :3] * a + acc[..., :3] * acc_a * (1 - a)) / np.maximum(out_a, 1e-6)
        acc = np.concatenate([rgb, out_a * 255], -1)
    save_rgba(acc, os.path.join(work, "restacked.png"))
    sw, aw = on_white(source), on_white(acc)
    diff = np.abs(sw - aw).mean(-1)
    if plan.get("source_has_background"):
        # the source's own backdrop is not a layer: judge only where the layers are
        region = acc[..., 3] > 8
        holes = None
    else:
        region = (source[..., 3] > 8) | (acc[..., 3] > 8)
        holes = int(((source[..., 3] > 200) & (acc[..., 3] < 56)).sum())
    mean = float(diff[region].mean()) if region.any() else 0.0
    bad = float((diff[region] > 24).mean() * 100) if region.any() else 0.0
    heat = np.clip(diff * 4, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([heat, heat // 3, heat // 3], -1), "RGB").save(os.path.join(work, "diff.png"))
    return mean, bad, holes


def to_parent(arr, plan):
    """Canvas layer of a --crop work -> full-size layer on the parent image's canvas."""
    p = plan["parent"]
    x0, y0, x1, y1 = p["crop"]
    left, top = plan["original"]["offset"]
    w, h = plan["original"]["size"]
    region = arr[top:top + h, left:left + w]
    a = region[..., 3:4] / 255.0
    pm = np.concatenate([region[..., :3] * a, region[..., 3:4]], -1)
    # area average per channel as float: a Pillow RGBA resize premultiplies again on its own, and
    # Lanczos lobes ring; both leave a dark line on soft (semi-transparent) edges once unpremultiplied
    size = (x1 - x0, y1 - y0)
    pm = np.stack([np.asarray(Image.fromarray(pm[..., c].astype(np.float32), "F").resize(size, Image.BOX))
                   for c in range(4)], -1)
    a = np.maximum(pm[..., 3:4] / 255.0, 1e-3)
    small = np.concatenate([np.clip(pm[..., :3] / a, 0, 255), pm[..., 3:4]], -1)
    PW, PH = p["size"]
    out = np.zeros((PH, PW, 4), np.float32)
    out[y0:y1, x0:x1] = small
    return out


def export(work, plan, layers, alternates=(), pad=8):
    W, H = plan["canvas"]
    off = plan.get("original", {}).get("offset", [0, 0])
    parts_dir = os.path.join(work, "parts")
    os.makedirs(parts_dir, exist_ok=True)
    meta = {"canvas": [W, H], "original_offset": off, "order": "z 0 = backmost", "layers": []}
    if plan.get("parent"):
        meta["parent"] = plan["parent"]
        os.makedirs(os.path.join(work, "parent_layers"), exist_ok=True)
    n = len(layers)
    entries = [(name, arr, n - 1 - i, False) for i, (name, arr) in enumerate(layers)] + \
              [(name, arr, None, True) for name, arr in alternates]
    for name, arr, z, alt in entries:
        ys, xs = np.nonzero(arr[..., 3] > 0)
        if len(xs) == 0:
            continue
        x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
        x1, y1 = min(W, xs.max() + 1 + pad), min(H, ys.max() + 1 + pad)
        save_rgba(arr[y0:y1, x0:x1], os.path.join(parts_dir, name + ".png"))
        e = {"name": name, "z": z, "x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0),
             "pivot": [round((x0 + x1) / 2 / W, 4), round((y0 + y1) / 2 / H, 4)]}
        if alt:
            e["alternate"] = True
        if plan.get("parent"):
            save_rgba(to_parent(arr, plan), os.path.join(work, "parent_layers", name + ".png"))
        meta["layers"].append(e)
    write_json(meta, os.path.join(work, "layers.json"))


def blend_alternate(arr, base, ring_px=12, edge_px=3):
    """Make a drawn patch (closed eye, open mouth) sit on the base face: no light fringe, same skin tone.

    arr, base: float32 HxWx4 (0..255). The patch's outer ring is compared with the base under it;
    bright (skin) pixels are shifted by the mean difference, dark lines keep their colour.
    The alpha is pulled in by edge_px and feathered so the patch fades into the base.
    """
    out = arr.copy()
    solid = arr[..., 3] > 127
    if solid.sum() < 50:
        return out, None
    ring = solid & ~erode(solid, ring_px) & (base[..., 3] > 200)
    lw = np.array([0.299, 0.587, 0.114], np.float32)
    lum = arr[..., :3] @ lw
    base_lum = base[..., :3] @ lw
    # compare skin with skin only: the base still has the open eye / closed mouth under the patch
    warm = (base[..., 0] - base[..., 2] > 12) & (arr[..., 0] - arr[..., 2] > 12)
    close = np.abs(base[..., :3] - arr[..., :3]).sum(-1) < 90
    skin = ring & (lum > 140) & (base_lum > 140) & warm & close
    delta = None
    if skin.sum() > 30:
        delta = np.median(base[..., :3][skin] - arr[..., :3][skin], axis=0)
        weight = np.clip((lum - 100) / 60, 0, 1)[..., None]
        out[..., :3] = np.clip(arr[..., :3] + weight * delta, 0, 255)
    inner = erode(solid, edge_px)
    # the keyed edge keeps a light fringe: give the fading edge the colour of the patch just inside it
    blur = lambda x: np.asarray(Image.fromarray(x.astype(np.uint8)).filter(ImageFilter.GaussianBlur(edge_px + 2))).astype(np.float32)
    den = blur(inner * 255.0)[..., None] / 255.0
    num = np.stack([blur(out[..., c] * inner) for c in range(3)], -1)
    fill = np.clip(num / np.maximum(den, 1e-3), 0, 255)
    out[..., :3] = np.where(inner[..., None] | (den < 0.02), out[..., :3], fill)
    soft =np.asarray(Image.fromarray((inner * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(edge_px))).astype(np.float32)
    out[..., 3] = np.minimum(arr[..., 3], soft)
    return out, None if delta is None else [round(float(d), 1) for d in delta]


def cmd_build(args):
    work = args.work
    plan = read_plan(work)
    W, H = plan["canvas"]
    source = load_rgba(os.path.join(work, plan["source"]))
    limit = round(0.03 * max(W, H))
    report = {"calls": {}, "layers": {}}

    # 1. key + align each call image
    keyed = {}
    for c in plan["calls"]:
        p = find_generated(work, c["name"])
        if p is None:
            print(f"missing generated/{c['name']}.*  (layers from this call are skipped)")
            continue
        arr, how = key_image(p, c.get("background", plan.get("background", "alpha")), (W, H))
        dx = dy = 0
        peak = 0.0
        if not args.no_align:
            dx, dy, peak = estimate_shift(arr, source, limit)
            if dx or dy:
                # keep the shift only if the kept pixels then agree better with the source
                moved = shift(arr, dx, dy)
                before = pixel_agreement(arr, source)
                after = pixel_agreement(moved, source)
                if after < before * 0.9:
                    arr = moved
                else:
                    dx = dy = 0
        keyed[c["name"]] = arr
        report["calls"][c["name"]] = {"file": os.path.basename(p), "key": how, "shift": [dx, dy], "match": round(float(peak), 3)}
        print(f"{c['name']}: {how}, shift ({dx},{dy}), edge match {peak:.2f}")

    # 2. split calls into layers
    by_call = {}
    for layer in plan["layers"]:
        by_call.setdefault(layer["call"], []).append(layer)
    raw = {}
    for call, members in by_call.items():
        if call not in keyed:
            continue
        if len(members) == 1:
            raw[members[0]["name"]] = keyed[call]
        else:
            if any("box" not in m for m in members):
                sys.exit(f"call {call} feeds {len(members)} layers: every one needs a 'box'")
            for m, arr in zip(members, split_group(keyed[call], members, (W, H))):
                raw[m["name"]] = arr

    # 3. refine: visible pixels come from the source, only hidden pixels keep the generated paint
    # alternates (closed eyes, open mouth...) are new drawings: never refined from the source, not in the restack
    alt_names = {l["name"] for l in plan["layers"] if l.get("alternate")}
    alternates = []
    for name in [l["name"] for l in plan["layers"] if l["name"] in raw and l["name"] in alt_names]:
        save_rgba(raw[name], os.path.join(work, "layers", name + ".png"))
        alternates.append((name, raw[name]))
        print(f"  alternate {name}: {int((raw[name][..., 3] > 127).sum())} px (kept as drawn)")
    names = [l["name"] for l in plan["layers"] if l["name"] in raw and l["name"] not in alt_names]
    front = np.zeros((H, W), bool)
    front_soft = np.zeros((H, W), bool)
    src_opaque = source[..., 3] > 200
    layers = []
    spec = {l["name"]: l for l in plan["layers"]}
    for name in names:
        arr = raw[name].copy()
        mine = arr[..., 3] > 127
        # a front part's soft edge still carries its outline in the source: keep 2 px away from it
        visible = mine & ~dilate(front_soft, 2) & src_opaque
        core = erode(visible, 2)
        fid = float(np.abs(arr[..., :3] - source[..., :3]).mean(-1)[core].mean()) if core.sum() > 200 else None
        hidden_px = int((mine & ~visible).sum())
        detail = None
        if not args.no_refine:
            arr = color_match(arr, source, core)
            generated = arr.copy()
            # feathered seam between source pixels and inpainted pixels
            w = np.asarray(Image.fromarray((visible * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255
            w = np.where(visible, np.maximum(w, 0.5) * 2 - 1, 0)[..., None]  # 0 at the seam, 1 two px inside
            arr[..., :3] = w * source[..., :3] + (1 - w) * arr[..., :3]
            # "generated_around": near these (front) layers keep the generated blank paint, e.g. bare skin
            # around the eyes, so a closed-eye patch leaves no ghost of the open eye. The source strokes that
            # differ from it go to an optional detail layer that is shown and hidden with those layers.
            # The detail layer holds the source exactly (makeup, liner, the real mouth line) wherever it
            # differs from that blank paint, so the default state still matches the source.
            ga_list = spec[name].get("generated_around") or []
            if isinstance(ga_list, dict):
                ga_list = [ga_list]
            detail = []
            for ga in ga_list:
                zone = np.zeros((H, W), bool)
                for other in ga["layers"]:
                    if other in raw:
                        ys, xs = np.nonzero(raw[other][..., 3] > 127)
                        if len(xs):
                            p = ga.get("px", 24)
                            zone[max(0, ys.min() - p):ys.max() + p, max(0, xs.min() - p):xs.max() + p] = True
                m = np.asarray(Image.fromarray((erode(zone, 4) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255
                arr[..., :3] = m[..., None] * generated[..., :3] + (1 - m[..., None]) * arr[..., :3]
                if ga.get("detail_layer"):
                    diff = np.abs(source[..., :3] - arr[..., :3]).max(-1)
                    a = np.clip((diff - 4) / 20, 0, 1) * m * (source[..., 3] / 255.0)
                    if (a > 0.05).sum() > 30:
                        d = source.copy()
                        d[..., 3] = a * 255
                        detail.append((ga["detail_layer"], d))
            # outer edge: where nothing is in front, take the source alpha so the silhouette stays crisp
            edge = dilate(mine, 2) & ~front & (source[..., 3] < 250)
            arr[..., 3] = np.where(edge, source[..., 3], arr[..., 3])
            arr[..., :3] = np.where(edge[..., None], source[..., :3], arr[..., :3])
        front |= mine
        front_soft |= raw[name][..., 3] > 16
        for dname, darr in detail or []:
            layers.append((dname, darr))
            save_rgba(darr, os.path.join(work, "layers", dname + ".png"))
            print(f"  layer {dname}: {int((darr[..., 3] > 0).sum())} px of source detail in front of {name}")
        layers.append((name, arr))
        save_rgba(arr, os.path.join(work, "layers", name + ".png"))
        flag = " <- redrawn? check" if fid is not None and fid > 28 else ""
        report["layers"][name] = {"visible_px": int(visible.sum()), "inpainted_px": hidden_px,
                                  "fidelity_mean_diff": None if fid is None else round(fid, 1)}
        print(f"  layer {name}: visible {int(visible.sum())} px, inpainted {hidden_px} px, "
              f"fidelity diff {('-' if fid is None else f'{fid:.1f}')}{flag}")

    # whatever of the source no layer took (drop shadows, glow, stray outline) goes to one backmost layer
    if not args.no_refine:
        cover = np.zeros((H, W), np.float32)
        for _, arr in layers:
            a = arr[..., 3] / 255.0
            cover = a + cover * (1 - a)
        left = np.clip(source[..., 3] / 255.0 - cover, 0, 1)
        left[left < 0.06] = 0
        if (left > 0).sum() > 200:
            res = source.copy()
            res[..., 3] = left * 255
            layers.append(("residual", res))
            save_rgba(res, os.path.join(work, "layers", "residual.png"))
            report["layers"]["residual"] = {"visible_px": int((left > 0).sum()), "note": "source pixels no layer took"}
            print(f"  layer residual (backmost): {int((left > 0).sum())} px of shadow / outline no layer took")

    # alternates are laid over the rebuilt picture: match their skin to it and feather their edge
    if alternates and not args.no_refine:
        base = np.zeros((H, W, 4), np.float32)
        for _, arr in reversed(layers):  # layers are front to back, composite back to front
            a = arr[..., 3:4] / 255.0
            base[..., :3] = arr[..., :3] * a + base[..., :3] * (1 - a)
            base[..., 3:4] = 255 * (a + base[..., 3:4] / 255.0 * (1 - a))
        blended = []
        for name, arr in alternates:
            arr, delta = blend_alternate(arr, base)
            save_rgba(arr, os.path.join(work, "layers", name + ".png"))
            report["layers"][name] = {"alternate": True, "skin_shift": delta}
            print(f"  alternate {name}: skin shift {delta}, edge feathered")
            blended.append((name, arr))
        alternates = blended

    mean, bad, holes = restack(work, plan, layers, source)
    report["restack"] = {"mean_diff": round(mean, 2), "pct_over_24": round(bad, 2), "uncovered_px": holes}
    contact_sheet(work, plan, layers + alternates)
    export(work, plan, layers, alternates)
    write_json(report, os.path.join(work, "report.json"))
    print(f"restack: mean diff {mean:.2f}/255, {bad:.2f}% px over 24, uncovered {holes} px")
    print("wrote layers/, parts/, layers.json, restacked.png, diff.png, contact_sheet.png, report.json")


def cmd_stack(args):
    plan = read_plan(args.work)
    source = load_rgba(os.path.join(args.work, plan["source"]))
    layers = []
    for l in plan["layers"]:
        p = os.path.join(args.work, "layers", l["name"] + ".png")
        if os.path.exists(p):
            layers.append((l["name"], load_rgba(p)))
    mean, bad, holes = restack(args.work, plan, layers, source)
    contact_sheet(args.work, plan, layers)
    export(args.work, plan, layers)
    print(f"restack: mean diff {mean:.2f}/255, {bad:.2f}% px over 24, uncovered {holes} px")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("src"); p.add_argument("work")
    p.add_argument("--aspect", default="auto", choices=["auto"] + ASPECTS); p.add_argument("--force", action="store_true")
    p.add_argument("--crop", help="x0,y0,x1,y1 region of SRC to work on (e.g. the face)")
    p.add_argument("--scale", type=float, default=1.0, help="upscale the crop before generation (e.g. 4)")
    p = sub.add_parser("prompts"); p.add_argument("work")
    p = sub.add_parser("build"); p.add_argument("work")
    p.add_argument("--no-refine", action="store_true"); p.add_argument("--no-align", action="store_true")
    p = sub.add_parser("stack"); p.add_argument("work")
    args = ap.parse_args()
    {"init": cmd_init, "prompts": cmd_prompts, "build": cmd_build, "stack": cmd_stack}[args.cmd](args)


if __name__ == "__main__":
    main()
