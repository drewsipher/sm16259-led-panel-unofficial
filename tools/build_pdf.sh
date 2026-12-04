#!/bin/sh
# Rebuild the figures and the PDF. Needs python3 and Google Chrome or Chromium.
set -e
cd "$(dirname "$0")/.."
python3 tools/make_figures.py
for browser in google-chrome chromium chromium-browser; do
    if command -v "$browser" >/dev/null 2>&1; then
        "$browser" --headless --disable-gpu --no-pdf-header-footer \
            --print-to-pdf=docs/SM16259-non-official-datasheet.pdf \
            "file://$(pwd)/docs/datasheet.html" 2>/dev/null
        echo "wrote docs/SM16259-non-official-datasheet.pdf"
        exit 0
    fi
done
echo "no Chrome or Chromium found" >&2
exit 1
