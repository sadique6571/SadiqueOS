#!/bin/sh
# SadiqueOS compositor effects manager: picom blur/shadow/fade/rounded.
# Usage: sadique-effects [start|stop|restart|status]
# Full quality GLX when a GPU is present; xrender fallback without GL;
# clean no-op when picom is missing or effects are turned off in Settings.
set -u
action=${1:-start}
prefs="$HOME/.config/sadique/appearance.json"
config=/usr/local/share/sadique/picom.conf
[ -f "$config" ] || config="$(dirname "$0")/picom.conf"
pidfile="${XDG_RUNTIME_DIR:-/tmp}/sadique-picom.pid"

enabled() {
    python3 - "$prefs" <<'PY' 2>/dev/null
import json,sys
try:
    data=json.load(open(sys.argv[1]))
except Exception:
    data={}
# Effects default ON; Reduce motion (motion=False) also disables them.
sys.exit(0 if data.get('effects',True) and data.get('motion',True) else 1)
PY
}

stop_picom() {
    if [ -f "$pidfile" ]; then
        kill "$(cat "$pidfile")" 2>/dev/null || true
        rm -f "$pidfile"
    fi
    pkill -x picom 2>/dev/null || true
}

start_picom() {
    command -v picom >/dev/null 2>&1 || { echo "picom not installed, effects off"; return 0; }
    enabled || { echo "effects disabled in Settings"; return 0; }
    [ -n "${DISPLAY:-}" ] || { echo "no DISPLAY, effects off"; return 0; }
    stop_picom
    # GPU detection: DRI device + GL renderer that is not pure software.
    backend=xrender
    if [ -e /dev/dri/renderD128 ] || [ -e /dev/dri/card0 ]; then
        if command -v glxinfo >/dev/null 2>&1; then
            renderer=$(glxinfo -B 2>/dev/null | sed -n 's/.*OpenGL renderer string: //p' | head -1)
            case "$renderer" in
                ""|*llvmpipe*|*softpipe*|*SwiftShader*) backend=xrender ;;
                *) backend=glx ;;
            esac
        else
            backend=glx
        fi
    fi
    echo "starting picom backend=$backend"
    picom --config "$config" --backend "$backend" --daemon \
        --write-pid-path "$pidfile" 2>/dev/null && return 0
    # GLX failed (driver/VM): retry once with xrender, else stay off cleanly.
    if [ "$backend" = glx ]; then
        echo "glx failed, falling back to xrender"
        picom --config "$config" --backend xrender --daemon \
            --write-pid-path "$pidfile" 2>/dev/null && return 0
    fi
    echo "picom could not start, continuing without effects"
    return 0
}

case "$action" in
    start) start_picom ;;
    stop) stop_picom ;;
    restart) stop_picom; start_picom ;;
    status)
        if pgrep -x picom >/dev/null 2>&1; then echo "effects on"; else echo "effects off"; fi
        ;;
    *) echo "usage: sadique-effects [start|stop|restart|status]" >&2; exit 2 ;;
esac
