"""Draws the onsite pictures: Hermes in marble, at work on a laptop.

Run it from the repo's root:

    uv run --no-project --with pillow --with numpy --with fonttools \
        --with brotli --with uharfbuzz python docs/brand/make-art.py

It reads hermes-marble.png, a grey photograph of the statue on black,
and writes four pictures:

    docs/brand/hero.png        the site's hero, 2400 by 1200
    docs/brand/banner.png      the plugin catalog's picture, 1200 by 600
    site/static/social.png     the picture shown when a page is shared
    docs/brand/readme-art.png  the middle of the share picture, which
                               make-brand.py sets beside the headline

Each one is the marble in full tone on the flat blue ground, with
worn line work behind it and one yellow ring. hermes-marble.md says
how the marble itself was made.

It needs rsvg-convert (librsvg) for the line work.
"""

from __future__ import annotations

import io
import math
import subprocess
import tempfile

from pathlib import Path

import numpy as np
import uharfbuzz as hb

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter
from PIL import ImageOps


# ---- Constants --------------------------------------------------------

BRAND = Path(__file__).parent
STATIC = BRAND.parent.parent / "site" / "static"
FONTS = STATIC / "fonts"

MARBLE_FILE = BRAND / "hermes-marble.png"
MONO_FILE = FONTS / "geist-mono-latin-500-normal.woff2"
DISPLAY_FILE = FONTS / "oswald-latin-wght-normal.woff2"

HERO_FILE = BRAND / "hero.png"
BANNER_FILE = BRAND / "banner.png"
SOCIAL_FILE = STATIC / "social.png"
README_FILE = BRAND / "readme-art.png"

HERO_SIZE = (2400, 1200)
BANNER_SIZE = (1200, 600)
SOCIAL_SIZE = (1200, 630)

# The part of the share picture the README shows: its middle, as
# wide as the blue half of readme.svg and as tall as that picture.
README_BOX = (295, 15, 905, 615)

# Colours, from site/static/onsite.css.
GROUND = "#0000f2"
INK = "#e9ebff"
SIGNAL = "#ffe600"
SHADOW = "#00008c"

GROUND_RGB = (0, 0, 242)
INK_RGB = (233, 235, 255)

# The marble is this many pixels tall. Points on it are measured on
# the file itself.
MARBLE_HEIGHT = 1536
MARBLE_SCREEN = (760, 502)
MARBLE_LEFT_WING = (211, 75)
MARBLE_RIGHT_WING = (557, 135)

# The marble's tone curve: black point, white point, gamma.
BLACK = 0.035
WHITE = 0.93
GAMMA = 0.92

# The marble's colours, from deepest shadow to highlight. Each stop
# is "tone, red, green, blue".
STOPS = [
    (0.00, 0, 0, 150),
    (0.30, 26, 34, 232),
    (0.62, 150, 160, 250),
    (1.00, 250, 250, 255),
]

# Tones below this are backdrop, not stone.
FLOOR = 0.05
CLOSE = 11

# How strongly the line work behind the stone prints.
BACK_STRENGTH = 0.62

# Wear: how far lines wander, in pixels, and how much ink is lost.
BACK_WOBBLE = 1.6
BACK_LOSS = 0.55
RING_LOSS = 0.5
FRONT_WOBBLE = 0.9
FRONT_LOSS = 0.0

# How many specks of dust a picture of 1680 by 1120 gets.
DUST = 2600
DUST_AREA = 1680 * 1120

LINE = 2
MONO_SIZE = 30
NOTE_SIZE = 20
LABEL_SIZE = 22
LABEL_TRACK = 3
LABEL_WEIGHT = 500

# The faint edge a label gets where it crosses the yellow ring: how
# wide the edge is drawn, how far it is blurred and how strong it is.
HALO_WIDTH = 5
HALO_BLUR = 1.2
HALO_STRENGTH = 0.85

WINDOW_WIDTH = 500
ROW = 54
ROWS = [
    ("folder", "src"),
    ("folder", "tests"),
    ("file", "package.json"),
    ("file", "README.md"),
]
WINDOW_TITLE = "~/work/app"
CHIP = "onsite: laptop"

