#!/usr/bin/env bash
# SadiqueOS release cutter
# Latest successful main CI run ka ISO artifact uthata hai, checksum verify karta hai,
# tag push karta hai aur GitHub Release banata hai (ISO + SHA256SUMS attach).
#
# Chalao:   bash cut-release.sh v0.1.0-alpha
# Dry run:  DRY_RUN=1 bash cut-release.sh v0.1.0-alpha
set -euo pipefail

VERSION="${1:-v0.1.0-alpha}"
WORKFLOW="desktop.yml"
ARTIFACT="SadiqueOS-live-installer-amd64"
WORKDIR="work/release-${VERSION}"
REPO="sadique6571/SadiqueOS"
DRY_RUN="${DRY_RUN:-0}"

run() {
  if [ "$DRY_RUN" = "1" ]; then printf '+ %s\n' "$*"; else "$@"; fi
}

if [ "$DRY_RUN" != "1" ]; then
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "Repo root me chalao."; exit 1; }
  command -v gh >/dev/null || { echo "gh CLI chahiye: https://cli.github.com"; exit 1; }
  gh auth status >/dev/null 2>&1 || { echo "Pehle 'gh auth login' karo."; exit 1; }
  if [ -n "$(git status --porcelain)" ]; then echo "Working tree clean nahi hai: pehle commit aur push karo."; exit 1; fi
  git fetch -q origin main
  if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then
    echo "Local main, origin/main se alag hai: 'git pull' ya push karo."; exit 1
  fi
fi

if git rev-parse -q --verify "refs/tags/$VERSION" >/dev/null 2>&1; then
  echo "Tag $VERSION already exists: naya version number do." >&2
  exit 1
fi

# 1) latest main build
if [ "$DRY_RUN" = "1" ]; then
  RUN_ID="${RUN_ID:-1234567890}"
  RUN_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo deadbee)"
else
  read -r RUN_ID RUN_STATUS RUN_CONCLUSION RUN_SHA < <(
    gh run list --repo "$REPO" --workflow "$WORKFLOW" --branch main --limit 1 \
      --json databaseId,status,conclusion,headSha \
      --jq '.[0] | "\(.databaseId) \(.status) \(.conclusion) \(.headSha)"'
  )
  if [ "${RUN_CONCLUSION:-}" != "success" ]; then
    echo "Latest main run success nahi hai (status: ${RUN_STATUS:-?}, conclusion: ${RUN_CONCLUSION:-?})." >&2
    echo "Pehle CI green karao, phir ye script dobara chalao." >&2
    exit 1
  fi
  if [ "$RUN_SHA" != "$(git rev-parse HEAD)" ]; then
    echo "Latest successful run (${RUN_SHA:0:7}) tumhare HEAD se match nahi karta." >&2
    echo "Push karke naya run hone do, ya 'git pull' karo." >&2
    exit 1
  fi
fi
echo "Run: $RUN_ID (sha ${RUN_SHA:0:7})"

# 2) artifact download + checksum
mkdir -p "$WORKDIR"
run gh run download "$RUN_ID" --repo "$REPO" -n "$ARTIFACT" -D "$WORKDIR"
run bash -c "cd '$WORKDIR' && sha256sum -c SHA256SUMS"

# 3) release notes
NOTES="$WORKDIR/RELEASE_NOTES.md"
cat > "$NOTES" <<EOF
## SadiqueOS ${VERSION}

Experimental 64-bit desktop aur disk installer, Ubuntu Base 26.04.1 par bana hua. VM me
try karo; important PC par install mat karo.

### Highlights
- Apna GTK 3 desktop shell (Midnight Indigo) aur dock ke built-in apps
- Disk installer: guided aur manual partitioning, UEFI/BIOS, experimental Windows dual-boot
- Live ISO: GRUB + Casper, installer Ctrl+Alt+I se

### Download
\`SadiqueOS.iso\` aur \`SHA256SUMS\` dono ek folder me rakho, phir:

    sha256sum -c SHA256SUMS

### Verification
- CI run: https://github.com/${REPO}/actions/runs/${RUN_ID}
- Build SHA: ${RUN_SHA}

### Known limits
- Real Windows, BitLocker, Secure Boot aur physical PC compatibility unverified
- Live session passwordless hai; installer disk badal sakta hai, backup pehle
- Disk aur dual-boot notes: MIDNIGHT.md; security: SECURITY.md
EOF

# 4) tag + release
run git tag -a "$VERSION" -m "SadiqueOS $VERSION"
run git push origin "$VERSION"
run gh release create "$VERSION" \
  "$WORKDIR/SadiqueOS.iso" "$WORKDIR/SHA256SUMS" \
  --repo "$REPO" --title "SadiqueOS $VERSION" \
  --notes-file "$NOTES" --latest

echo
echo "Done: https://github.com/${REPO}/releases/tag/${VERSION}"
