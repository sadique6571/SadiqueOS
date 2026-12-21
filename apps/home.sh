#!/system/bin/sh
# SceneBoard owns the compositor. Route its unlocked desktop to our home app.
PATH=/system/bin
export PATH
home_focused() {
    desktop=
    focus=
    locked=
    present=
    while read -r name display pid id type mode flags z rest; do
        case "$name" in
            desktop[0-9]*) present=yes ;;
            SCBDesktop*) desktop=$id ;;
            SCBScreenLock*) [ "$z" = -1 ] || locked=yes ;;
            Focus) [ "$display" != window: ] || focus=$pid ;;
        esac
    done <<WINDOWS
$(hidumper -s WindowManagerService -a "-a")
WINDOWS
    # Prepare Home once under the real Keyguard. Never dismiss or draw over it.
    if [ -n "$desktop" ] && [ -n "$locked" ] && [ -z "$present" ] && [ "$prepared" -lt 6 ]; then
        prepared=$((prepared+1))
        result=$(aa start -a EntryAbility -b org.sadique.desktop 2>&1)
        hilog -t SadiqueHome -i "Prepare $prepared $result"
        return 1
    fi
    [ -n "$desktop" ] && [ "$focus" = "$desktop" ] && [ -z "$locked" ]
}

polls=0
prepared=0
attempts=0
while :; do
    if ! home_focused; then
        if [ -n "$locked" ] && [ "$prepared" -ge 6 ] && [ "$polls" -lt 60 ]; then polls=$((polls+1)); sleep 0.15; else sleep 1; fi
        attempts=0
        continue
    fi
    # Leave the recovery launcher accessible if the bundle cannot start.
    [ "$attempts" -lt 2 ] || { sleep 2; continue; }
    attempts=$((attempts+1))
    aa start -a EntryAbility -b org.sadique.desktop
    sleep 2
done
