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
    [ -n "$desktop" ] && [ "$focus" = "$desktop" ] && [ -z "$locked" ]
}

attempts=0
while sleep 1; do
    if ! home_focused; then
        attempts=0
        continue
    fi
    # Leave the recovery launcher accessible if the bundle cannot start.
    [ "$attempts" -lt 2 ] || continue
    attempts=$((attempts+1))
    aa start -a EntryAbility -b org.sadique.desktop
    sleep 2
done
