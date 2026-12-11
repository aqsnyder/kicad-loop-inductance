#!/bin/sh
# Build FastHenry (the MIT solver, FastFieldSolvers' Linux port) from source and install the binary.
#   scripts/build_fasthenry.sh [install dir, default ~/.local/bin]
# Needs git, make and a C compiler. The old C needs -fcommon and gnu89 to build with a current gcc.
set -eu
DEST="${1:-$HOME/.local/bin}"
REV=363e43e                      # Linux/Unix version 3.0.1 on the master branch
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git clone -q https://github.com/ediloren/FastHenry2.git "$TMP/FastHenry2"
git -C "$TMP/FastHenry2" checkout -q "$REV"
make -C "$TMP/FastHenry2" fasthenry CFLAGS="-O2 -fcommon -std=gnu89 -w -DFOUR -m64" > "$TMP/build.log" 2>&1 \
    || { tail -20 "$TMP/build.log"; exit 1; }
mkdir -p "$DEST"
cp "$TMP/FastHenry2/bin/fasthenry" "$DEST/fasthenry"
echo "installed $DEST/fasthenry"
