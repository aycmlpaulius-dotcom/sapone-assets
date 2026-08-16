"""Organic "day 1 -> 31" carousel builder.

Typography and export are handled here with Pillow only; no AI touches the text.
s1-s4 are photographic plates that get a caption burned in; s5 is drawn from scratch.
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350

CREAM = (245, 240, 232)      # #F5F0E8
BURGUNDY = (92, 26, 27)      # #5C1A1B

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"

# Caption block sits in the left third, starting at 40% of the height.
MARGIN_X = 88
BASE_Y = int(H * 0.40)
DAY_SIZE = 110
SUB_SIZE = 34
SUB_MAX_W = 430              # keeps the strapline off the block in the right third

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "organic-day-series")

SLIDES = [
    ("s1", "day 1", "nobody has watched a bottle disappear before"),
    ("s2", "day 15", None),
    ("s3", "day 30", None),
    ("s4", "day 31", None),
]


def font(size):
    return ImageFont.truetype(SERIF, size)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def to_frame(img):
    """Center-crop to 4:5 and resize to 1080x1350, dropping any alpha."""
    img = img.convert("RGB")
    target = W / H
    w, h = img.size
    if w / h > target:
        new_w = int(h * target)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target)
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))
    return img.resize((W, H), Image.LANCZOS)


def caption(img, day, sub):
    """Burn the day label (and optional strapline) in. No shadow, no box."""
    draw = ImageDraw.Draw(img)
    day_font = font(DAY_SIZE)

    # Anchor on the cap height so every slide's label sits on the same optical line.
    top = draw.textbbox((0, 0), day, font=day_font)[1]
    draw.text((MARGIN_X, BASE_Y - top), day, font=day_font, fill=CREAM)

    if sub:
        sub_font = font(SUB_SIZE)
        y = BASE_Y + DAY_SIZE + 34
        for line in wrap(draw, sub, sub_font, SUB_MAX_W):
            draw.text((MARGIN_X, y), line, font=sub_font, fill=CREAM)
            y += int(SUB_SIZE * 1.45)
    return img


def build_s5():
    """Cream card that closes the series."""
    img = Image.new("RGB", (W, H), CREAM)
    draw = ImageDraw.Draw(img)

    lines = ["the shampoo ran out.", "so did the bottle."]
    body = font(72)
    leading = int(72 * 1.42)

    block_h = leading * len(lines)
    y = (H - block_h) // 2 - 30
    for line in lines:
        draw.text((W / 2, y), line, font=body, fill=BURGUNDY, anchor="ma")
        y += leading

    foot = font(30)
    draw.text((W / 2, H - 132), "sapone.store", font=foot, fill=BURGUNDY, anchor="ma")
    return img


def save(img, path):
    """sRGB, no EXIF, progressive JPEG under 4MB."""
    for q in (95, 92, 88, 84, 80):
        img.save(path, "JPEG", quality=q, subsampling=1,
                 optimize=True, progressive=True)
        if os.path.getsize(path) < 4 * 1024 * 1024:
            break
    return os.path.getsize(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    src_dir = os.path.join(ROOT, "source")
    built, missing = [], []

    for name, day, sub in SLIDES:
        src = next((p for ext in ("png", "jpg", "jpeg", "webp")
                    for p in [os.path.join(src_dir, f"{name}.{ext}")]
                    if os.path.exists(p)), None)
        if not src:
            missing.append(name)
            continue
        out = os.path.join(OUT, f"{name}.jpg")
        size = save(caption(to_frame(Image.open(src)), day, sub), out)
        built.append(f"{name}.jpg  {size/1024:.0f} KB")

    out5 = os.path.join(OUT, "s5.jpg")
    size5 = save(build_s5(), out5)
    built.append(f"s5.jpg  {size5/1024:.0f} KB")

    print("built:")
    for b in built:
        print("  " + b)
    if missing:
        print("\nmissing source plates (drop them in source/ as <name>.png|jpg):")
        for m in missing:
            print("  " + m)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
