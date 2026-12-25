#!/bin/bash
# Build the browser version into build/site
set -euo pipefail
cd "$(dirname "$0")/.."

# pygbag packs a whole folder, so give it a copy with only the game in it
app=build/axolotl-games
rm -rf "$app" build/site
mkdir -p "$app"
cp -R main.py menu.py shared.py fonts snake minesweeper pinball "$app"
find "$app" -name 'test_*.py' -delete
find "$app" -name __pycache__ -prune -exec rm -r {} +

uvx pygbag@0.9.3 --build --ume_block 0 --width 1080 --height 776 \
    --title "Axolotl Games" --template web/page.tmpl "$app"

mkdir -p build/site
cp "$app"/build/web/{index.html,favicon.png,axolotl-games.apk,axolotl-games.tar.gz} build/site
touch build/site/.nojekyll
echo "Built build/site. To try it: python3 -m http.server -d build/site"
