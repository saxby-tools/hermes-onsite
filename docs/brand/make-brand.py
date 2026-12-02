"""Draws the onsite brand files from the two fonts.

Every letter is written out as a shape, so the files need no font
installed. Run it from the repo's root:

    uv run --no-project --with fonttools --with brotli \
        --with uharfbuzz python docs/brand/make-brand.py

It writes these files into docs/brand/:

    mark.svg            "On, lit" on its blue tile, for any ground
    mark-blue.svg       the mark in one colour, for light grounds
    mark-pale.svg       the mark in one colour, for blue and dark
    wordmark.svg        the word, o lit, for blue and dark grounds
    wordmark-paper.svg  the word, o in blue, for pale grounds
    wordmark-blue.svg   the word in one colour, for light grounds
    wordmark-pale.svg   the word in one colour, for blue and dark
    readme.svg          the picture at the top of the README

The README's picture shows readme-art.png, which make-art.py makes.
Run that first.

make-icons.sh then turns the mark and the README's picture into the
PNG and ICO files the site and the README need.
"""

from __future__ import annotations

import io

from pathlib import Path

import uharfbuzz as hb

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


# ---- Constants --------------------------------------------------------

BRAND = Path(__file__).parent

FONTS = BRAND.parent.parent / "site" / "static" / "fonts"

MONO_FILE = FONTS / "geist-mono-latin-500-normal.woff2"

DISPLAY_FILE = FONTS / "oswald-latin-wght-normal.woff2"

ART_FILE = "readme-art.png"

# Colours, from site/static/onsite.css.
FIELD = "#0000f2"
PAPER = "#f2f2f2"
PALE = "#f2f2f2"
SIGNAL = "#ffe600"
NAVY = "#06066b"

# The mark: a tile of 64 units. The n is 28.5 units tall. The gap
# between the two letters is half of what the font sets.
TILE = 64
MARK_N_HEIGHT = 28.5
MARK_GAP_SHARE = 0.5

# What the site's stylesheet and footer use to draw the same mark in
# live type. This script fails if its own numbers drift from them.
SITE_MARK_SIZE = 52.39
SITE_MARK_BASELINE = 46.25
SITE_MARK_O_X = 3.0
SITE_MARK_N_X = 30.92
SITE_MARK_SLACK = 0.1

WORD = "onsite"
WORD_SIZE = 40

README_WIDTH = 1200
README_HEIGHT = 600

HEADLINE = [
    "OPEN A FOLDER ON",
    "YOUR COMPUTER.",
    "YOUR SERVER\u2019S HERMES",
    "WORKS THERE.",
]
HEADLINE_SIZE = 52
HEADLINE_LEADING = 62
HEADLINE_WEIGHT = 300
HEADLINE_TRACK = 1
HEADLINE_TOP = 232

# The art fills the right of the picture, from ART_EDGE to the far
# side. A yellow bar marks the edge: the door.
ART_EDGE = 590
DOOR_WIDTH = 8

LABEL = "COMMUNITY PLUGIN"
LABEL_SIZE = 24
LABEL_WEIGHT = 500
LABEL_TRACK = 3

MARGIN = 64

LICENSE_NOTE = (
    "\n\n    The letters are outlines of Geist Mono Medium, which is"
    "\n    under the SIL Open Font License 1.1."
)


# ---- Fonts ------------------------------------------------------------

def load_font(path: Path, weight: int | None = None) -> hb.Font:
    """Open a WOFF2 file for shaping, at one weight if it has many."""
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


def shape(font: hb.Font, text: str) -> list[tuple[int, float, float]]:
    """Each glyph's id, where it starts and how far it advances."""
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()

    hb.shape(font, buffer)

    glyphs = []
    cursor = 0.0

    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
        glyphs.append((
            info.codepoint,
            cursor + position.x_offset,
            position.x_advance,
        ))
        cursor += position.x_advance

    return glyphs


def draw(
    font: hb.Font,
    text: str,
    size: float,
    x: float,
    baseline: float,
    track: float = 0.0,
) -> tuple[str, tuple[float, float, float, float], float]:
    """Text as one SVG path, with its ink box and its full advance.

    The ink box is (left, top, right, bottom) in the picture's own
    units, where y grows downward.
    """
    scale = size / font.face.upem
    path = SVGPathPen(None, ntos=number)
    bounds = BoundsPen(None)
    extra = 0.0
    advance = 0.0

    for glyph, start, step in shape(font, text):
        place = (scale, 0, 0, -scale, x + start * scale + extra, baseline)

        font.draw_glyph_with_pen(glyph, TransformPen(path, place))
        font.draw_glyph_with_pen(glyph, TransformPen(bounds, place))

        advance = (start + step) * scale + extra
        extra += track

    left, top, right, bottom = bounds.bounds

    return path.getCommands(), (left, top, right, bottom), advance


