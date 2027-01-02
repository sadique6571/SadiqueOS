#!/bin/bash
# One run collects the evidence for the defects that only show on the VM.
# Leaves the desktop as it found it. Run on an idle desktop: sadique-diag
out="$HOME/sadique-diag.txt"
sample() {
    echo "--- $1"
    top -b -n 2 -d 10 -w 200 | awk '/^top -/{n++} n==2' | head -25
}
restart_picom() { # $1 = config; every other flag (backend etc.) is kept
    local args=() i
    for ((i = 0; i < ${#picom_args[@]}; i++)); do
        case ${picom_args[i]} in
            --config) args+=(--config "$1"); i=$((i + 1)) ;;
            --daemon) ;;
            *) args+=("${picom_args[i]}") ;;
        esac
    done
    pkill -x picom; sleep 1
    "${args[@]}" >/dev/null 2>&1 &
    sleep 5
}
{
    date
    echo "--- picom command"; cmd=$(pgrep -ax picom); echo "$cmd"
    echo "--- weather log"; tail -n 30 "$HOME/.cache/sadique/weather.log" 2>&1
    echo "--- weather request"
    # Same client as the shell, so DNS/TLS errors match what it sees.
    timeout 20 python3 -c 'import urllib.request as u; r=u.urlopen(u.Request("https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m",headers={"User-Agent":"SadiqueOS/1.0"}),timeout=15); print(r.status, r.read()[:200])' 2>&1 | tail -n 3
    picom_args=(); conf=
    pid=$(pgrep -x picom | head -1)
    [[ -n $pid ]] && mapfile -d '' -t picom_args < "/proc/$pid/cmdline"
    for ((i = 0; i < ${#picom_args[@]}; i++)); do
        [[ ${picom_args[i]} == --config ]] && conf=${picom_args[i + 1]}
    done
    if [[ -r $conf ]]; then
        sample "idle, as shipped"
        tmp=$(mktemp)
        sed 's/^use-damage *=.*/use-damage = true;/' "$conf" > "$tmp"
        restart_picom "$tmp"; sample "idle, use-damage=true"
        restart_picom "$conf"; rm -f "$tmp"
    else
        sample "idle (picom config not found, no comparison)"
    fi
} > "$out" 2>&1
echo "Saved: $out"
