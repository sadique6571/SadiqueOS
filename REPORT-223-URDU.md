# SadiqueOS Build #223 — Fixes Report (Roman Urdu)

Assalam-o-Alaikum bhai, ye report Build #223 ke 13 defects ke fixes ki hai.
Har defect ke liye: asal wajah (evidence ke saath), kiya fix lagaya, aur kiya
abhi **unproven** hai. Koi cheez khamoshi se chhori nahi — jo nahi hua, wo list
mein likha hai.

**Base:** `66e8e68` (fresh apply ke waqt is se aagay koi commit aa gaya ho to
pehle ye diff fresh `main` se compare karain — maine base wahi rakha hai jo
report ke waqt tha).

**Deliverable:** `sadiqueos-build223-fix.zip` — poora project repo structure
mein (196 files, ~15 MB), sirf changed files nahi.

---

## Changed files — test-only vs product

**Product (ISO mein jaati hai — fresh full build lazmi hai):**
`linux/picom.conf`, `linux/midnight.py`, `linux/shell.py`, `linux/installer.py`,
`linux/center.py`, `linux/notepad.py`, `linux/files.py`, `linux/theme.txt`,
`linux/boot-art.sh`, `linux/iso.sh`, `linux/copy-system.sh`,
`linux/system_tools.py`, `linux/app_test.py` (build ISO mein phir run hota hai).

**Test-only (ISO mein nahi jaata — purani ISO reuse ho sakti hai):**
`linux/record.py`, `linux/test_system_tools.py`.

**Recommended build route (aik hi):** main par apply → **ek fresh full ISO
build** → usi build par poori tour (nayi panel_tour steps ke saath). Test-only
files purani ISO par bhi chal sakti hain, lekin picom/installer/GRUB fixes
verify karne ke liye fresh build hi kaam karega — is liye reuse ki raah na
lain.

---

## Defect 1 — Launcher sirf search strip, Pinned/All apps ghayab; band karne ke baad weather card + icons ghayab, sirf clock

**Wajah (code evidence):** Do hisse hain.
(a) *Strip hona:* `popup_transition_200` panel ko `place_panel` se pehle
`show()` kar deta tha. Pehle frame par WM ne default size apply nahi kiya hota,
to window ki allocation sirf search-entry ki requisition (patli strip) hoti thi.
`_open_transition` snapshot isi transient size ka le leta tha, aur shape bhi
usi size par lag jati thi — strip hamesha ke liye jam gayi.
(b) *Band ke baad desktop damage:* `hide()` ke baad compositor ko damage
update nahi milta tha (neeche defect 2), is liye jahan panel tha wahan purane
pixels — weather card aur icons ke hisse — gayab ho gaye; sirf clock bacha
kyunke wo timer par har minute khud repaint hota hai.

**Fix:**
- `place_panel` ab size lock karta hai: `set_size_request` + `_sadique_expected_size`
  + 80ms/350ms verified resize. Control Center ka `fit_control` bhi expected
  size update karta hai.
- `_open_transition` allocation-stability guard: snapshot lene se pehle size
  do polls tak stable hona chahiye, aur expected size se match karna chahiye
  (mismatch par resize + retry). Popup reveal bhi expected size re-assert
  karta hai. Snapshot retries 16→30 (40ms), watchdog 1400→2600ms.
- `_show_again` ab `queue_resize` bhi karta hai; `_reveal_after_open` idle par
  shape dobara compute kar ke poori window aik dafa repaint karta hai.
- Picom damage fix (defect 2) band ke baad wala damage khatam karta hai.

**Tour proof (naya, `record.py`):** launcher ke liye grid-box pixel proof
(`.32,.30→.68,.80` changed fraction) + har panel close ke baad
`_desktop_whole` stats (clock/weather/icons boxes reference desktop se
compare). Dono sirf stats/shot hain — gate wohi hai jo pehle tha (weaken
nahi kiya). Strip wali haalat mein grid proof ~0 aayega, poore panel mein
bara; yehi farq VM log mein dikhega.

**Unproven:** VM par asal proof is build ke baad hi milega.

