#!/usr/bin/env bash
set -euo pipefail

COUNT="${1:-5}"
STYLE="${2:-meme_green_screen}"

echo "Running batch: $COUNT projects"
python -m content_factory batch \
  --count "$COUNT" \
  --style-pack "$STYLE" \
  --dry-run
