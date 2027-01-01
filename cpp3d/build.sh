#!/usr/bin/env bash
# Build the cutaway shots (plain C++17, no dependencies): cpp3d/build.sh [out_dir]
set -euo pipefail
cd "$(dirname "$0")"
OUT="${1:-build}"; mkdir -p "$OUT"
for s in nail_ink nail_wash; do
  [ -f "$s.cpp" ] && g++ -O3 -std=c++17 -march=x86-64-v2 -pthread "$s.cpp" -o "$OUT/$s"
done
echo "built: $(ls $OUT | tr '\n' ' ')"