## Defect 2 — Desktop repaint repeatedly toot-ta hai (weather sliver, icons ghayab, clock aadha cut)

**Wajah (evidence):** `linux/picom.conf` mein `use-damage = true;` tha.
Damage-tracking compositor mein shaped/transparent windows (taskbar glass,
weather card, desktop icons, clock) par partial damage aksar kho jata hai:
window repaint hoti hai, compositor sirf "damaged" hissa uthata hai, baqi
purana/ghayab. Har symptom isi pattern se milta hai — sliver (sirf damage
hissa bacha), icons gayab (damage kabhi aya hi nahi), clock aadha cut (sirf
aadha damage). Launcher band ke baad bhi yehi.

**Fix:** `use-damage = false;` — picom ab har frame poora repaint karta hai.
Blur (`dual_kawase`, strength 17) aur shadow settings bilkul nahi badli.
`app_test.py` mein guard add kiya ke `use-damage = false` aur blur settings
hamesha rahen.

**Trade-off (honest):** Full repaint thoda zyada GPU kaam hai. QEMU software
rendering par CPU bench par asar par sakta hai — VM tour ke CPU numbers se
verify karain. Agar CPU zyada barha to agla step damage ko re-enable kar ke
per-window rules dekhna hai, lekin pehle ye proof chahiye ke full repaint se
damage khatam hota hai.

**Unproven:** Is environment mein GTK/Xvfb nahi hai, is liye local visual
proof nahi ban saka. Ye fix picom ki known damage behaviour par mabni hai,
phir bhi VM mein confirm hona chahiye.

## Defect 3 — Installer aadha ghayab (drive/account/installing/result pages), footer/ghail

**Wajah (evidence — teen competing sizes):** Code mein teen alag sizes thay:
default size `min(1190,W-50) x min(754,H-128)`, `place()` ka `.696W x .80H`,
aur geometry hints `min_width=min(1190,W-50)`, `max_width=W-40`,
`min_height=max(754,.80H-56)`. 1920x1080 par: default 1190x754, hints min
1190x864 — contradiction. Pehli allocation kisi aik size par atki, baqi
content (sidebar, options, Back/Next) repaint nahi hua — sirf partition table
float karti rahi. Final state is liye poora tha ke wo repaint der se aata tha.

**Fix:** Aik hi lock: `_lock_w = clamp(.696W, 340, W-40)`,
`_lock_h = clamp(.80H-56, 340, H-96)` — yehi `place()` ka size tha jo final
state mein sahi dikhta tha (891x520 @1280x720). Default size, size-request,
geometry MIN|MAX hints, aur `_sadique_expected_size` sab isi aik lock par.
Plus `_installer_size_guard` on `size-allocate`: allocation lock se hata to
foran wapas, match par kuch nahi (recurse nahi hota). Footer fixed rehta hai,
page scroller mein scroll hota hai — pehle wali design hi thi, sirf size
lock pakka kiya.

**Use-all-space lock (verify kiya, pehle se sahi tha):**
- Har drive choose par `use_all` tick ON, size khaali, slider aakhir par
  aur band (`set_sensitive(False)`), label "All space (24 GB)".
- Slider drag: sensitive False hai is liye drag ho hi nahi sakta; aur
  `size_changed` agar `use_all` active ho to value upper par hi rakhta hai.
- Row click / Alt+D: Alt+D idempotent hai (set ON, kabhi toggle off nahi —
  run 216 fix, code mein maujood tha, verify kiya).
- Alt+B/Alt+C: `set_active(True)` seedha ON, toggle nahi (run 212 fix).
- Refresh: `select.set_active(0)` → `choose()` dobara sab reset.
Koi gesture tick untick nahi kar sakta — maine sab paths parh kar verify
kiya, koi change nahi chahiye tha.

**Unproven:** VM mein har page ki first-frame picture is build ke baad hi
milegi.

## Defect 4 — App transitions mein incomplete/black/wallpaper-inside frames

