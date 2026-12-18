#!/usr/bin/env bash
# Builds ssengine, ShopScope's C++ engine. Vercel runs this at deploy time
# (see [tool.vercel.scripts] in pyproject.toml); a compile error fails the deploy.
set -euo pipefail
cd "$(dirname "$0")/.."
FLAGS=(-std=c++17 -O2 -Wall -Wextra)
# Link the C++ runtime statically where the toolchain allows it, so the binary
# does not depend on the libstdc++ version of the machine that runs it.
if ! g++ "${FLAGS[@]}" -static-libstdc++ -static-libgcc app/engine/*.cpp -o app/engine/ssengine 2>/dev/null; then
    g++ "${FLAGS[@]}" app/engine/*.cpp -o app/engine/ssengine
fi
chmod +x app/engine/ssengine
echo "ssengine built: app/engine/ssengine"

# Vercel serves /static/* from public/static on its CDN, before Flask sees the
# request, so that copy must always match app/static (tests check it too).
rm -rf public/static
mkdir -p public
cp -R app/static public/static
echo "public/static synced from app/static"
