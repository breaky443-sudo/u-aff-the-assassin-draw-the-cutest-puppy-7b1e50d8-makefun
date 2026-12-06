"""Draw the Cutest Puppy — a cute puppy illustration drawn with code.

Procedurally draws a cute cartoon puppy (floppy ears, big round eyes,
tiny paws, soft colours) and writes /output/entry.png (or $ENTRY_OUTPUT).
Fully deterministic: fixed coordinates, no randomness, so two runs
produce byte-identical PNGs.

Pure Python standard library only — no Pillow, no third-party package.
The grader runs this in a pinned image without Pillow installed, so the
drawing is done with a small software rasterizer (scanline ellipse /
polygon fills, thick lines, arcs) and the PNG is encoded by hand with
zlib + struct.

Gate: whole PNG, at most 1 MiB and 1024x1024 px — this is 1024x1024.
"""

import math
import os
import struct
import zlib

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


class Canvas:
    """A 1024x1024 RGB image held as a flat bytearray.

    Drawing is done with horizontal spans: every primitive reduces to
    filling pixel runs on a row, which slice assignment makes fast
    enough in pure Python.
    """

    def __init__(self, color):
        self.pixels = bytearray(color * (SIZE * SIZE))

    def hspan(self, y, x0, x1, color):
        """Fill pixels x0..x1 (inclusive) on row y with color."""
        if y < 0 or y >= SIZE:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= SIZE:
            x1 = SIZE - 1
        if x0 > x1:
            return
        base = (y * SIZE + x0) * 3
        self.pixels[base:base + (x1 - x0 + 1) * 3] = color * (x1 - x0 + 1)

    def fill_ellipse(self, x0, y0, x1, y1, color):
        """Fill the ellipse inside bbox [x0, y0, x1, y1] (inclusive).

        Each row is sampled at the point of its vertical extent nearest
        the centre (the pixel-centre rule Pillow's ellipse fill follows),
        unioned with the integer-row chord, so the top/bottom rows get
        their proper span instead of a single pixel.
        """
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        a = (x1 - x0) / 2.0
        b = (y1 - y0) / 2.0
        if a <= 0 or b <= 0:
            return
        top = max(0, math.ceil(y0))
        bottom = min(SIZE - 1, math.floor(y1))
        for y in range(top, bottom + 1):
            # Widest chord over the row's vertical extent [y-0.5, y+0.5].
            y_star = cy
            if y_star < y - 0.5:
                y_star = y - 0.5
            elif y_star > y + 0.5:
                y_star = y + 0.5
            dy = (y_star - cy) / b
            if abs(dy) > 1.0:
                continue
            dx = a * math.sqrt(1.0 - dy * dy)
            left = math.ceil(cx - dx)
            right = math.floor(cx + dx)
            # Union with the integer-row chord (its rounded ends).
            dy2 = (y - cy) / b
            if abs(dy2) <= 1.0:
                dx2 = a * math.sqrt(1.0 - dy2 * dy2)
                left = min(left, round(cx - dx2))
                right = max(right, round(cx + dx2))
            self.hspan(y, left, right, color)

    def fill_circle(self, cx, cy, r, color):
        """Fill a disc of radius r around (cx, cy)."""
        self.fill_ellipse(cx - r, cy - r, cx + r, cy + r, color)

    def fill_polygon(self, points, color):
        """Scanline-fill a polygon given as [(x, y), ...].

        A scanline is taken at the pixel centre (y + 0.5); an edge
        crosses it when the centre lies strictly above the edge's
        lower end and at or below its upper end, so a vertex sitting
        exactly on a scanline is counted once and a line's
        first/last rows land where Pillow puts them.
        """
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        top = max(0, math.ceil(min(ys) - 0.5))
        bottom = min(SIZE - 1, math.floor(max(ys) - 0.5))
        n = len(points)
        for y in range(top, bottom + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if (y1 < yc <= y2) or (y2 < yc <= y1):
                    t = (yc - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            if len(xs) < 2:
                continue
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hspan(y, math.ceil(xs[i]), math.floor(xs[i + 1]), color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        """Draw a line of the given width, centred on the segment.

        Butt caps, like Pillow's line: the stroke is a polygon whose
        ends stop half a pixel past each endpoint, shifted half a
        pixel against the normal so the filled span lands where
        Pillow's does (e.g. a 4-wide vertical line at x=512 fills
        511..514).
        """
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        r = width / 2.0
        if length == 0:
            self.fill_circle(x0, y0, r, color)
            return
        nx = -dy / length * r
        ny = dx / length * r
        ex = dx / length * 0.5
        ey = dy / length * 0.5
        sx = -nx * 0.5 / r
        sy = -ny * 0.5 / r
        self.fill_polygon(
            [
                (x0 + nx + sx - ex, y0 + ny + sy - ey),
                (x1 + nx + sx + ex, y1 + ny + sy + ey),
                (x1 - nx + sx + ex, y1 - ny + sy + ey),
                (x0 - nx + sx - ex, y0 - ny + sy - ey),
            ],
            color,
        )

    def arc(self, x0, y0, x1, y1, start_deg, end_deg, width, color):
        """Draw an arc stroke of the given width.

        Angles are in degrees, 0 = 3 o'clock, increasing clockwise
        (y grows downwards), matching Pillow's ImageDraw.arc. The
        stroke runs INWARD from the ellipse outline — the filled
        region is the annular sector between the outer ellipse and
        an inner ellipse shrunk by width-1 in each radius — so it is
        tiled with quads between consecutive sample angles.
        """
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        a = (x1 - x0) / 2.0
        b = (y1 - y0) / 2.0
        if a <= 0 or b <= 0:
            return
        if end_deg < start_deg:
            end_deg += 360.0
        ai = a - (width - 1)
        bi = b - (width - 1)
        if ai <= 0 or bi <= 0:
            return
        step = math.degrees(1.0 / max(a, b))
        t = start_deg
        while t < end_deg:
            t1 = min(t + step, end_deg)
            r0 = math.radians(t)
            r1 = math.radians(t1)
            # Pillow strokes an arc as a polygon built from integer
            # outline points, so the quad corners are rounded to the
            # pixel grid the same way — this lands the cap and edge
            # pixels where Pillow puts them.
            self.fill_polygon(
                [
                    (round(cx + a * math.cos(r0)), round(cy + b * math.sin(r0))),
                    (round(cx + a * math.cos(r1)), round(cy + b * math.sin(r1))),
                    (round(cx + ai * math.cos(r1)), round(cy + bi * math.sin(r1))),
                    (round(cx + ai * math.cos(r0)), round(cy + bi * math.sin(r0))),
                ],
                color,
            )
            t = t1

    def rounded_rectangle(self, x0, y0, x1, y1, radius, color):
        """Fill a rectangle with rounded corners of the given radius.

        The two straight bars are filled row by row, first and last
        rows inclusive, like Pillow's rounded rectangle; the four
        corner discs finish the shape.
        """
        r = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        # Vertical middle bar: full height, between the corner arcs.
        for y in range(max(0, math.ceil(y0)), min(SIZE - 1, math.floor(y1)) + 1):
            self.hspan(y, math.ceil(x0 + r), math.floor(x1 - r), color)
        # Horizontal middle bar: full width, between the corner arcs.
        for y in range(
            max(0, math.ceil(y0 + r)), min(SIZE - 1, math.floor(y1 - r)) + 1
        ):
            self.hspan(y, math.ceil(x0), math.floor(x1), color)
        # Four corner discs.
        self.fill_circle(x0 + r, y0 + r, r, color)
        self.fill_circle(x1 - r, y0 + r, r, color)
        self.fill_circle(x0 + r, y1 - r, r, color)
        self.fill_circle(x1 - r, y1 - r, r, color)


def draw_puppy(c):
    # --- backdrop halo ---
    c.fill_ellipse(112, 92, 912, 892, HALO)

    # --- wagging tail (right side) ---
    c.arc(660, 600, 960, 880, 270, 60, 46, FUR_DARK)
    c.fill_ellipse(868, 592, 936, 660, CREAM)

    # --- body (sitting) ---
    c.fill_ellipse(292, 580, 732, 920, FUR)
    c.fill_ellipse(402, 680, 622, 920, CREAM)

    # --- back paws at the base ---
    c.fill_ellipse(312, 850, 452, 928, FUR)
    c.fill_ellipse(572, 850, 712, 928, FUR)
    for cx in (356, 396):
        c.fill_ellipse(cx - 11, 890, cx + 11, 912, PINK_SOFT)
    for cx in (628, 668):
        c.fill_ellipse(cx - 11, 890, cx + 11, 912, PINK_SOFT)

    # --- front legs / tiny paws ---
    c.rounded_rectangle(428, 760, 500, 920, 34, FUR)
    c.rounded_rectangle(524, 760, 596, 920, 34, FUR)
    c.fill_ellipse(440, 884, 488, 922, CREAM)
    c.fill_ellipse(536, 884, 584, 922, CREAM)

    # --- floppy ears (long, hanging on both sides of the head) ---
    c.fill_ellipse(258, 300, 386, 560, FUR_DARK)
    c.fill_ellipse(638, 300, 766, 560, FUR_DARK)
    c.fill_ellipse(286, 330, 366, 520, (150, 100, 62))

    # --- head ---
    c.fill_ellipse(302, 210, 722, 630, FUR)
    # brown patch over the left eye
    c.fill_ellipse(330, 300, 470, 460, FUR_DARK)
    c.fill_ellipse(330, 300, 470, 400, FUR_DARK)

    # --- blush ---
    c.fill_ellipse(336, 520, 404, 564, PINK_SOFT)
    c.fill_ellipse(620, 520, 688, 564, PINK_SOFT)

    # --- eyes (big and round) ---
    for cx in (412, 612):
        c.fill_ellipse(cx - 54, 380, cx + 54, 484, WHITE)
        c.fill_ellipse(cx - 35, 398, cx + 35, 466, DARK)
        c.fill_ellipse(cx - 12, 406, cx + 16, 434, WHITE)

    # --- muzzle ---
    c.fill_ellipse(432, 490, 592, 600, CREAM)
    # nose
    c.fill_ellipse(486, 496, 538, 534, DARK)
    c.fill_ellipse(496, 502, 512, 516, WHITE)
    # smile
    c.arc(478, 530, 512, 566, 0, 180, 6, DARK)
    c.arc(512, 530, 546, 566, 0, 180, 6, DARK)
    # happy tongue
    c.rounded_rectangle(494, 556, 530, 606, 16, PINK)
    c.thick_line(512, 560, 512, 600, 4, (232, 120, 140))

    # --- red collar with a gold tag ---
    c.arc(400, 560, 624, 700, 20, 160, 26, RED)
    c.fill_ellipse(494, 668, 530, 704, GOLD)
    c.fill_ellipse(506, 680, 518, 692, DARK)

    # --- little bone at the puppy's side ---
    c.fill_ellipse(742, 852, 772, 882, CREAM)
    c.fill_ellipse(742, 884, 772, 914, CREAM)
    c.fill_ellipse(850, 852, 880, 882, CREAM)
    c.fill_ellipse(850, 884, 880, 914, CREAM)
    c.rounded_rectangle(748, 866, 874, 900, 16, CREAM)


def _chunk(typ, data):
    """One PNG chunk: length + type + data + CRC32 of type+data."""
    return (
        struct.pack(">I", len(data))
        + typ
        + data
        + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    )


def encode_png(canvas):
    """Encode the canvas as a PNG: IHDR, one IDAT, IEND.

    Truecolour (colour type 2), 8 bits per channel, filter 0 on every
    scanline — the simplest valid PNG, and zlib does the compressing.
    """
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    raw = bytearray()
    pixels = canvas.pixels
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter type 0: none
        raw += pixels[y * stride:(y + 1) * stride]
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


def _decode_png(data):
    """Decode PNG bytes with a minimal decoder; return (width, height).

    Parses the chunks, inflates the IDAT data with zlib and reverses
    the per-scanline filters (all five types), so the check proves
    the bytes we wrote are a real, decodable image — not just a
    well-formed header. Raises ValueError on anything malformed.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("output is not a PNG (bad signature)")
    pos = len(PNG_SIGNATURE)
    width = height = depth = colour = None
    idat = bytearray()
    seen_iend = False
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise ValueError("truncated PNG chunk %r" % typ)
        body = data[pos + 8:pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length:end])
        if zlib.crc32(typ + body) & 0xFFFFFFFF != crc:
            raise ValueError("bad CRC in PNG chunk %r" % typ)
        if typ == b"IHDR":
            if length != 13:
                raise ValueError("bad IHDR length")
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            seen_iend = True
            break
        pos = end
    if width is None:
        raise ValueError("output has no IHDR chunk")
    if not seen_iend:
        raise ValueError("output has no IEND chunk")
    if depth != 8 or colour != 2:
        raise ValueError(
            "output is depth %d colour type %d, expected 8-bit RGB"
            % (depth, colour)
        )
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise ValueError("IDAT does not inflate: %s" % exc)
    stride = width * 3
    if len(raw) != height * (1 + stride):
        raise ValueError(
            "inflated data is %d bytes, expected %d"
            % (len(raw), height * (1 + stride))
        )
    # Reverse the filters row by row.
    prev = bytearray(stride)
    for y in range(height):
        row = raw[y * (1 + stride):(y + 1) * (1 + stride)]
        ftype = row[0]
        cur = bytearray(row[1:])
        if ftype == 0:
            pass
        elif ftype == 1:
            for i in range(3, stride):
                cur[i] = (cur[i] + cur[i - 3]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - 3] if i >= 3 else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = cur[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (cur[i] + pr) & 0xFF
        else:
            raise ValueError("unknown PNG filter type %d" % ftype)
        prev = cur
    return width, height


def self_check(data):
    """Validate the encoded PNG against the competition gate; return it.

    Checks the PNG signature, the 1 MiB size cap, and — by decoding
    the bytes we just encoded — the dimensions and colour type.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("output is not a PNG (bad signature)")
    if len(data) > MAX_BYTES:
        raise ValueError(
            "output PNG would be %d bytes, limit is %d" % (len(data), MAX_BYTES)
        )
    width, height = _decode_png(data)
    if (width, height) != (SIZE, SIZE):
        raise ValueError(
            "output is %dx%d, expected %dx%d" % (width, height, SIZE, SIZE)
        )
    return data


def main():
    canvas = Canvas(BG)
    draw_puppy(canvas)
    data = self_check(encode_png(canvas))
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    if os.path.isdir(out):
        raise SystemExit(f"ENTRY_OUTPUT {out!r} is a directory")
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