**Wajah (evidence):** Writer frames (images 14/16) mein ribbon + paper sliver
ke andar wallpaper dikh raha tha — window shape/size sahi thi magar page area
abhi transparent thi (child paint nahi hua tha). Image 15 poori kaali frame
thi. Snapshot guard sirf edges dekhta tha (glass backdrop par 0 edges =
reject, real content ~20 edges = accept), lekin "toolbar painted, page
transparent" wali haalat edges pass kar leti thi.

**Fix:**
- `_snapshot_has_content` mein transparent-interior guard: inner grid ke
  35% se zyada samples transparent (alpha<24) hon to snapshot reject —
  painted Midnight window lagbhag har jagah opaque glass hoti hai.
- Allocation-stability wait (defect 1 wala guard) — snapshot hamesha final
  size par.
- Retries 30×40ms (~1.2s), watchdog 2600ms taake retry ke beech reveal na ho.
- `_show_again` + `queue_resize`, reveal ke baad idle par reshape + full
  repaint — black backing/strip/square corners ka koi raasta nahi bacha.
Genie animation ki timing/shape nahi badli.

**Unproven:** "koi black frame kabhi nahi" ka dawa VM tour ke frames hi
saboot honge; video ~7.9fps hai is liye smoothness ka dawa nahi karta.

## Defect 5 — Task Manager total CPU 49-50%, rows sum ~2%

**Wajah (do bugs, code se prove):**
(a) `measure()` ka pehla sample since-boot average tha: `previous` seed
`(0,0)` se `1-(idle-0)/(total-0)` = boot se ab tak ka average (~50%) — rows
interval-based thay (~2%). Isi liye mismatch.
(b) Chhupa window par `measure()` `return False` karta tha — GLib timeout
hamesha ke liye band. Window khulne ke transition ke dauran timer mar
gaya, meter pehle wale (galat) sample par atka raha.
Processes list sirf apne user ki thi (`ps -u uid`), is liye rows aur bhi
kam sum karte thay.

**Fix (`system_tools.py` + `center.py`):**
- Naya `cpu_percent_between(previous, current)` — seed par None (kabhi
  since-boot nahi), zero-span/reset par None, 0–100 clamp.
- Timer ab kabhi nahi marta: har tick seed update, pehla tick sirf seed,
  percent aglay interval se.
- Process list all-users: `ps -eo pid=,rss=,comm=` (per-process CPU pehle
  se interval-tick method se tha, wo sahi tha).

**Local proof:** `test_cpu_percent_between` unit test pass (19/19
`test_system_tools` suite OK). VM par meter vs rows sum ka asal saboot
is build ke baad milega.

## Defect 6 — Weather hamesha Offline

**Wajah:** Fetch pehle bhi main-thread retry (20s) aur log file ke saath
tha, lekin 30-min cadence par. QEMU mein network aksar tour shuru honay
ke baad ata hai; pehli koshish fail → agli koshish 30 min baad — tour ke
andar hamesha Offline.

**Fix (`shell.py`):**
- Backoff retries main thread se: 20s, 60s, 180s, phir 600s cap — har
  fail count + timestamp ke saath `~/.cache/sadique/weather.log` mein
  (`fail #N repr(exc)`), success par counter reset aur `ok <temp>` log.
- Card sirf tabhi Offline dikhata hai jab forecast sach mein na aya ho;
  log hi saboot hoga ke network tha ya nahi (DNS/timeout/HTTP wajah
  har retry par likhi).

**Tour proof:** `panel_tour` mein Terminal step `cat ~/.cache/sadique/weather.log`
screen par dikhata hai — picture hi evidence hai.

**Unproven/honest:** Agar VM mein bahar ka network hi na ho to Offline
sahi hai; log batayega. Sun/moon visual detail (NASA-yellow round sun,
real moon phase) pehle se clear thi report ke mutabiq — fetch path fix
kaisa asar karta hai ye VM picture batayegi. Maine drawing code nahi
chhera.

## Defect 7 — Confirmation dialog mein do footers

**Wajah:** `themed_dialog` parent (installer) se chhota aur centred tha;
parent ka Back/Review footer neeche dikhta rehta tha, dialog ke
Cancel/Install ke saath do footers lagte thay.