# ---- Writing ----------------------------------------------------------

def svg(
    name: str,
    width: float,
    height: float,
    title: str,
    note: str,
    body: str,
    sized: bool = False,
) -> None:
    size = ""

    if sized:
        size = f'\n  width="{number(width)}"\n  height="{number(height)}"'

    text = f"""<svg
  xmlns="http://www.w3.org/2000/svg"{size}
  viewBox="0 0 {number(width)} {number(height)}"
  role="img"
>
  <title>{title}</title>
  <!--
    {note}

    Made by docs/brand/make-brand.py. Do not edit by hand.
  -->
{body}</svg>
"""

    (BRAND / name).write_text(text)
    print(f"wrote docs/brand/{name}")


def shape_tag(path: str, fill: str) -> str:
    return f'  <path fill="{fill}" d="{path}" />\n'


# ---- The mark ---------------------------------------------------------

def mark_letters(mono: hb.Font) -> tuple[str, str]:
    """The o and the n, placed on the tile.

    Both letters share one size and one baseline. The size makes the
    n 28.5 units tall. The pair is centred across the tile, and
    centred up and down on the n, which has a flat top and foot.
    """
    probe = 1000.0
    _, n_box, _ = draw(mono, "n", probe, 0, 0)
    size = MARK_N_HEIGHT * probe / (n_box[3] - n_box[1])

    _, o_box, o_advance = draw(mono, "o", size, 0, 0)
    _, n_box, _ = draw(mono, "n", size, 0, 0)

    natural_gap = (o_advance - o_box[2]) + n_box[0]
    gap = natural_gap * MARK_GAP_SHARE

    o_width = o_box[2] - o_box[0]
    n_width = n_box[2] - n_box[0]
    start = (TILE - (o_width + gap + n_width)) / 2

    o_x = start - o_box[0]
    n_x = start + o_width + gap - n_box[0]
    baseline = TILE / 2 + MARK_N_HEIGHT / 2

    check_site_numbers(size, baseline, o_x, n_x)

    o_path, _, _ = draw(mono, "o", size, o_x, baseline)
    n_path, _, _ = draw(mono, "n", size, n_x, baseline)

    return o_path, n_path


def check_site_numbers(
    size: float,
    baseline: float,
    o_x: float,
    n_x: float,
) -> None:
    pairs = [
        ("size", size, SITE_MARK_SIZE),
        ("baseline", baseline, SITE_MARK_BASELINE),
        ("o x", o_x, SITE_MARK_O_X),
        ("n x", n_x, SITE_MARK_N_X),
    ]

    for label, here, there in pairs:
        if abs(here - there) > SITE_MARK_SLACK:
            raise SystemExit(
                f"The mark's {label} is {here:.2f} here and {there} in "
                "site/static/onsite.css and site/layouts/foot.ejs. "
                "Change both or neither."
            )


def write_marks(mono: hb.Font) -> tuple[str, str]:
    o_path, n_path = mark_letters(mono)
    tile = f'  <rect width="{TILE}" height="{TILE}" fill="{FIELD}" />\n'

    svg(
        "mark.svg", TILE, TILE, "onsite",
        'The onsite mark, "On, lit": the letters o and n on a blue\n'
        "    tile, with the o lit in yellow. Full colour, on its own\n"
        "    tile, for any ground." + LICENSE_NOTE,
        tile + shape_tag(o_path, SIGNAL) + shape_tag(n_path, PALE),
    )
    svg(
        "mark-blue.svg", TILE, TILE, "onsite",
        "The onsite mark in one colour, for light grounds. Nothing is\n"
        "    lit in one colour." + LICENSE_NOTE,
        shape_tag(o_path + n_path, FIELD),
    )
    svg(
        "mark-pale.svg", TILE, TILE, "onsite",
        "The onsite mark in one colour, for blue and dark grounds.\n"
        "    Nothing is lit in one colour." + LICENSE_NOTE,
        shape_tag(o_path + n_path, PALE),
    )

    return o_path, n_path


# ---- The wordmark -----------------------------------------------------

