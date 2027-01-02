#!/bin/sh
# SadiqueOS compositor effects manager: picom blur/shadow/fade/rounded.
# Usage: sadique-effects [start|stop|restart|status]
# Full quality GLX when a GPU is present; xrender fallback without GL;
# clean no-op when picom is missing or effects are turned off in Settings.
set -u
umask 077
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
    value=int(json.load(open(sys.argv[1])).get('glass_blur',17))
except Exception:
    value=17
print(max(0,min(20,value)))
EOF
}

make_config() {
    # $1 = backend. Runtime config with the user's glass-blur slider;
    # xrender gets kernel blur (dual_kawase needs GLX, silently no-ops).
    # $2 = noblur disables blur for the safest last-resort fallback.
    strength=$(blur_strength)
    # Box radius for xrender: software rendering par 15x15 box blur
    # + 24px shadow har damage par poori bari window dobara banata
    # tha -- Display (Xorg) 32-48% CPU (build 238). xrender par
    # blur 11x11 aur shadow 12: frost waisa hi dikhta hai, kaam
    # aadha. GLX (asal GPU) par poori quality 17/24 rehti hai.
    size=$((strength * 5 / 17))
    # Strength 1-3 par size 0 ban jata tha (blur band jaisa):
    # slider ON ho to kam az kam 1.
    if [ "$strength" -gt 0 ] && [ "$size" -lt 1 ]; then size=1; fi
    out="${XDG_RUNTIME_DIR:-/tmp}/sadique-picom-$1.conf"
    if [ "$1" = xrender ]; then
        sed -e 's/blur-method = "dual_kawase"/blur-method = "box"/' \
            -e "s/^blur-strength = .*/blur-size = $size;/" \
            -e 's/^shadow-radius = .*/shadow-radius = 12;/' \
            "$config" > "$out" 2>/dev/null || { echo "$config"; return; }
    else
        sed -e "s/^blur-strength = .*/blur-strength = $strength;/" \
            "$config" > "$out" 2>/dev/null || { echo "$config"; return; }
    fi
    if [ "$strength" -le 0 ] || [ "${2:-}" = noblur ]; then
        # Slider at 0 (or fallback mode): keep shadows/animations but skip
        # blur so no backend wastes work on a disabled glass effect.
        sed -e 's/^blur-background = true;/blur-background = false;/' \
            -e 's/^blur-background-frame = true;/blur-background-frame = false;/' \
            -e 's/^blur-background-fixed = true;/blur-background-fixed = false;/' \
            "$out" > "$out.tmp" && mv -f "$out.tmp" "$out"
    fi
    echo "$out"
}

stop_picom() {
    if [ -f "$pidfile" ]; then
        pid=$(cat "$pidfile" 2>/dev/null || true)
        # Stale pidfile ka pid kisi aur process ka ho sakta hai:
        # sirf tab maro jab woh asal mein picom ho.
        if [ -n "$pid" ] && [ "$(cat "/proc/$pid/comm" 2>/dev/null)" = picom ]; then
            kill "$pid" 2>/dev/null || true
        fi
        rm -f "$pidfile"
    fi
    pkill -x picom 2>/dev/null || true
    # Wait briefly so a restart cannot race the old compositor for the
    # X selection/overlay window (which caused a one-frame flash).
    i=0
    while pgrep -x picom >/dev/null 2>&1 && [ "$i" -lt 20 ]; do
        sleep 0.05
        i=$((i+1))
    done
    if pgrep -x picom >/dev/null 2>&1; then
        pkill -9 -x picom 2>/dev/null || true
    fi
    return 0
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
    # GLX failed (driver/VM): retry once with xrender kernel blur.
    # If the box blur config still fails on this picom/X server, fall
    # back to shadows + animations with blur disabled, else stay off.
    if [ "$backend" = glx ]; then
        echo "glx failed, falling back to xrender"
        run_config=$(make_config xrender)
        picom --config "$run_config" --backend xrender --daemon \
            --write-pid-path "$pidfile" 2>/dev/null && return 0
    fi
    run_config=$(make_config xrender noblur)
    picom --config "$run_config" --backend xrender --daemon \
        --write-pid-path "$pidfile" 2>/dev/null && return 0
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
