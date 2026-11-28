#!/data/data/com.termux/files/usr/bin/bash
# One-command Biomutant Android shader preparation for Termux.
# Run from the repository root after checking out biomutant-android-support:
#   bash scripts/prepare_biomutant_android.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ID=01004BA017CD6000
VER=65536
FULL="${1:-$HOME/storage/shared/Download/Biomutant-Work/Biomutant-Full-Dump}"
BASE_ROMFS="$FULL/base/romfs"
BASE_MAIN="$FULL/base/exefs/main"
ROMFS="$FULL/updates/$VER/romfs"
EXEFS="$FULL/updates/$VER/exefs"
MAIN="$EXEFS/main"
PROFILE_ROOT="$FULL/${ID}_build/profile"
PROFILE="$PROFILE_ROOT/$ID"
WORK="$HOME/storage/shared/Download/Biomutant-Work/Biomutant-Android-Prep"
LOG="$WORK/biomutant-android-prep.log"
BASE_UE_SHADERS="$FULL/base/ue_shaders"
UPDATE_UE_SHADERS="$FULL/updates/$VER/ue_shaders"
UE_SHADERS="$WORK/ue-shaders-all"
PKG="$WORK/shader-pkg"
OOZ="$WORK/unoodle"

fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[ -d "$ROOT/dm/gfx/tools" ] || fail "Run this from a peanuts-native checkout."
[ -d "$BASE_ROMFS" ] || fail "Missing extracted base RomFS: $BASE_ROMFS"
[ -f "$BASE_MAIN" ] || fail "Missing extracted base main NSO: $BASE_MAIN"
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
printf '\n[1/4] Building the Oodle helper for this ARM64 phone...\n'
bash "$ROOT/dm/third_party/ooz/build.sh" "$OOZ" clang++

printf '\n[2/4] Decoding BASE and UPDATE Unreal shader archives...\n'
DM_OODLE_OOZ="$OOZ" python - "$ROOT" "$BASE_ROMFS" "$BASE_MAIN" "$BASE_UE_SHADERS" "$ROMFS" "$MAIN" "$UPDATE_UE_SHADERS" "$UE_SHADERS" <<'PY'
import glob, os, shutil, sys
root, base_romfs, base_main, base_out, update_romfs, update_main, update_out, combined = sys.argv[1:]
sys.path.insert(0, os.path.join(root, "dm/gfx/tools"))
import ue_ondevice

for label, romfs, main, out in (
    ("base", base_romfs, base_main, base_out),
    ("update", update_romfs, update_main, update_out),
):
    ue_ondevice.decode(romfs, main, out)

os.makedirs(combined, exist_ok=True)
for stale in glob.glob(os.path.join(combined, "*.ushaderbytecode")):
    os.remove(stale)
count = 0
for label, folder in (("base", base_out), ("update", update_out)):
    for src in sorted(glob.glob(os.path.join(folder, "*.ushaderbytecode"))):
        dst = os.path.join(combined, label + "-" + os.path.basename(src))
        shutil.copy2(src, dst)
        count += 1
if not count:
    raise SystemExit("No decoded .ushaderbytecode archives were produced for base or update")
print(f"Combined {count} decoded base/update shader archives in {combined}", flush=True)
PY

printf '\n[3/4] Scanning BASE + UPDATE together and writing the union shader tables...\n'
mkdir -p "$PKG"
DM_GAME="$ID" DM_GAMES_DIR="$PROFILE_ROOT" DM_GAMES_FIRST=1 DM_UE_SHADERS="$UE_SHADERS" J="${J:-1}" DM_UE_PARTS="${DM_UE_PARTS:-256}" DM_SPLIT_RESUME="$PROFILE/scan-resume" \
  python "$ROOT/dm/gfx/tools/shader_split.py" \
  "$BASE_ROMFS,$ROMFS" "$BASE_MAIN,$MAIN" "$PKG" \
  "$PROFILE/shader_map.tsv" "$PROFILE/shader_facts.tsv" \
  "$PROFILE/shader_pairs.tsv" "$PROFILE/pso_pairs.tsv"

COUNT="$(grep -c $'^[^#].*\.bin\t' "$PROFILE/shader_map.tsv" || true)"
[ "${COUNT:-0}" -gt 0 ] || fail "Shader scan produced no shader_map entries; stopping before packaging."
printf '\n[4/4] BASE + UPDATE shader scan complete.\n'
printf '\nSUCCESS: Biomutant union shader map generated (%s shader records).\n' "$COUNT"
printf 'Profile tables: %s\nShader package: %s\nBase UE archives: %s\nUpdate UE archives: %s\nCombined UE archives: %s\n' "$PROFILE" "$PKG" "$BASE_UE_SHADERS" "$UPDATE_UE_SHADERS" "$UE_SHADERS"
printf '\nThis prepares the union shader inputs only; the Android APK still needs a successful build and on-device boot validation.\n'
