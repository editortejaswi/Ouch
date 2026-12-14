#!/bin/bash
# No administrator access. The only files created are a temporary Metal test.
set -u
if [ "$(uname -s)" != Darwin ]; then echo 'Run this check on your Mac.'; exit 2; fi
echo "macOS $(sw_vers -productVersion) • $(uname -m)"
sysctl -n machdep.cpu.brand_string
echo "Unified memory $(( $(sysctl -n hw.memsize) / 1073741824 )) GiB"
echo "Free space on home volume $(df -g "$HOME" | awk 'END {print $4}') GiB"
if ! xcodebuild -version; then
 echo 'Open full Xcode and select it in Xcode > Settings > Locations > Command Line Tools.'
 exit 1
fi
tmp=$(mktemp -d) || exit 1
trap 'rm -f "$tmp/probe.metal" "$tmp/probe.air" "$tmp/probe.metallib"; rmdir "$tmp"' EXIT
cat > "$tmp/probe.metal" <<'METAL'
#include <metal_stdlib>
using namespace metal;
kernel void probe(device float *data [[buffer(0)]], uint i [[thread_position_in_grid]]) { data[i] = 1.0f; }
METAL
if xcrun -sdk macosx metal -c "$tmp/probe.metal" -o "$tmp/probe.air" &&
   xcrun -sdk macosx metallib "$tmp/probe.air" -o "$tmp/probe.metallib" &&
   test -s "$tmp/probe.metallib"; then
 echo 'PASS — Metal compiler and linker work. Unreal compatibility still requires opening the editor.'
else
 echo 'FAIL — check Xcode > Settings > Components for Metal Toolchain and complete first launch.'
 exit 1
fi