**Fix:** Dialog ke peeche parent par poora dim backdrop window
(rgba 0.01,0.03,0.10,0.62, parent ki shape/size par, empty input shape
= click-through, dialog destroy par khatam). Ab sirf aik footer nazar
aata hai.

**Unproven:** VM picture is build ke baad.

## Defect 8 — Notepad bahut solid/dark

**Wajah:** `notepad.py` ka textview apni private gradient
(`rgba .30` over `#211a4c` base) use karta tha — shared glass family se
bahar, is liye baqi apps ke muqabilay mein kaafi gehra lagta tha.

**Fix:** Textview ab shared inner surface (`inner_bg`, inner alpha .16)
par hai, background transparent — wallpaper/streak halki nazar aati hai
aur Notepad baqi glass apps jaisa lagta hai. Text color/caret wahi
rahe. (Readability VM picture par check karain — agar bright streak par
text halka lage to inner alpha sirf Notepad ke liye thorha barha sakte
hain, lekin pehle demo-match default rakha hai.)

## Defect 9 — Missing visual proof (Browser, Terminal, Notifications, Clipboard, Screenshot-annotate)

`record.py` (test-only) mein `panel_tour()` add ki:
- **Terminal:** Launcher search → Terminal label click (Enter ka activate
  reversed-grid par bharosa nahi) → picture → `cat weather.log` picture.
- **Clipboard panel:** Ctrl+Alt+C → picture → Esc band + desktop-diff stats.
- **Notifications panel:** Ctrl+Alt+N → picture → Esc band → picture.
- **Screenshot:** Print → preview → Annotate button click → picture → Esc.
- **Browser** tour list mein add (`'b'` shortcut + dock-centre click).

Sab steps `_soft` hain (screenshot/OCR proofs fragile hain — tour aagay
barhegi) lekin har step ki settled picture ab asli preview mein hogi.
**Video ~7.9fps hai — smoothness ka koi dawa nahi karta.** GRUB ki
picture phir bhi nahi milegi kyunke harness GRUB capture nahi karta
(neeche defect 10).

## Defect 10 — GRUB menu doubling (1920x1080 aur 2560x1440, ISO + installed)

**Wajah (picture image 30 se saaf):** Do cheezain repeat ho rahi thin:
faint GRUB text-mode window (640x480) + bari gfx menu, aur font itna
bara ke entries clip. Code se: pehle `terminal_output gfxterm` theme
load honay ke baad ata tha — GRUB pehle chhoti fallback mode par menu
paint kar ke phir bari mode par dobara draw karta, purani jagah par
faint duplicate reh jati. Font 30px strike par chhoti modes mein entry
text panel se clip hota tha; `item_height=40` boot-art tile assumption
(39+18 pad) se bhi match nahi karta tha. Labels (timeout 80%, help 86%)
menu box (32%+44%=76%) ke qareeb thay aur bari font par edge se kat
jate thay.

**Fix (source aik jagah — `theme.txt`/`boot-art.sh`, ISO aur installed
dono wahi theme lete hain):**
- Font 30→24 (`theme.txt` + `grub-mkfont` strike dono 24).
- `item_height=34`, `item_spacing=8`, `item_padding=16` — entry text ke asal amat ke mutabiq.
- Menu box: left 12%, top 25%, width 76%, height 54% (labels se oopar band).
- Timeout label top 82%, help top 89%, dono 24pt — 640x480 fallback par bhi cut nahi.
- Title `menu.jpg` mein baked hai; theme title-text khaali hi rakha
  (doosra title kabhi nahi aayega).
- `iso.sh`: `terminal_output gfxterm` pehle, `clear`, phir theme load —
  pehla frame hi full-screen mode, aik hi paint, koi duplicate nahi.
- `copy-system.sh` (installed): `GRUB_TERMINAL_OUTPUT=gfxterm` +
  `GRUB_FONT` add taake installed GRUB bhi isi tarah pehle frame se
  gfx mode par aaye.