def word_letters(
    mono: hb.Font,
    size: float,
    x: float,
    baseline: float,
) -> tuple[str, str, tuple[float, float, float, float]]:
    """The lit o, the rest of the word, and the whole word's ink box."""
    first, first_box, advance = draw(mono, WORD[0], size, x, baseline)
    rest, rest_box, _ = draw(mono, WORD[1:], size, x + advance, baseline)

    box = (
        min(first_box[0], rest_box[0]),
        min(first_box[1], rest_box[1]),
        max(first_box[2], rest_box[2]),
        max(first_box[3], rest_box[3]),
    )

    return first, rest, box


def write_wordmarks(mono: hb.Font) -> None:
    # Draw once to learn the ink box, then again with that box's top
    # left corner at the picture's corner.
    _, _, box = word_letters(mono, WORD_SIZE, 0, 0)
    first, rest, box = word_letters(mono, WORD_SIZE, -box[0], -box[1])

    width = box[2]
    height = box[3]

    versions = [
        ("wordmark.svg", SIGNAL, PALE,
         "The onsite wordmark, for blue and dark grounds. The o is lit\n"
         "    in the signal yellow."),
        ("wordmark-paper.svg", FIELD, NAVY,
         "The onsite wordmark, for pale grounds. Yellow cannot be read\n"
         "    there, so the o is lit in blue and the rest is navy."),
        ("wordmark-blue.svg", FIELD, FIELD,
         "The onsite wordmark in one colour, for light grounds."),
        ("wordmark-pale.svg", PALE, PALE,
         "The onsite wordmark in one colour, for blue and dark grounds."),
    ]

    for name, lit, plain, note in versions:
        svg(
            name, width, height, "onsite",
            note + LICENSE_NOTE,
            shape_tag(first, lit) + shape_tag(rest, plain),
        )


# ---- The pictures -----------------------------------------------------

def write_readme(fonts: dict) -> None:
    """The promise on paper, beside Hermes in marble.

    The left of the picture is paper, with the words. The right is
    the art as make-art.py drew it. A yellow bar stands between
    them, where a door would be. A README has no large type of its
    own, so this picture carries the headline. The catalog and the
    share picture do not: their pages set the words themselves.
    """
    art_width = README_WIDTH - ART_EDGE

    body = (
        f'  <rect width="{README_WIDTH}" height="{README_HEIGHT}" '
        f'fill="{PAPER}" />\n'
    )
    body += (
        f'  <image href="{ART_FILE}" x="{ART_EDGE}" y="0" '
        f'width="{art_width}" height="{README_HEIGHT}" />\n'
    )
    body += (
        f'  <rect x="{ART_EDGE - DOOR_WIDTH}" y="0" '
        f'width="{DOOR_WIDTH}" height="{README_HEIGHT}" fill="{SIGNAL}" />\n'
    )

    # Two knocked-out rows at the left edge, as on the marble.
    body += f'  <rect x="0" y="150" width="34" height="12" fill="{FIELD}" />\n'
    body += (
        f'  <rect x="0" y="470" width="20" height="26" '
        f'fill="{FIELD}" opacity="0.5" />\n'
    )

    label, _, _ = draw(
        fonts["label"], LABEL, LABEL_SIZE, MARGIN, 92, LABEL_TRACK,
    )
    body += shape_tag(label, FIELD)

    for index, line in enumerate(HEADLINE):
        text, _, _ = draw(
            fonts["headline"], line, HEADLINE_SIZE, MARGIN,
            HEADLINE_TOP + index * HEADLINE_LEADING,
            HEADLINE_TRACK,
        )
        body += shape_tag(text, FIELD)

    first, rest, _ = word_letters(
        fonts["mono"], WORD_SIZE, MARGIN, README_HEIGHT - MARGIN,
    )
    body += shape_tag(first, FIELD) + shape_tag(rest, NAVY)

    svg(
        "readme.svg", README_WIDTH, README_HEIGHT, "onsite",
        "The source of readme.png, the picture at the top of the\n"
        "    README. The art on the right is readme-art.png, a marble\n"
        "    Hermes at work on a laptop, which make-art.py draws.",
        body,
        sized=True,
    )


# ---- Run --------------------------------------------------------------

def main() -> None:
    fonts = {
        "mono": load_font(MONO_FILE),
        "headline": load_font(DISPLAY_FILE, HEADLINE_WEIGHT),
        "label": load_font(DISPLAY_FILE, LABEL_WEIGHT),
    }

    write_marks(fonts["mono"])
    write_wordmarks(fonts["mono"])
    write_readme(fonts)


main()
