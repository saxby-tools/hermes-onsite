#!/usr/bin/env bash
#
# Turns the onsite mark and the README's picture into the PNG and
# ICO files the site and the README need.
#
# Run make-art.py and then make-brand.py first: they draw the files
# this reads. Then,
# from the repo's root:
#
#   docs/brand/make-icons.sh
#
# Needs rsvg-convert (librsvg) and ImageMagick 7 (`magick`).

set -euo pipefail

# ---- Constants --------------------------------------------------------

BRAND="docs/brand"
STATIC="site/static"

MARK="$BRAND/mark.svg"

# The sizes inside favicon.ico.
ICO_SIZES=(16 32 48)

# ---- The README's picture --------------------------------------------

rsvg-convert "$BRAND/readme.svg" -o "$BRAND/readme.png"

# ---- Icons ------------------------------------------------------------

cp "$MARK" "$STATIC/favicon.svg"

rsvg-convert -w 180 -h 180 "$MARK" -o "$STATIC/apple-touch-icon.png"
rsvg-convert -w 192 -h 192 "$MARK" -o "$STATIC/icon-192.png"
rsvg-convert -w 512 -h 512 "$MARK" -o "$STATIC/icon-512.png"

work="$(mktemp -d)"
layers=()

for size in "${ICO_SIZES[@]}"; do
  rsvg-convert -w "$size" -h "$size" "$MARK" -o "$work/$size.png"
  layers+=("$work/$size.png")
done

magick "${layers[@]}" "$STATIC/favicon.ico"

echo "wrote the README's picture and the icons"
