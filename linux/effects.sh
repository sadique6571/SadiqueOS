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

blur_strength() {
    python3 - "$prefs" <<'EOF' 2>/dev/null
import json,sys
try:
    value=int(json.load(open(sys.argv[1])).get('glass_blur',18))
except Exception:
    value=18
print(max(0,min(20,value)))
EOF
}

make_config() {
    # $1 = backend. Runtime config with the user's glass-blur slider;
    # xrender gets kernel blur (dual_kawase needs GLX, silently no-ops).
    strength=$(blur_strength)
    # xrender kernel mapping is one step stronger than the old table:
    # kernel blur looks weaker than dual_kawase at the same number, so
    # the default strength 18 must land on 15x15box in a VM (xrender),
    # not 11x11box, or the 0.40 outer glass looks clear instead of frosted.
    case "$strength" in
        0|1|2) kern="3x3box" ;;
        3|4|5|6) kern="5x5box" ;;
        7|8|9|10) kern="7x7box" ;;
        11|12|13) kern="9x9box" ;;
        14|15) kern="11x11box" ;;
        16|17) kern="13x13box" ;;
        *) kern="15x15box" ;;
    esac
    out="${XDG_RUNTIME_DIR:-/tmp}/sadique-picom-$1.conf"
    if [ "$1" = xrender ]; then
        sed -e 's/blur-method = "dual_kawase"/blur-method = "kernel"/' \
            -e "s/^blur-strength = .*/blur-strength = $strength;/" \
            -e "s/^blur-kern = .*/blur-kern = \"$kern\";/" \
            "$config" > "$out" 2>/dev/null || { echo "$config"; return; }
    else
        sed -e "s/^blur-strength = .*/blur-strength = $strength;/" \
            "$config" > "$out" 2>/dev/null || { echo "$config"; return; }
    fi
    echo "$out"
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
    # dual_kawase blur needs GLX; on xrender (VM/software GL) it silently
    # does nothing and the glass looks clear with sharp wallpaper behind
    # it. Generate a kernel-blur config for xrender so frost still shows.
    run_config=$(make_config "$backend")
    picom --config "$run_config" --backend "$backend" --daemon \
        --write-pid-path "$pidfile" 2>/dev/null && return 0
    # GLX failed (driver/VM): retry once with xrender kernel blur, then
    # plain xrender, else stay off cleanly.
    if [ "$backend" = glx ]; then
        echo "glx failed, falling back to xrender"
        run_config=$(make_config xrender)
        picom --config "$run_config" --backend xrender --daemon \
            --write-pid-path "$pidfile" 2>/dev/null && return 0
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