**Unproven (saaf):** Yahan GRUB run nahi ho sakta (koi harness nahi) —
**koi GRUB picture nahi hai**. Font size/mode order GRUB ke known
behaviour par mabni hai. VM boot par ISO aur installed dono ki menu
picture leni hogi; agar phir bhi doubling ho to next suspect
`gfxpayload=keep` pehle wala paint hai (us waqt wo bhi re-order karna
hoga). Ye wala dawa build-proof nahi hai.

## Defect 11 — Taskbar installation ke baad neeche kata

**Wajah:** Taskbar geometry shell start ki resolution par lock thi;
`position()` planned height istemal karta tha, actual allocated height
se nahi. Install ke baad resolution badli to glass bottom + running
dots screen edge se kat gaye.

**Fix (`shell.py`):**
- `position()` ab `dock_glass` ki height `set_size_request` se lock
  karta hai (taskbar height ke barabar) aur bottom nayi actual
  allocated window height se anchor karta hai.
- `_relayout_for_current_monitor` Screen `monitors-changed` /
  `size-changed` par: global `rect` update, wallpaper resize, brand/
  clock/date/weather/install-icon/desktop icons nayi jagah, dock
  size/position/theme dobara apply. Ab resolution badalnay par poori
  desktop geometry nayi screen ke hisab se banti hai — live aur
  installed dono par.

**Note:** Maximized apps taskbar ke oopar rukte hain — ye existing
workarea behaviour hai, nahi chhera.

## Defect 12 — Demo match (icons, colouring, sab kuch)

Jo pehle se demo-match tha (nahi chhera): Midnight Indigo palette,
Colloid icons, taskbar layout (centred icons, cyan underline, tray
set), glass family (outer .40 / inner .16 / blur 17), branding/
weather positions, installer .696W x .80H frame, Write
Ribbon/paper. Is session mein demo-language mein jo add hua:
calendar popup (taskbar clock click), desktop menu Refresh, timezone
selector, Display Transparency slider, default-apps rows — sab maujooda
glass/card style mein, koi extra non-demo feature remove/restyle nahi
kiya (tray Clipboard/Notifications, show-desktop strip, Computer/
Trash, screenshot, restore points, PIN sab apni jagah).

**Honest limit:** Poori icon-by-icon audit is session mein VM pictures
ke baghair nahi ho sakti thi — jo code-level mismatch mila (Notepad
darkness, GRUB font, dialog footer, installer sizes) wo fix kiya.
Baqi visual match VM tour pictures se hi prove hoga; koi asset copy
nahi ki, koi Win11/Apple asset nahi liya.

## Defect 13 — Transparency control, desktop menu, OS essentials

**Transparency (Settings > Display):** Display dialog mein Glass
section add kiya — Transparency (key `glass`, 30–95, default 70 = demo
outer 0.40) aur Glass blur (key `glass_blur`, 0–20, default 17).
Wahi keys jo Appearance sliders use karte hain, `ui.change` se
live-apply + `appearance.json` save, koi alag storage nahi. Appearance
slider ka naam bhi "Glass tint" → "Transparency" kar diya (search
index update). Readability floors midnight paint mein pehle se hain
(app windows 0.62, maximized 0.92, dialogs 0.96) — slider sirf global
glass badalta hai, floors nahi girte.

**Desktop right-click menu (working):** Pehla item ab **Refresh** hai
(`_refresh_desktop`: wallpaper repaint, branding/clock/weather dobara
jagah+paint, icons sort, covered-state reset, poori desktop queue
redraw — defect 2 ki damage ki bhi reliable recovery). Baqi: New
Folder (asal folder banata hai, phir Files mein kholta hai), Sort
Icons by Name, Open Terminal, Change Wallpaper, Display Settings
(ab `sadique-center System` kholta hai jahan Display dialog hai),
About, aur "Show Desktop Icons" check item (icons chhupana/dikhana —
sync_desktop gate). Files window ki gallery jaisi koi fake entry nahi.

