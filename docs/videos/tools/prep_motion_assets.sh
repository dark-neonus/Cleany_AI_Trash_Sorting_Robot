#!/usr/bin/env bash
# Copy the stills the Remotion compositions use into build/motion/public/ (resized, small).
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
PUB="$REPO/docs/videos/build/motion/public"
mkdir -p "$PUB/crops" "$PUB/test" "$PUB/fig"
rm -f "$PUB"/crops/*.jpg "$PUB"/test/*.jpg
# 32 crops per class, spread over the objects (every n-th file), 160x200 cover crop
for c in metal plastic other; do
  mapfile -t files < <(find "$REPO/data/pick_v2/items/crops/$c" -type f -name '*.jpg' | sort)
  n=${#files[@]}; step=$(( n / 32 > 0 ? n / 32 : 1 )); i=0; k=0
  while [ $i -lt $n ] && [ $k -lt 32 ]; do
    magick "${files[$i]}" -resize 160x200^ -gravity center -extent 160x200 -quality 85 "$PUB/crops/${c}_$(printf %02d $k).jpg"
    i=$((i + step)); k=$((k + 1))
  done
done
# one front picture per held-out test object
for d in "$REPO"/data/pick_v2/test_images/*/; do
  o=$(basename "$d"); f=$(ls "$d"/*_front.jpg 2>/dev/null | head -1 || true)
  [ -n "$f" ] && magick "$f" -resize 640x480 -quality 85 "$PUB/test/$o.jpg"
done
cp "$REPO"/docs/poster/figures/front_{0,1,2}.jpg "$PUB/fig/"
cp "$REPO"/assets/start_positions.png "$REPO"/docs/poster/figures/qr_repo.svg "$PUB/fig/"
ls "$PUB"/crops | wc -l; ls "$PUB"/test