SEED = 7


# ---- Fonts ------------------------------------------------------------

def load_font(path: Path, weight: int | None = None) -> hb.Font:
    packed = TTFont(path)
    packed.flavor = None

    plain = io.BytesIO()
    packed.save(plain)

    font = hb.Font(hb.Face(hb.Blob(plain.getvalue())))

    if weight is not None:
        font.set_variations({"wght": weight})

    return font


def number(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")

    if text == "-0":
        return "0"

    return text


def text_path(
    font: hb.Font,
    text: str,
    size: float,
    x: float,
    baseline: float,
    track: float = 0.0,
) -> tuple[str, float]:
    """Text as one SVG path, and how wide it ran."""
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()

    hb.shape(font, buffer)

    scale = size / font.face.upem
    path = SVGPathPen(None, ntos=number)
    cursor = 0.0
    extra = 0.0

    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
        place = (
            scale, 0, 0, -scale,
            x + (cursor + position.x_offset) * scale + extra,
            baseline,
        )

        font.draw_glyph_with_pen(info.codepoint, TransformPen(path, place))

        cursor += position.x_advance
        extra += track

    return path.getCommands(), cursor * scale + extra


# ---- Drawing: small parts ---------------------------------------------

def line(points: list[tuple[float, float]], colour: str, **more) -> str:
    width = more.pop("stroke_width", LINE)
    extra = "".join(
        f' {key.replace("_", "-")}="{value}"' for key, value in more.items()
    )
    spots = " ".join(f"{number(x)},{number(y)}" for x, y in points)

    return (
        f'  <polyline points="{spots}" fill="none" stroke="{colour}" '
        f'stroke-width="{width}"{extra} />\n'
    )


def rect(x, y, w, h, fill="none", stroke="none", width=LINE) -> str:
    return (
        f'  <rect x="{number(x)}" y="{number(y)}" width="{number(w)}" '
        f'height="{number(h)}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{width}" />\n'
    )


def circle(cx, cy, r, fill="none", stroke=INK, width=LINE, dash="") -> str:
    extra = f' stroke-dasharray="{dash}"' if dash else ""

    return (
        f'  <circle cx="{number(cx)}" cy="{number(cy)}" r="{number(r)}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"{extra} />\n'
    )


def shape(path: str, fill: str) -> str:
    return f'  <path fill="{fill}" d="{path}" />\n'


def note(
    fonts: dict,
    text: str,
    x: float,
    y: float,
    colour: str = INK,
    size: float = NOTE_SIZE,
) -> str:
    """A line of mono text."""
    path, _ = text_path(fonts["mono"], text, size, x, y)

    return shape(path, colour)


def label(
    fonts: dict,
    text: str,
    x: float,
    y: float,
    halo: bool = False,
) -> str:
    """A spaced capital label in the display face.

    With a halo it gets a faint soft edge of the ground colour, for a
    label that crosses the yellow ring.
    """
    path, _ = text_path(
        fonts["label"], text, LABEL_SIZE, x, y, LABEL_TRACK,
    )
    body = ""

    if halo:
        body += (
            f'  <path d="{path}" fill="none" stroke="{GROUND}" '
            f'stroke-width="{HALO_WIDTH}" stroke-linejoin="round" '
            f'opacity="{HALO_STRENGTH}" filter="url(#soft)" />\n'
        )

    return body + shape(path, INK)


def tag(fonts: dict, text: str, x: float, y: float) -> str:
    """A yellow slip with blue words on it."""
    _, wide = text_path(fonts["mono"], text, NOTE_SIZE, 0, 0)

    body = rect(x, y - 24, wide + 24, 34, fill=SIGNAL)
    body += note(fonts, text, x + 12, y, GROUND)

    return body


def polar(cx: float, cy: float, r: float, degrees: float):
    angle = math.radians(degrees)

    return (cx + r * math.cos(angle), cy + r * math.sin(angle))


# ---- Drawing: flourishes ----------------------------------------------

def cross(x: float, y: float, arm: float = 16) -> str:
    body = line([(x - arm, y), (x + arm, y)], INK)
    body += line([(x, y - arm), (x, y + arm)], INK)

    return body


def grid(x, y, w, h, step, faint=0.45) -> str:
    """Squared paper: fine lines, every fifth one firmer."""
    body = ""
    count = 0
    at = x

    while at <= x + w + 0.5:
        opacity = 1 if count % 5 == 0 else faint
        body += line(
            [(at, y), (at, y + h)], INK,
            stroke_width=1, opacity=opacity,
        )
        at += step
        count += 1

    count = 0
    at = y

    while at <= y + h + 0.5:
        opacity = 1 if count % 5 == 0 else faint
        body += line(
            [(x, at), (x + w, at)], INK,
            stroke_width=1, opacity=opacity,
        )
        at += step
        count += 1

    return body


def dial(cx, cy, r, count, tall=10, every=5) -> str:
    """Tick marks all round a circle, as on a protractor."""
    body = ""

    for index in range(count):
        degrees = 360 * index / count
        reach = tall * 2 if index % every == 0 else tall

        body += line(
            [polar(cx, cy, r, degrees), polar(cx, cy, r + reach, degrees)],
            INK,
            stroke_width=1.5,
        )

    return body


def arc(cx, cy, r, start, end, width=LINE) -> str:
    x0, y0 = polar(cx, cy, r, start)
    x1, y1 = polar(cx, cy, r, end)
    large = 1 if (end - start) % 360 > 180 else 0

    return (
        f'  <path d="M{number(x0)},{number(y0)} A{number(r)},{number(r)} '
        f'0 {large} 1 {number(x1)},{number(y1)}" fill="none" '
        f'stroke="{INK}" stroke-width="{width}" />\n'
    )


def spokes(cx, cy, near, far, angles) -> str:
    body = ""

    for degrees in angles:
        body += line(
            [polar(cx, cy, near, degrees), polar(cx, cy, far, degrees)],
            INK,
            stroke_width=1,
        )

    return body


def rod(x: float, top: float, bottom: float) -> str:
    """A height rod: an upright with a tick every twenty pixels."""
    body = line([(x, top), (x, bottom)], INK)
    step = 0
    y = top

    while y <= bottom:
        reach = 22 if step % 5 == 0 else 10
        body += line([(x, y), (x - reach, y)], INK, stroke_width=1.5)
        step += 1
        y += 20

    return body


def ring(cx: float, cy: float, r: float, width: float) -> str:
    """The lit o of the mark, behind his shoulders."""
    return circle(cx, cy, r, stroke=SIGNAL, width=width)


# ---- Drawing: the lines that tell the story ---------------------------

def pin(point: tuple[float, float]) -> str:
    """A ringed yellow dot on the laptop's screen."""
    body = circle(point[0], point[1], 13, GROUND, SIGNAL, 4)
    body += circle(point[0], point[1], 4, SIGNAL, "none")

    return body


def lead(points: list[tuple[float, float]]) -> str:
    """The dotted yellow lead from the marble laptop to the window."""
    body = line(points, GROUND, stroke_width=12, stroke_linejoin="round")
    body += line(
        points, SIGNAL,
        stroke_width=5,
        stroke_dasharray="2 12",
        stroke_linecap="round",
        stroke_linejoin="round",
    )
    body += pin(points[0])

    return body


def route(fonts, points, label_x: float) -> str:
    """The dashed line that leaves the picture for the server."""
    body = line(points, GROUND, stroke_width=10, stroke_linejoin="round")
    body += line(points, INK, stroke_dasharray="12 9")
    body += circle(points[0][0], points[0][1], 12, fill=GROUND)
    body += circle(points[0][0], points[0][1], 3.5, INK, "none")

    edge = points[-1][1]

    body += label(fonts, "YOUR SERVER", label_x, edge - 16)
    body += note(fonts, "ssh, as you", label_x, edge + 30)

    return body


def window(fonts: dict, x: float, y: float, halo: bool = False) -> str:
    """A plain old desktop window with the folder in it.

    "halo" is for a window whose caption crosses the yellow ring.
    """
    w = WINDOW_WIDTH
    bar = 52
    foot = 70
    h = bar + 20 + len(ROWS) * ROW + 16 + foot
    scroll = 30

    body = label(fonts, "YOUR COMPUTER", x, y - 18, halo)
    body += rect(x + 12, y + 12, w, h, fill=SHADOW)
    body += rect(x, y, w, h, fill=GROUND, stroke=INK, width=3)

    # The title bar: pinstripes, a close box and the path.
    for stripe in range(6):
        at = y + 12 + stripe * 6
        body += line([(x + 10, at), (x + w - 10, at)], INK)

    body += rect(x + 22, y + 9, 34, 34, fill=GROUND)
    body += rect(x + 28, y + 15, 22, 22, stroke=INK)

    _, wide = text_path(fonts["mono"], WINDOW_TITLE, 26, 0, 0)
    left = x + (w - wide) / 2
    body += rect(left - 16, y + 6, wide + 32, 40, fill=GROUND)
    body += note(fonts, WINDOW_TITLE, left, y + 36, INK, 26)
    body += line([(x, y + bar), (x + w, y + bar)], INK, stroke_width=3)

    # The scroll bar.
    edge = x + w - scroll
    body += line([(edge, y + bar), (edge, y + h - foot)], INK)
    body += rect(edge + 6, y + bar + 34, scroll - 12, 70, fill=INK)
    body += line(
        [(edge, y + bar + 28), (x + w, y + bar + 28)], INK,
    )
    body += line(
        [(edge + 8, y + bar + 19), (edge + 15, y + bar + 9),
         (edge + 22, y + bar + 19)],
        INK,
    )

    # The rows.
    top = y + bar + 20

    for index, (kind, name) in enumerate(ROWS):
        row_top = top + index * ROW
        baseline = row_top + 36
        colour = INK

        if index == 0:
            body += rect(
                x + 14, row_top, w - scroll - 28, ROW - 6, fill=SIGNAL,
            )
            colour = GROUND

        if kind == "folder":
            body += rect(
                x + 34, baseline - 21, 28, 21, stroke=colour, width=2.5,
            )
            body += rect(x + 34, baseline - 28, 13, 7, fill=colour)

        if kind == "file":
            body += rect(
                x + 38, baseline - 26, 20, 26, stroke=colour, width=2.5,
            )

        body += note(fonts, name, x + 82, baseline, colour, MONO_SIZE)

    # The foot: which computer this is.
    rule = y + h - foot
    body += line([(x, rule), (x + w, rule)], INK, stroke_width=3)
    body += circle(x + 38, rule + 35, 9, fill=SIGNAL, stroke="none")
    body += note(fonts, CHIP, x + 62, rule + 46, INK, MONO_SIZE)

    return body


# ---- Raster: rendering and wear ---------------------------------------

def render(body: str, size: tuple[int, int]) -> np.ndarray:
    """An SVG body to straight-alpha pixels, as floats from 0 to 1."""
    width, height = size
    text = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n'
        '  <defs>\n'
        '    <filter id="soft">\n'
        f'      <feGaussianBlur stdDeviation="{HALO_BLUR}" />\n'
        '    </filter>\n'
        '  </defs>\n'
        f'{body}</svg>\n'
    )

    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "layer.svg"
        target = Path(folder) / "layer.png"
        source.write_text(text)

        subprocess.run(
            ["rsvg-convert", str(source), "-o", str(target)],
            check=True,
        )

        picture = Image.open(target).convert("RGBA")
        pixels = np.asarray(picture, dtype=np.float64) / 255.0

    return pixels


