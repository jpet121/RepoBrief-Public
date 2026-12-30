#!/bin/sh
# Resolve the installed application, independently of the selected project.
set -eu
app=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
if [ ! -t 0 ] && [ ! -p /dev/stdin ] && [ ! -f /dev/stdin ] &&
   [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && [ "${1:-}" != "--terminal" ]; then
    for terminal in x-terminal-emulator gnome-terminal konsole xfce4-terminal xterm; do
        if command -v "$terminal" >/dev/null 2>&1; then
            case "$terminal" in
                gnome-terminal) exec "$terminal" -- sh "$app/Run.sh" --terminal ;;
                xfce4-terminal) exec "$terminal" -x sh "$app/Run.sh" --terminal ;;
                *) exec "$terminal" -e sh "$app/Run.sh" --terminal ;;
            esac
        fi
    done
fi
runtime_found=
status=1
for runtime in python3 python; do
    if "$runtime" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
        runtime_found=yes
        status=0
        "$runtime" -I -B -X utf8 "$app/guided.py" || status=$?
        break
    fi
done
if [ "$status" = 1 ] && [ -z "${runtime_found:-}" ]; then
    status=2
    echo "RepoBrief needs Python 3.10 or newer. Install Python 3 using your software manager and reopen Run.sh." >&2
fi
if [ -t 0 ]; then
    printf '\nPress Enter to close. '
    read -r reply || :
fi
exit "$status"
