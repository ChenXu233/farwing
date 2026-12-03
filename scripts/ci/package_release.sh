#!/bin/sh
set -eu

TAG=$CNB_BRANCH
if [ -z "$TAG" ]; then TAG=$CNB_TAG; fi
VERSION=$(printf '%s' "$TAG" | sed 's/^v//')
OUT=release-assets
mkdir -p "$OUT"

python3 packaging/release/build.py --out "$OUT"

# Stable asset names for the Release page.
cp "target/dist/Farwing-v$VERSION-windows-x86_64.exe" \
   "$OUT/Farwing-v$VERSION-windows-x86_64.exe"
cp server/target-sig/release/farwing-server.exe \
   "$OUT/farwing-server-v$VERSION-windows-x86_64.exe"
cp "$OUT/farwing-server-$VERSION-linux.tar.gz" \
   "$OUT/farwing-server-v$VERSION-linux.tar.gz"
cp "$OUT"/Farwing-"$VERSION"-*.zip "$OUT/Farwing-v$VERSION-full.zip"
rm -f "$OUT/farwing-server-$VERSION-linux.tar.gz" "$OUT"/Farwing-"$VERSION"-*.zip

# Corresponding source for AGPL/LGPL compliance.
git archive --format=zip --prefix="Farwing-$TAG/" \
    -o "$OUT/Farwing-$TAG-source.zip" HEAD

python3 scripts/ci/release_notes.py --tag "$TAG" \
    --out "$OUT/release-notes.md" --assets-dir "$OUT"

cd "$OUT"
sha256sum *.exe *.tar.gz *.zip > SHA256SUMS.txt
