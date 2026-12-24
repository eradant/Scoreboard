#!/bin/bash
# Copy the board files to the CIRCUITPY drive.
#
#   tools/deploy.sh [--bench] [--dry-run]
#
# --bench installs tools/bench/code.py as code.py instead of the real one.
# settings.toml holds the Wi-Fi password and is never copied or touched.
#
# Files are written in place, and every one is then compared byte for byte: a
# copy through a temporary name once left a damaged entry on the drive. The
# script exits non-zero and names each file that differs.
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

# Only what is named here is deployed. It is gathered in a staging folder
# first, which is then the list of what to copy and to compare.
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/deploy.XXXXXX")"
cleanup() {
    rm -rf -- "$STAGE"
    [ -n "$DRY" ] || sync
}
trap cleanup EXIT

stage() {
    rsync -r \
        --exclude='settings.toml' --exclude='._*' --exclude='.DS_Store' \
        --exclude='__pycache__' "$@"
}

CODE=(--include='/code.py')
if [ "$BENCH" = 1 ]; then
    CODE=(--exclude='/code.py')
fi

stage "${CODE[@]}" \
    --include='/config.py' --include='/store.py' --include='/timeutil.py' \
    --include='/gfx.py' --include='/font.py' --include='/rotation.py' \
    --include='/hardware.py' --include='/net.py' --include='/scoring.py' \
    --include='/snow.py' --include='/sky.py' --include='/banner.py' \
    --include='/app.py' \
    --include='/pictures.py' --include='/art/' --include='/art/*.bin' \
    --include='/tables.py' --include='/rivers.py' \
    --include='/sources/' --include='/sources/*.py' \
    --include='/screens/' --include='/screens/*.py' \
    --include='/lib/' --include='/lib/**/' --include='/lib/**.mpy' \
    --include='/lib/**.py' \
    --exclude='*' \
    "$ROOT/" "$STAGE/"

if [ "$BENCH" = 1 ]; then
    cp "$ROOT/tools/bench/code.py" "$STAGE/code.py"
fi

# -c compares contents, because FAT times are too coarse to trust. A failure
# here is not the end: the comparison below says which files are wrong.
STATUS=0
rsync -rcv --inplace $DRY "$STAGE/" "$DEST/" || STATUS=1

if [ -z "$DRY" ]; then
    list_metadata | while IFS= read -r file; do
        [ -n "$file" ] || continue
        printf '%s\n' "$BEFORE" | grep -qxF -- "$file" || rm -f -- "$file"
    done
    sync
    while IFS= read -r file; do
        if ! cmp -s -- "$STAGE/$file" "$DEST/$file"; then
            echo "differs on the drive: $file" >&2
            STATUS=1
        fi
    done < <(cd "$STAGE" && find . -type f | sed 's|^\./||' | sort)
fi
exit "$STATUS"
