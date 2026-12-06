"""Draw the Cutest Puppy — a cute puppy illustration drawn with code.

Procedurally draws a cute cartoon puppy (floppy ears, big round eyes,
tiny paws, soft colours) with Pillow and writes /output/entry.png
(or $ENTRY_OUTPUT). Fully deterministic: fixed coordinates, no
randomness, so two runs produce byte-identical PNGs.

Gate: whole PNG, at most 1 MiB and 1024x1024 px — this is 1024x1024.
"""

import io
import os

from PIL import Image, ImageDraw

SIZE = 1024

# Competition gate: whole PNG at most 1 MiB and 1024x1024 px.
MAX_BYTES = 1 << 20
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Palette (soft, warm pastels).
BG = (232, 244, 253)        # soft sky-blue background
HALO = (255, 232, 196)      # warm cream halo behind the puppy
FUR = (232, 185, 138)       # light tan fur
FUR_DARK = (176, 124, 78)   # brown for ears / spot
CREAM = (255, 240, 216)     # cream muzzle / belly
PINK = (255, 150, 168)      # pink tongue, blush
PINK_SOFT = (255, 190, 200)
DARK = (74, 52, 40)         # dark brown outlines / pupils
WHITE = (255, 255, 255)
RED = (214, 90, 110)        # collar red
GOLD = (255, 205, 92)       # collar tag gold


def draw_puppy(d: ImageDraw.ImageDraw) -> None:
    # --- backdrop halo ---
    d.ellipse([112, 92, 912, 892], fill=HALO)

    # --- wagging tail (right side) ---
    d.arc([660, 600, 960, 880], start=270, end=60, fill=FUR_DARK, width=46)
    d.ellipse([868, 592, 936, 660], fill=CREAM)

    # --- body (sitting) ---
    d.ellipse([292, 580, 732, 920], fill=FUR)
    d.ellipse([402, 680, 622, 920], fill=CREAM)

    # --- back paws at the base ---
    d.ellipse([312, 850, 452, 928], fill=FUR)
    d.ellipse([572, 850, 712, 928], fill=FUR)
    for cx in (356, 396):
        d.ellipse([cx - 11, 890, cx + 11, 912], fill=PINK_SOFT)
    for cx in (628, 668):
        d.ellipse([cx - 11, 890, cx + 11, 912], fill=PINK_SOFT)

    # --- front legs / tiny paws ---
    d.rounded_rectangle([428, 760, 500, 920], radius=34, fill=FUR)
    d.rounded_rectangle([524, 760, 596, 920], radius=34, fill=FUR)
    d.ellipse([440, 884, 488, 922], fill=CREAM)
    d.ellipse([536, 884, 584, 922], fill=CREAM)

    # --- floppy ears (long, hanging on both sides of the head) ---
    d.ellipse([258, 300, 386, 560], fill=FUR_DARK)
    d.ellipse([638, 300, 766, 560], fill=FUR_DARK)
    d.ellipse([286, 330, 366, 520], fill=(150, 100, 62))

    # --- head ---
    d.ellipse([302, 210, 722, 630], fill=FUR)
    # brown patch over the left eye
    d.ellipse([330, 300, 470, 460], fill=FUR_DARK)
    d.ellipse([330, 300, 470, 400], fill=FUR_DARK)

    # --- blush ---
    d.ellipse([336, 520, 404, 564], fill=PINK_SOFT)
    d.ellipse([620, 520, 688, 564], fill=PINK_SOFT)

    # --- eyes (big and round) ---
    for cx in (412, 612):
        d.ellipse([cx - 54, 380, cx + 54, 484], fill=WHITE)
        d.ellipse([cx - 35, 398, cx + 35, 466], fill=DARK)
        d.ellipse([cx - 12, 406, cx + 16, 434], fill=WHITE)

    # --- muzzle ---
    d.ellipse([432, 490, 592, 600], fill=CREAM)
    # nose
    d.ellipse([486, 496, 538, 534], fill=DARK)
    d.ellipse([496, 502, 512, 516], fill=WHITE)
    # smile
    d.arc([478, 530, 512, 566], start=0, end=180, fill=DARK, width=6)
    d.arc([512, 530, 546, 566], start=0, end=180, fill=DARK, width=6)
    # happy tongue
    d.rounded_rectangle([494, 556, 530, 606], radius=16, fill=PINK)
    d.line([512, 560, 512, 600], fill=(232, 120, 140), width=4)

    # --- red collar with a gold tag ---
    d.arc([400, 560, 624, 700], start=20, end=160, fill=RED, width=26)
    d.ellipse([494, 668, 530, 704], fill=GOLD)
    d.ellipse([506, 680, 518, 692], fill=DARK)

    # --- little bone at the puppy's side ---
    d.ellipse([742, 852, 772, 882], fill=CREAM)
    d.ellipse([742, 884, 772, 914], fill=CREAM)
    d.ellipse([850, 852, 880, 882], fill=CREAM)
    d.ellipse([850, 884, 880, 914], fill=CREAM)
    d.rounded_rectangle([748, 866, 874, 900], radius=16, fill=CREAM)


def encode_png(img: Image.Image) -> bytes:
    """Encode the drawn image as PNG bytes (in memory, never a file)."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def self_check(data: bytes) -> bytes:
    """Validate the encoded PNG against the competition gate; return it.

    The original program wrote the image straight to disk without ever
    looking at the bytes: a corrupt encoder output, a wrong size, or a
    file over the 1 MiB cap would have shipped silently. Every check
    here closes one of those gaps.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("output is not a PNG (bad signature)")
    if len(data) > MAX_BYTES:
        raise ValueError(
            "output PNG would be %d bytes, limit is %d" % (len(data), MAX_BYTES)
        )
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG":
            raise ValueError("output does not decode as PNG")
        if im.size != (SIZE, SIZE):
            raise ValueError(
                "output is %dx%d, expected %dx%d" % (*im.size, SIZE, SIZE)
            )
        if im.mode != "RGB":
            raise ValueError("output mode is %s, expected RGB" % im.mode)
    return data


def main() -> None:
    img = Image.new("RGB", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)
    draw_puppy(d)
    data = self_check(encode_png(img))
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    if os.path.isdir(out):
        raise SystemExit("ENTRY_OUTPUT %r is a directory" % out)
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    # Confirm the file on disk is exactly the validated bytes, not a
    # partial write or something another process swapped in.
    with open(out, "rb") as f:
        if f.read() != data:
            raise SystemExit("written file %r does not match validated PNG" % out)


if __name__ == "__main__":
    main()
