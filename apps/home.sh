#!/system/bin/sh
# SceneBoard owns the compositor. Route its unlocked desktop to our home app.
PATH=/system/bin
export PATH
home_focused() {
    desktop=
    focus=
    locked=
    while read -r name display pid id type mode flags z rest; do
        case "$name" in
            SCBDesktop*) desktop=$id ;;
            SCBScreenLock*) [ "$z" = -1 ] || locked=yes ;;
            Focus) [ "$display" != window: ] || focus=$pid ;;
        esac
    done <<WINDOWS
$(hidumper -s WindowManagerService -a "-a")
WINDOWS
    # Prepare Home once under the real Keyguard. Never dismiss or draw over it.
    if [ -n "$desktop" ] && [ -n "$locked" ] && [ "$prepared" = no ]; then
        prepared=yes
        aa start -a EntryAbility -b org.sadique.desktop
        return 1
    fi
    [ -n "$desktop" ] && [ "$focus" = "$desktop" ] && [ -z "$locked" ]
}

prepared=no
attempts=0
while :; do
    if ! home_focused; then
        sleep 1
        attempts=0
        continue
    fi
    # Leave the recovery launcher accessible if the bundle cannot start.
    [ "$attempts" -lt 2 ] || { sleep 2; continue; }
    attempts=$((attempts+1))
    aa start -a EntryAbility -b org.sadique.desktop
    sleep 2
done
