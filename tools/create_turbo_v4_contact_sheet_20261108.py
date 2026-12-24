"""Create a frame contact sheet from untouched comparison MP4s."""
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/turbo-v4-comparison-20261108"
MODES = [
    ("archive-40", "기존 보관본 · 40스텝"),
    ("base", "기본 H3 · 20스텝"),
    ("turbo-v4", "Turbo v4 · 8스텝"),
]
ACTIONS = [("idle", "Idle"), ("attack", "Attack")]
SAMPLE_FRAMES = [0, 36, 72]
THUMB = 256
LABEL_H = 38
CELL_GAP = 10
PAD = 24
SECTION_H = 54


def read_frames(path):
    wanted = set(SAMPLE_FRAMES)
    found = {}
    with av.open(str(path)) as container:
        for index, frame in enumerate(container.decode(video=0)):
            if index in wanted:
                found[index] = Image.fromarray(frame.to_ndarray(format="rgb24"))
            if index > max(wanted):
                break
    if found.keys() != wanted:
        raise RuntimeError(f"Missing requested frames from {path}: {sorted(found)}")
    return found


def main():
    font = ImageFont.load_default()
    cell_w = THUMB * 3 + CELL_GAP * 2
    mode_w = cell_w + 2 * PAD
    width = PAD + 3 * mode_w + 2 * CELL_GAP + PAD
    height = PAD + SECTION_H + LABEL_H + THUMB + PAD
    height += SECTION_H + LABEL_H + THUMB + PAD
    sheet = Image.new("RGB", (width, height), "#18212c")
    draw = ImageDraw.Draw(sheet)
    y = PAD
    for action, action_title in ACTIONS:
        draw.text((PAD, y), action_title, fill="#ffffff", font=font)
        y += SECTION_H
        for mode_index, (mode, title) in enumerate(MODES):
            x = PAD + mode_index * (mode_w + CELL_GAP)
            draw.text((x, y), title, fill="#ddd4ff", font=font)
            video = OUT / f"{mode}-{action}" / "raw.mp4"
            frames = read_frames(video)
            thumb_y = y + LABEL_H
            for i, frame_no in enumerate(SAMPLE_FRAMES):
                thumb = frames[frame_no].convert("RGB")
                thumb.thumbnail((THUMB, THUMB), Image.Resampling.LANCZOS)
                tile = Image.new("RGB", (THUMB, THUMB), "#0d1219")
                tile.paste(thumb, ((THUMB - thumb.width) // 2, (THUMB - thumb.height) // 2))
                tile_x = x + i * (THUMB + CELL_GAP)
                sheet.paste(tile, (tile_x, thumb_y))
                draw.text((tile_x + 6, thumb_y + THUMB - 16), f"frame {frame_no}", fill="#ffffff", font=font)
        y += LABEL_H + THUMB + PAD
    path = OUT / "contact-sheet.png"
    sheet.save(path, optimize=True)
    print(path)


if __name__ == "__main__":
    main()