**OS essentials audit:**
- *Pehle se thay:* calendar-popup nahi tha; timezone sirf static card
  tha; DND toggles, Trash restore, EN/UR indicator, clipboard/
  notification tray + Ctrl+Alt+C/N, screenshot Print + annotator,
  night light — sab maujood thay.
- *Is session mein add hue:* taskbar-clock calendar popup, asal
  timezone ComboBoxText (Settings > Language & Region — `timedatectl`/
  `pkexec`, shell clocks ab `ui.options['timezone']` parhtay hain,
  default Asia/Karachi), desktop Refresh/sort/show-hide-icons menu,
  Display Transparency sliders, Default browser/text-editor rows
  (System page, Gio `set_as_default_for_type` — asal mimeapps save),
  Empty Trash (Files > Trash context menu, confirm ke baad saari
  items + .trashinfo delete).
- *Abhi bhi nahi add kiya (list mein, khamoshi se chhoda nahi):*
  mukammal default-apps page (sirf browser/editor rows hain), system
  volume slider (tray popup pehle se hai), lock-screen basics (PIN
  greeter pehle se hai). In mein se koi bhi "missing basic" nahi tha
  jo tour ko rokta; default-apps poora page aglay run mein agar
  chahiye to alag se.

---

## Local checks (jo is environment mein ho sakay)

- `python3 -m py_compile linux/*.py` — OK.
- `bash -n linux/*.sh` — OK.
- `python3 -m unittest test_system_tools` — 19/19 OK (naya
  `test_cpu_percent_between` shamil).
- `python3 linux/check.py` — 7/7 OK.
- `test_account` ke 2 errors is sandbox mein `chown` permission ki
  wajah se hain (code se mutaliq nahi — pehle bhi aise hi thay);
  `test_editor` is environment mein GTK hi nahi (`gi` module missing)
  is liye run nahi ho saka. Dono ko CI/VM mein confirm karain.
- **GTK/Xvfb is sandbox mein available nahi hai** — is liye placement/
  repaint/GRUB ke koi local visual proofs nahi ban sakay. Ye sab
  upar "unproven" mein imandari se likha hai.

## Explicit unproven / unfixed list

1. **Koi VM proof is run mein nahi bana** (GTK harness maujood nahi).
   Har visual fix (Launcher strip, desktop damage, installer first
   frame, transitions, double footer, Notepad glass, GRUB, taskbar)
   build + VM tour ke baad hi proven hoga.
2. **GRUB doubling** — fix code-level hai (mode-first + font 24 + box
   geometry); koi GRUB picture nahi. VM boot par dono (ISO/installed)
   ki menu picture lazmi leni hai.
3. **Picom `use-damage=false` ka CPU asar** QEMU par measure karna
   baqi hai; agar tour CPU numbers barhay to damage ko per-window
   rules ke saath dobara dekhna hoga.
4. **Weather Online honay** ka saboot `~/.cache/sadique/weather.log`
   ki VM picture hai (`tour-weather-log` step) — network na ho to
   Offline sahi rahega, log wajah batayega.
5. **Task Manager meter vs rows** ka asal saboot VM mein hi milega;
   unit test sirf interval-math prove karta hai.
6. **Demo-match poora audit** (har icon/colour) VM pictures ke baghair
   mukammal nahi ho saka — code-level mismatches fix kar diye.
7. **Physical PC / GPU / Secure Boot / asal Windows dual-boot /
   printer** — pehle ki tarah unverified hain; partitioning asal disk
   par test nahi ki jayegi.

## Build route (aik hi — upar bhi likha)

1. Ye zip fresh `main` (base `66e8e68`) se compare karke apply karain.
2. **Ek fresh full ISO build** chalayain (product files badli hain —
   purani ISO reuse nahi hogi).
3. Usi build par poori VM tour chalayain: nayi `panel_tour` pictures
   (Terminal/weather.log, Clipboard, Notifications, Screenshot
   annotate, Browser) + launcher grid proof + desktop-whole stats +
   GRUB menu pictures (ISO aur installed) + Task Manager meter photo.
4. Application ke baad hi push/build/release ka faisla — is run mein
   maine kuch push/build/release nahi kiya.
