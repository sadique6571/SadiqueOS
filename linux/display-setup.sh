#!/bin/sh
# LightDM display-setup: choose the output's preferred/best mode first,
# then paint the silk wallpaper on X root so there is no black frame after
# Plymouth.  Solid indigo is never painted (it made a separate frame) and
# the 1080p copy is used so 4K decode cannot delay the greeter.

# Pick the connected primary (or first connected) output and its preferred
# mode; if xrandr has no preferred marker, use the largest area mode.
# Returns 0 when the mode changed, 2 when it was already optimal and 1 on
# failure/no xrandr.  Only changes mode when needed to avoid a blank flash
# on every greeter start.
select_display() {
    command -v xrandr >/dev/null 2>&1 || return 1
    query=$(xrandr --query 2>/dev/null) || return 1
    [ -n "$query" ] || return 1
    out=$(printf '%s\n' "$query" | awk '
        /^[^ ]/ {
            if ($2=="connected") {
                if (first=="") first=$1
                if ($0 ~ / primary / || $3=="primary") prim=$1
            }
        }
        END { if (prim!="") print prim; else if (first!="") print first }')
    [ -n "$out" ] || return 1
    current=$(printf '%s\n' "$query" | awk -v o="$out" '
        $1==o && $2=="connected" {
            for (i=1;i<=NF;i++)
                if ($i ~ /^[0-9]+x[0-9]+i?\+[0-9]+\+[0-9]+$/) {
                    split($i,a,"+"); print a[1]; exit
                }
        }')
    chosen=$(printf '%s\n' "$query" | awk -v o="$out" '
        $1==o && $2=="connected" {active=1; next}
        active && /^[^ ]/ {exit}
        active {
            name=$1
            if (name !~ /^[0-9]+x[0-9]+i?$/) next
            line=$0
            pref=(line ~ /\+/)
            inter=(name ~ /i$/)
            split(name,a,"x")
            w=a[1]+0; h=a[2]+0
            if (inter) h=h+0
            area=w*h
            if (pref) {
                if (!have_pref || area > pref_area ||
                    (area == pref_area && !inter && pref_inter)) {
                    have_pref=1; pref_name=name; pref_area=area; pref_inter=inter
                }
            }
            if (!have_best || area > best_area ||
                (area == best_area && !inter && best_inter)) {
                have_best=1; best_name=name; best_area=area; best_inter=inter
            }
        }
        END {
            if (have_pref) print pref_name
            else if (have_best) print best_name
        }')
    if [ -n "$chosen" ] && [ "$chosen" != "$current" ]; then
        if xrandr --output "$out" --mode "$chosen" 2>/dev/null; then
            return 0
        fi
        xrandr --output "$out" --auto 2>/dev/null && return 0
        return 1
    fi
    if [ -z "$current" ]; then
        xrandr --output "$out" --auto 2>/dev/null && return 0
        return 1
    fi
    return 2
}

paint_wallpaper() {
    for img in /usr/local/share/sadique/wall-1080.jpg /usr/local/share/sadique/wall.jpg; do
        if [ -f "$img" ] && command -v feh >/dev/null 2>&1; then
            feh --bg-fill "$img" 2>/dev/null
            break
        fi
    done
}

rc=0
select_display || rc=$?
paint_wallpaper
exit 0