def cloud(rng, cell: int, height: int, width: int) -> np.ndarray:
    """Soft noise from 0 to 1, with lumps about "cell" pixels wide."""
    small = rng.random((height // cell + 2, width // cell + 2))
    picture = Image.fromarray((small * 255).astype(np.uint8), "L")
    picture = picture.resize((width, height), Image.BICUBIC)

    return np.asarray(picture, dtype=np.float64) / 255.0


def wander(pixels: np.ndarray, rng, amount: float) -> np.ndarray:
    """Push every line a little off true, as a hand or a press would."""
    height, width = pixels.shape[:2]
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float64)

    xs += (cloud(rng, 90, height, width) - 0.5) * 2 * amount
    ys += (cloud(rng, 90, height, width) - 0.5) * 2 * amount

    xs = np.clip(xs, 0, width - 1.001)
    ys = np.clip(ys, 0, height - 1.001)

    x0 = np.floor(xs).astype(int)
    y0 = np.floor(ys).astype(int)
    fx = (xs - x0)[..., None]
    fy = (ys - y0)[..., None]

    # Work on colour times alpha so edges do not pick up a fringe.
    solid = pixels.copy()
    solid[..., :3] *= solid[..., 3:4]

    top = solid[y0, x0] * (1 - fx) + solid[y0, x0 + 1] * fx
    bottom = solid[y0 + 1, x0] * (1 - fx) + solid[y0 + 1, x0 + 1] * fx
    moved = top * (1 - fy) + bottom * fy

    alpha = np.maximum(moved[..., 3:4], 1e-6)
    moved[..., :3] = np.clip(moved[..., :3] / alpha, 0, 1)

    return moved


def wear(pixels: np.ndarray, rng, wobble: float, loss: float) -> np.ndarray:
    """Wander the lines, then rub some of the ink away in patches."""
    height, width = pixels.shape[:2]
    worn = wander(pixels, rng, wobble)

    patch = (
        cloud(rng, 46, height, width) * 0.7
        + cloud(rng, 11, height, width) * 0.3
    )
    rubbed = np.clip((patch - 0.5) / 0.3, 0, 1)

    grain = rng.random((height // 2 + 1, width // 2 + 1))
    grain = np.repeat(np.repeat(grain, 2, axis=0), 2, axis=1)
    grain = grain[:height, :width]

    fade = 1 - loss * rubbed * 0.6
    holes = grain > loss * rubbed * 0.85

    worn[..., 3] *= fade * holes

    return worn


def lay(base: np.ndarray, layer: np.ndarray, strength=1.0) -> None:
    """Put a layer over the base, in place."""
    alpha = layer[..., 3:4] * strength
    base[...] = base * (1 - alpha) + layer[..., :3] * alpha


# ---- Raster: the marble -----------------------------------------------

def silhouette(tone: np.ndarray) -> np.ndarray:
    """From 0 outside the stone to 1 inside it, shadows and all."""
    lit = Image.fromarray(((tone > FLOOR) * 255).astype(np.uint8), "L")
    lit = lit.filter(ImageFilter.MaxFilter(CLOSE))
    lit = lit.filter(ImageFilter.MinFilter(CLOSE))

    # Flood the backdrop from outside the picture. What the flood
    # cannot reach is the stone.
    flooded = ImageOps.expand(lit, 2, 0)
    ImageDraw.floodfill(flooded, (0, 0), 128)
    flooded = flooded.crop(
        (2, 2, flooded.width - 2, flooded.height - 2),
    )

    inside = Image.fromarray(
        ((np.asarray(flooded) != 128) * 255).astype(np.uint8), "L",
    )
    inside = inside.filter(ImageFilter.GaussianBlur(1.1))

    return np.asarray(inside, dtype=np.float64) / 255.0


def colour_of(tone: np.ndarray) -> np.ndarray:
    """Run the tone through the colour stops."""
    places = [stop[0] for stop in STOPS]
    out = np.zeros(tone.shape + (3,))

    for channel in range(3):
        values = [stop[channel + 1] / 255.0 for stop in STOPS]
        out[..., channel] = np.interp(tone, places, values)

    return out


def marble(tall: int, slices: list) -> np.ndarray:
    """The toned, cut-out marble as straight-alpha pixels."""
    picture = Image.open(MARBLE_FILE).convert("L")

    wide = round(picture.width * tall / picture.height)
    picture = picture.resize((wide, tall), Image.LANCZOS)

    tone = np.asarray(picture, dtype=np.float64) / 255.0
    tone = np.clip((tone - BLACK) / (WHITE - BLACK), 0, 1) ** GAMMA

    pixels = np.dstack([colour_of(tone), silhouette(tone)])

    # Knock a row or two sideways: the brand's glitch.
    for top, height, shift in slices:
        rows = pixels[top:top + height]
        pixels[top:top + height] = np.roll(rows, shift, axis=1)

    return pixels


def place(base: np.ndarray, stone: np.ndarray, x: int, y: int) -> None:
    """Lay the stone on the base at x, y, cropping what hangs off."""
    height, width = base.shape[:2]

    left = max(x, 0)
    top = max(y, 0)
    right = min(x + stone.shape[1], width)
    bottom = min(y + stone.shape[0], height)

    piece = stone[top - y:bottom - y, left - x:right - x]
    under = base[top:bottom, left:right]
    alpha = piece[..., 3:4]

    base[top:bottom, left:right] = under * (1 - alpha) + piece[..., :3] * alpha


def dust(base: np.ndarray, rng) -> None:
    """A scatter of pale specks, thicker in some places than others."""
    height, width = base.shape[:2]
    thick = cloud(rng, 160, height, width)
    ink = np.array(INK_RGB) / 255.0
    specks = round(DUST * width * height / DUST_AREA)

    for _ in range(specks):
        x = int(rng.integers(0, width - 2))
        y = int(rng.integers(0, height - 2))

        if rng.random() > thick[y, x] ** 2 * 1.6:
            continue

        size = 2 if rng.random() > 0.8 else 1
        alpha = 0.25 + rng.random() * 0.5
        spot = base[y:y + size, x:x + size]

        base[y:y + size, x:x + size] = spot * (1 - alpha) + ink * alpha


# ---- Layouts ----------------------------------------------------------
# Each layout says where the stone goes and what is drawn behind it,
# what is drawn in yellow behind it, and what is drawn in front. A
# stone is "height, x, y, slices"; a slice is "top, height, shift" in
# the stone's own rows.

def spot(stone: tuple, point: tuple[int, int]) -> tuple[float, float]:
    """A point measured on the marble file, as a point on the picture."""
    tall, x, y, _ = stone
    scale = tall / MARBLE_HEIGHT

    return (x + point[0] * scale, y + point[1] * scale)


def layout_hero(fonts: dict) -> dict:
    """The whole statue at the left of a long sheet that bleeds right."""
    width, _ = HERO_SIZE
    stone = (1186, 190, -8, [(690, 12, -22), (1000, 8, 30)])

    screen = spot(stone, MARBLE_SCREEN)
    wing = spot(stone, MARBLE_RIGHT_WING)
    cx = 560
    cy = 450

    back = rod(130, 50, 1150)
    back += line([(40, 1150), (width, 1150)], INK, stroke_width=1)
    back += line([(980, cy), (width, cy)], INK, stroke_width=1)

    back += dial(cx, cy, 424, 96)
    back += circle(cx, cy, 560, width=1.5, dash="18 10")
    back += arc(cx, cy, 720, -58, 58, width=1.5)
    back += spokes(cx, cy, 580, 720, range(-45, 50, 15))

    back += grid(1060, 150, 396, 252, 36)
    back += grid(1300, 640, 432, 396, 36)
    back += grid(1980, 180, 360, 360, 36)
    back += circle(1780, cy, 250, width=1.5, dash="3 9")
    back += dial(1780, cy, 250, 72, 8)
    back += arc(1780, cy, 420, 100, 260, width=1.5)
    back += cross(1180, 880)
    back += cross(2180, 820)

    front = route(fonts, [wing, (wing[0] + 70, 96), (width, 96)], 1060)
    front += pin(screen)
    front += tag(fonts, "runs here", screen[0] - 20, screen[1] - 120)

    return {
        "stone": stone,
        "back": back,
        "ring": ring(cx, cy, 390, 18),
        "front": front,
    }


def layout_banner(fonts: dict) -> dict:
    """The statue from the hips up, mid-sheet, with the window cut off."""
    width, _ = BANNER_SIZE
    stone = (1081, 241, 24, [(520, 10, -20)])

    screen = spot(stone, MARBLE_SCREEN)
    wing = spot(stone, MARBLE_LEFT_WING)
    cx = 605
    cy = 402

    back = dial(cx, cy, 380, 96)
    back += circle(cx, cy, 510, width=1.5, dash="18 10")
    back += arc(cx, cy, 650, 200, 340, width=1.5)
    back += spokes(cx, cy, 530, 650, range(210, 340, 15))
    back += grid(939, 96, 252, 216, 36)
    back += rod(150, 190, 600)
    back += cross(1100, 400)

    front = route(fonts, [wing, (wing[0] - 60, 120), (0, 120)], 40)
    front += window(fonts, 855, 469, halo=True)
    front += lead([screen, (width, screen[1])])

    return {
        "stone": stone,
        "back": back,
        "ring": ring(cx, cy, 348, 16),
        "front": front,
    }


def layout_social(fonts: dict) -> dict:
    """The banner's picture, drawn so its middle square stands alone."""
    width, _ = SOCIAL_SIZE
    stone = (886, 301, 6, [(430, 9, -18)])

    screen = spot(stone, MARBLE_SCREEN)
    wing = spot(stone, MARBLE_LEFT_WING)
    cx = 600
    cy = 315

    back = dial(cx, cy, 312, 96)
    back += circle(cx, cy, 420, width=1.5, dash="18 10")
    back += arc(cx, cy, 540, 200, 340, width=1.5)
    back += spokes(cx, cy, 440, 540, range(210, 340, 15))
    back += grid(950, 80, 216, 180, 36)
    back += rod(150, 190, 630)
    back += cross(1080, 380)

    front = route(fonts, [wing, (wing[0] - 50, 100), (0, 100)], 40)
    front += window(fonts, 930, 470)
    front += lead([screen, (width, screen[1])])

    return {
        "stone": stone,
        "back": back,
        "ring": ring(cx, cy, 285, 14),
        "front": front,
    }


# ---- Run --------------------------------------------------------------

def build(plan: dict, size: tuple[int, int]) -> Image.Image:
    """Lay one picture's parts down in order and return it."""
    width, height = size
    rng = np.random.default_rng(SEED)

    base = np.zeros((height, width, 3))
    base[...] = np.array(GROUND_RGB) / 255.0

    back = wear(render(plan["back"], size), rng, BACK_WOBBLE, BACK_LOSS)
    lay(base, back, BACK_STRENGTH)

    yellow = wear(render(plan["ring"], size), rng, BACK_WOBBLE, RING_LOSS)
    lay(base, yellow)

    tall, x, y, slices = plan["stone"]
    place(base, marble(tall, slices), x, y)

    front = wear(render(plan["front"], size), rng, FRONT_WOBBLE, FRONT_LOSS)
    lay(base, front)

    dust(base, rng)

    return Image.fromarray((base * 255).round().astype(np.uint8), "RGB")


def main() -> None:
    fonts = {
        "mono": load_font(MONO_FILE),
        "label": load_font(DISPLAY_FILE, LABEL_WEIGHT),
    }

    build(layout_hero(fonts), HERO_SIZE).save(HERO_FILE)
    print(f"wrote {HERO_FILE.name}")

    build(layout_banner(fonts), BANNER_SIZE).save(BANNER_FILE)
    print(f"wrote {BANNER_FILE.name}")

    social = build(layout_social(fonts), SOCIAL_SIZE)
    social.save(SOCIAL_FILE)
    print(f"wrote {SOCIAL_FILE.name}")

    social.crop(README_BOX).save(README_FILE)
    print(f"wrote {README_FILE.name}")


main()
