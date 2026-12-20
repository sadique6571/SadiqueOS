#!/usr/bin/env bash
# Prepare an out-of-tree config against an already patched Linux source tree.
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
linux=$(realpath -e "${1:?Linux source directory required}")
base=$(realpath -e "${2:?OpenHarmony base .config required}")
out=${SADIQUE_WORK:-"$project/work"}/haswell
mkdir -p "$out"
out=$(realpath "$out")
[[ -s "$base" && -f "$linux/scripts/kconfig/merge_config.sh" && "$linux" != "$out" ]]
if [[ "$out/.config" -ef "$base" ]]; then
    echo 'Select a separate base config' >&2
    exit 1
fi
cd "$linux"
export ARCH=x86_64
unset KCONFIG_CONFIG
bash scripts/kconfig/merge_config.sh -m -O "$out" "$base" "$project/haswell.config"
make O="$out" olddefconfig
awk '/^CONFIG_/ {print}' "$project/haswell.config" > "$out/required"
awk 'NR==FNR {enabled[$0]=1;next} !($0 in enabled)' "$out/.config" "$out/required" > "$out/missing"
if [[ -s "$out/missing" ]]; then
    echo "Unresolved PC options in $out/missing" >&2
    cat "$out/missing" >&2
    exit 1
fi
echo "Generated $out/.config"
