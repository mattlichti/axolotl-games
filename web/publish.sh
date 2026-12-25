#!/bin/bash
# Build the browser version and publish it to GitHub Pages, from the gh-pages branch
set -euo pipefail
cd "$(dirname "$0")/.."
web/build.sh

git fetch -q origin
parent=$(git rev-parse -q --verify refs/remotes/origin/gh-pages || true)
export GIT_INDEX_FILE="$PWD/build/gh-pages-index"
rm -f "$GIT_INDEX_FILE"
git --work-tree=build/site add -A -f .
commit=$(git commit-tree "$(git write-tree)" ${parent:+-p "$parent"} \
    -m "Publish $(git rev-parse --short HEAD)")
git push origin "$commit:refs/heads/gh-pages"
