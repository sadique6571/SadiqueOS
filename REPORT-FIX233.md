# SadiqueOS build 233 defects — fix report (Roman Urdu)

Base: main 79c2913 (build 233) + final-v2 zip ke pakkay fix (GRUB doubling,
Calendar numbers centred, Notepad glass, taskbar time bara). Is zip mein
baqi defects fix kiye gaye hain. Push/build/release NAHI kiya gaya.
Release sab theek honay par fresh full build se banegi (auto-release
wapas purana rawaiya: green main fresh-ISO build par latest-build update).

## User ki nayi hidayat (shamil)
- Weather desktop se hata diya. Card sirf Control Center mein hai.
- Branding SadiqueOS time ke oopar centre mein, desktop icons top-left
  se neeche ki taraf column mein (Install icon bhi top-left pehla).
- Time (clock + date) screen ke centre mein lekin thora top ki taraf,
  size bara: time 67->86, date 23->29 (ref px).
- Tray/taskbar time bhi bara: 17->21, tray date 13->15 (ref px).
- Taskbar Win11 type: full-width, neeche kinare se chipki, kinare seedhay,
  S icon apps ke saath centre mein, time bara (21px).

## Fix kiye gaye defects
1. Desktop bar bar draw/cut + CPU ~50%: picom `use-damage=false` wapas
   `true` (OFF = har vsync poori screen recompose, yahi CPU ki bari wajah
   thi). Shell timers sust: sync_desktop 500→750ms, refresh_dots 2→3s,
   weather animation 4→2fps, weather card refresh 1→30s. Transition
   repaint guards pehle se maujood hain jo cut/banding roktay hain.
2. Taskbar cut/floating: floating inset khatam, Win11 full-width flush,
   glass width resolution change par update, show-desktop patti bilkul
   right kinare par (app_test shell PASS, pehle FAIL tha).
3. Weather Offline: dusra source wttr.in fallback (open-meteo na khulay
   to wahi card bhar jata hai), pehli fetch 6s→1s, retry 5/15/45/120s.
4. Installer Review cut: details card max_width 72→56 + WORD_CHAR wrap.
5. Confirmation selection corner: installer ki chaukor peeli outline
   hata kar gol cyan box-shadow focus ring.
6. AI pill blur kam + pehla icon: pill alpha .82→.58 (blur nazar aata
   hai), S icon 36→30 centred margin ke saath (kata nahi).
7. Notepad glass halka/icons kate: paper par ghana glass, button padding.
8. Control Center volume slider kata: panel height screen ke andar cap,
   andar scroll pehle se hai.
9. "My Computer" label kata: cell 118→132, max_width_chars 12→16.
10. Settings CPU line kati: wrap on, ellipsize off.
11. Auto-release band wali tabdeeli wapas li gayi (release input hata).
12. Geometry test: taskbar Win11 flush + desktop weather removed lock.

## Local test (harness Xvfb 1920x1080, asal wallpaper)
- py_compile sab, bash -n sab, check.py 15 OK, test_geometry 7 OK,
  test_localai 15 OK, test_system_tools 19 OK.
- app_test: shell PASS (show-desktop assertion ab pass), installer PASS,
  center PASS, writer PASS, sheets PASS.
- files app_test harness mein games.svg na honay se fail (surfaces.sh ko
  convert/rsvg chahiye jo harness mein nahi) — product ka masla nahi,
  final-v2 test mein files PASS tha.
- Desktop full screenshot khud dekhi: icons top-left column, branding
  time ke oopar centre mein, time/date bara aur thora top-centre,
  weather desktop par nahi, taskbar full-width neeche poori, tray
  time bara aur kata nahi.
- Idle shell CPU harness mein ~0.5% (Xvfb, vsync/GL nahi — asal VM/PC
  par CPU aur weather ka asal saboot fresh build mein milega).

## Unproven (build mein dekhna hai)
GRUB boot picture, asal VM CPU/weather, Browser page load (WebKit
harness mein nahi), confirmation dialog asal build mein, physical PC.
Yeh product changes hain — fresh full build lazmi hai, ISO reuse nahi.
