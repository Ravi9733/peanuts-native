#!/data/data/com.termux/files/usr/bin/bash
# One-command Biomutant Android shader preparation for Termux.
# Run from the repository root after checking out biomutant-android-support:
#   bash scripts/prepare_biomutant_android.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ID=01004BA017CD6000
VER=65536
FULL="${1:-$HOME/storage/shared/Download/Biomutant-Work/Biomutant-Full-Dump}"
ROMFS="$FULL/updates/$VER/romfs"
EXEFS="$FULL/updates/$VER/exefs"
MAIN="$EXEFS/main"
PROFILE_ROOT="$FULL/${ID}_build/profile"
PROFILE="$PROFILE_ROOT/$ID"
WORK="$HOME/storage/shared/Download/Biomutant-Work/Biomutant-Android-Prep"
LOG="$WORK/biomutant-android-prep.log"
UE_SHADERS="$FULL/updates/$VER/ue_shaders"
PKG="$WORK/shader-pkg"
OOZ="$WORK/unoodle"

fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[ -d "$ROOT/dm/gfx/tools" ] || fail "Run this from a peanuts-native checkout."
[ -d "$ROMFS" ] || fail "Missing extracted update RomFS: $ROMFS"
[ -f "$MAIN" ] || fail "Missing extracted update main NSO: $MAIN"
[ -f "$PROFILE/game.tsv" ] || fail "Missing the existing provisional survey profile: $PROFILE/game.tsv. The NSP dump does not need to be extracted again; regenerate only its survey profile."

command -v python >/dev/null 2>&1 || fail "Termux Python is missing."
command -v clang++ >/dev/null 2>&1 || fail "Termux clang++ compiler is missing."
command -v patch >/dev/null 2>&1 || fail "Termux patch utility is missing."
python -c 'import lz4.block; from backports import zstd' 2>/dev/null || fail "Python needs the already-used lz4 and backports.zstd packages."

mkdir -p "$WORK"
exec > >(tee -a "$LOG") 2>&1
printf "\n===== Biomutant Android prep started: %s =====\n" "$(date)"
printf "Log file: %s\n" "$LOG"
printf '\n[1/3] Building the Oodle helper for this ARM64 phone...\n'
bash "$ROOT/dm/third_party/ooz/build.sh" "$OOZ" clang++

printf '\n[2/3] Decoding Biomutant Unreal shader archives...\n'
DM_OODLE_OOZ="$OOZ" python - "$ROOT" "$ROMFS" "$MAIN" "$UE_SHADERS" <<'PY'
import os, sys
root, romfs, main, out = sys.argv[1:]
sys.path.insert(0, os.path.join(root, "dm/gfx/tools"))
import ue_ondevice
ue_ondevice.decode(romfs, main, out)
PY

printf '\n[3/3] Scanning the base/update shader set and writing profile tables...\n'
mkdir -p "$PKG"
DM_GAME="$ID" DM_GAMES_DIR="$PROFILE_ROOT" DM_GAMES_FIRST=1 DM_UE_SHADERS="$UE_SHADERS" J="${J:-1}" DM_UE_PARTS="${DM_UE_PARTS:-256}" DM_SPLIT_RESUME="$PROFILE/scan-resume" \
  python "$ROOT/dm/gfx/tools/shader_split.py" \
  "$ROMFS" "$MAIN" "$PKG" \
  "$PROFILE/shader_map.tsv" "$PROFILE/shader_facts.tsv" \
  "$PROFILE/shader_pairs.tsv" "$PROFILE/pso_pairs.tsv"

COUNT="$(grep -c $'^[^#].*\.bin\t' "$PROFILE/shader_map.tsv" || true)"
[ "${COUNT:-0}" -gt 0 ] || fail "Shader scan produced no shader_map entries; no profile was committed."
printf '\nSUCCESS: Biomutant shader map generated (%s shader records).\n' "$COUNT"
printf 'Profile tables: %s\nShader package: %s\nDecoded UE archives: %s\n' "$PROFILE" "$PKG" "$UE_SHADERS"
printf '\nThis prepares the shader inputs only; it does not claim the game is bootable yet.\n'
