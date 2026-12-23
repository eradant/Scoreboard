#!/bin/bash
# Copy the board files to the CIRCUITPY drive.
#
#   tools/deploy.sh [--bench] [--dry-run]
#
# --bench installs tools/bench/code.py as code.py instead of the real one.
# settings.toml holds the Wi-Fi password and is never copied or touched.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${CIRCUITPY:-/Volumes/CIRCUITPY}"
BENCH=0
DRY=""
for arg in "$@"; do
    case "$arg" in
        --bench) BENCH=1 ;;
        --dry-run) DRY="--dry-run" ;;
        *) echo "usage: tools/deploy.sh [--bench] [--dry-run]" >&2; exit 2 ;;
    esac
done

if [ ! -f "$DEST/boot_out.txt" ]; then
    echo "no CircuitPython drive at $DEST" >&2
    exit 1
fi

export COPYFILE_DISABLE=1  # no ._ metadata files on the FAT drive

# macOS may still make ._ files. Note the ones already there, so that only
# new ones are removed afterwards.
list_metadata() { find "$DEST" -name '._*' 2>/dev/null | sort || true; }
BEFORE="$(list_metadata)"

# Only what is named here is copied. -c compares contents, because FAT times
# are too coarse to trust.
copy() {
    rsync -rcv $DRY \
        --exclude='settings.toml' --exclude='._*' --exclude='.DS_Store' \
        --exclude='__pycache__' "$@"
}

CODE=(--include='/code.py')
if [ "$BENCH" = 1 ]; then
    CODE=(--exclude='/code.py')
fi

copy "${CODE[@]}" \
    --include='/config.py' --include='/store.py' --include='/timeutil.py' \
    --include='/gfx.py' --include='/font.py' --include='/rotation.py' \
    --include='/hardware.py' --include='/net.py' --include='/scoring.py' \
    --include='/app.py' \
    --include='/tables.py' --include='/rivers.py' \
    --include='/sources/' --include='/sources/*.py' \
    --include='/screens/' --include='/screens/*.py' \
    --include='/lib/' --include='/lib/**/' --include='/lib/**.mpy' \
    --include='/lib/**.py' \
    --exclude='*' \
    "$ROOT/" "$DEST/"

if [ "$BENCH" = 1 ]; then
    copy "$ROOT/tools/bench/code.py" "$DEST/code.py"
fi

if [ -z "$DRY" ]; then
    list_metadata | while IFS= read -r file; do
        [ -n "$file" ] || continue
        printf '%s\n' "$BEFORE" | grep -qxF -- "$file" || rm -f -- "$file"
    done
    sync
fi
