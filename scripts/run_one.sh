#!/usr/bin/env bash
set -euo pipefail

THEME="${1:-green screen superhero argument}"
STYLE="${2:-meme_green_screen}"

echo "Running single project: $THEME"
python -m content_factory run \
  --count 1 \
  --theme "$THEME" \
  --style-pack "$STYLE" \
  --dry-run
