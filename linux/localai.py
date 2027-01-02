#!/usr/bin/python3
"""SadiqueOS Local AI: halka, offline, on-device smart suggestions.

Koi model download nahi, koi network nahi, koi background CPU nahi.
Sirf tez local analysis (extractive summary, keywords, action items,
number insights) jo button dabane par chalta hai. Data device se bahar
kabhi nahi jata.
"""
import re
from collections import Counter

STOP = set('''the a an and or of to in is are was were be been it its this that
with for on as at by from not but have has had will would can could should
hai hain ka ki ke ko se mein par aur bhi yeh woh jo na kar ke liye'''.split())


def _sentences(text):
    parts = re.split(r'(?<=[.!?؟])\s+|\n+', text or '')
    return [p.strip() for p in parts if len(p.strip()) > 12]


def _words(text):
    return [w for w in re.findall(r'[A-Za-zÀ-ÿ؀-ۿ]{3,}', (text or '').lower())
            if w not in STOP]


def keywords(text, count=6):
    return [w for w, _ in Counter(_words(text)).most_common(count)]


def summarize(text, count=3):
    sents = _sentences(text)
    if not sents:
        return ''
    if len(sents) <= count:
        return ' '.join(sents)
    freq = Counter(_words(text))
    scored = []
    for i, s in enumerate(sents):
        ws = _words(s)
        score = sum(freq[w] for w in ws) / max(1, len(ws)) ** 0.5
        if i == 0:
            score *= 1.25
        scored.append((score, i, s))
    best = sorted(sorted(scored, reverse=True)[:count], key=lambda x: x[1])
    return ' '.join(s for _, _, s in best)


def action_items(text):
    marks = ('todo', 'to do', 'karna', 'karni', 'karo', 'please', 'must',
             'should', 'deadline', 'kal tak', 'reminder', 'note:', 'action')
    out = []
    for line in re.split(r'\n+|(?<=[.!?])\s+', text or ''):
        low = line.strip().lower()
        if low and any(m in low for m in marks):
            out.append(line.strip(' -•\t'))
    return out[:8]


def clean_text(text):
    out = re.sub(r'[ \t]+', ' ', text or '')
    out = re.sub(r' *\n *', '\n', out)
    out = re.sub(r'\n{3,}', '\n\n', out)
    out = re.sub(r' ([,.!?;:])', r'\1', out)
    out = re.sub(r'(^|[.!?]\s+)([a-z])',
                 lambda m: m.group(1) + m.group(2).upper(), out)
    return out.strip()


def title_suggestion(text):
    keys = keywords(text, 3)
    if not keys:
        return ''
    return ' '.join(k.title() for k in keys)


def analyze_text(text):
    """Return (heading, body) sections for the AI panel."""
    text = (text or '').strip()
    if not text:
        return [('Local AI', 'Pehle kuch likho ya page kholo, phir AI '
                              'summary aur suggestions dega. Sab kuch '
                              'offline, isi device par.')]
    words = len(text.split())
    sections = [('Summary (offline)', summarize(text) or text[:400])]
    keys = keywords(text)
    if keys:
        sections.append(('Keywords', ', '.join(keys)))
    title = title_suggestion(text)
    if title:
        sections.append(('Suggested title', title))
    acts = action_items(text)
    if acts:
        sections.append(('Action items', '\n'.join('• ' + a for a in acts)))
    tips = []
    if words > 250:
        tips.append('Text lamba hai (%d words) — headings se parhna asaan hoga.' % words)
    if clean_text(text) != text:
        tips.append('Spacing/capital saaf karne ki gunjaish hai — "Clean text" dabao.')
    if not acts and words > 60:
        tips.append('Koi action item nahi mila; "TODO:" likhne se AI pakad lega.')
    if tips:
        sections.append(('Smart suggestions', '\n'.join('• ' + t for t in tips)))
    return sections


def analyze_numbers(values):
    """values: list of floats. Sheet insights + formula suggestions."""
    nums = [float(v) for v in values if isinstance(v, (int, float))]
    if not nums:
        return [('Local AI', 'Sheet mein number wale cells nahi mile. '
                              'Numbers likho, AI total/average/trend bata dega.')]
    total = sum(nums)
    avg = total / len(nums)
    lo, hi = min(nums), max(nums)
    sections = [('Numbers ka khulasa',
                 'Count %d · Total %g · Average %.2f · Sab se chota %g · '
                 'Sab se bara %g' % (len(nums), total, avg, lo, hi))]
    if len(nums) >= 2:
        half = len(nums) // 2
        first = sum(nums[:half]) / max(1, half)
        second = sum(nums[half:]) / max(1, len(nums) - half)
        if second > first * 1.05:
            trend = 'Trend upar ja raha hai (%.2f → %.2f).' % (first, second)
        elif second < first * 0.95:
            trend = 'Trend neeche aa raha hai (%.2f → %.2f).' % (first, second)
        else:
            trend = 'Trend taqreeban stable hai (%.2f → %.2f).' % (first, second)
        sections.append(('Trend', trend))
    spread = hi - lo
    outliers = [n for n in nums if spread and abs(n - avg) > 1.5 * (spread / 2)]
    if outliers:
        sections.append(('Dhyaan dein', 'Baqi se bohat alag values: ' +
                         ', '.join('%g' % n for n in outliers[:6])))
    sections.append(('Formula suggestions',
                     '=SUM(range) total ke liye\n=AVERAGE(range) average ke liye\n'
                     '=MAX(range) / =MIN(range) bara/chota number'))
    return sections


def show_panel(parent, title, sections, insert_fn=None):
    """Theme-matched glass AI panel. insert_fn(text) optional."""
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    import midnight as ui
    dialog = Gtk.Window(name='sadiqueDialog', modal=True, decorated=False,
                        resizable=False, transient_for=parent)
    dialog.set_default_size(ui.ref_px(760), ui.ref_px(620))
    try:
        ui.round_edges(dialog)
    except Exception:
        pass
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.ref_px(12),
                   border_width=ui.ref_px(22))
    dialog.add(body)
    head = Gtk.Box(spacing=ui.ref_px(12))
    try:
        head.add(ui.icon('logo', ui.ref_px(34)))
    except Exception:
        pass
    head.add(Gtk.Label(label=title, name='dialogTitle', xalign=0))
    badge = Gtk.Label(label='Offline · On-device', name='dialogSub')
    head.pack_end(badge, False, False, 0)
    body.add(head)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=ui.ref_px(14))
    plain = []
    for heading, text in sections:
        inner.add(Gtk.Label(label='✦ ' + heading, name='dialogTitle', xalign=0))
        lab = Gtk.Label(label=text, xalign=0, wrap=True, selectable=True)
        inner.add(lab)
        plain.append(heading + '\n' + text)
    scroll.add(inner)
    body.pack_start(scroll, True, True, 0)
    row = Gtk.Box(spacing=ui.ref_px(12), halign=Gtk.Align.END)
    copy_btn = Gtk.Button(label='Copy', name='dialogBtn')
    copy_btn.set_size_request(ui.ref_px(150), ui.ref_px(54))

    def _copy(_b):
        from gi.repository import Gdk
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clip.set_text('\n\n'.join(plain), -1)
        copy_btn.set_label('Copied ✓')
    copy_btn.connect('clicked', _copy)
    row.add(copy_btn)
    if insert_fn is not None:
        ins = Gtk.Button(label='Insert', name='dialogBtnPrimary')
        ins.set_size_request(ui.ref_px(150), ui.ref_px(54))

        def _insert(_b):
            insert_fn('\n\n'.join(plain))
            dialog.destroy()
        ins.connect('clicked', _insert)
        row.add(ins)
    close = Gtk.Button(label='Close', name='dialogBtnPrimary')
    close.set_size_request(ui.ref_px(150), ui.ref_px(54))
    close.connect('clicked', lambda _b: dialog.destroy())
    row.add(close)
    body.add(row)
    dialog.connect('key-press-event',
                   lambda _w, e: dialog.destroy() or True
                   if e.keyval == 65307 else False)
    dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    dialog.show_all()
    return dialog


# --- Agent plan: computer chalana, khatarnak kaam par approval ---
# Shutdown/restart/logout/sleep yahan nahi: woh chote kaam hain,
# foran chalte hain, alag confirm/password nahi.
DANGER_WORDS = ('delete', 'hatao', 'mitao', 'remove', 'uninstall', 'install',
                'format', 'partition',
                'password', 'factory reset', 'update karo', 'upgrade')
# Bina model ke algorithm commands: Roman Urdu pehle, English bhi.
# Har app ke saaray aam naam — "tasveerein kholo", "open photos".
APP_WORDS = {'browser': 'Browser', 'internet': 'Browser', 'web': 'Browser',
             'files': 'Files', 'file manager': 'Files', 'folder': 'Files',
             'writer': 'Writer', 'word': 'Writer', 'document': 'Writer',
             'sheets': 'Sheets', 'excel': 'Sheets', 'spreadsheet': 'Sheets',
             'notes': 'Notes', 'notepad': 'Notes', 'note pad': 'Notes',
             'settings': 'Settings', 'setting': 'Settings',
             'terminal': 'Terminal', 'command line': 'Terminal',
             'store': 'Store', 'app store': 'Store', 'dukaan': 'Store',
             'player': 'Player', 'music': 'Player', 'video': 'Player',
             'gana': 'Player', 'gaana': 'Player',
             'photos': 'Photos', 'photo': 'Photos', 'tasveer': 'Photos',
             'tasveerein': 'Photos', 'viewer': 'Photos', 'pdf': 'Photos',
             'ai': 'AI', 'sadique ai': 'AI', 'installer': 'Installer',
             'install sadiqueos': 'Installer'}
APP_COMMANDS = {'Browser': ('sadique-browser',), 'Files': ('sadique-files',),
                'Writer': ('sadique-office', 'writer'),
                'Sheets': ('sadique-office', 'sheets'),
                'Notes': ('sadique-notepad',),
                'Settings': ('sadique-center', 'Home'),
                'Terminal': ('sadique-terminal',),
                'Store': ('sadique-center', 'Apps'),
                'Player': ('sadique-player',),
                'Photos': ('sadique-viewer',),
                'AI': ('sadique-ai', '--app'),
                'Installer': ('sadique-installer',)}
# Settings ke andar ke page seedha kholo: "wifi settings kholo".
SETTINGS_PAGES = {'wifi': 'Network', 'wi-fi': 'Network',
                  'network': 'Network', 'internet settings': 'Network',
                  'bluetooth': 'Bluetooth', 'appearance': 'Appearance',
                  'theme settings': 'Appearance', 'accounts': 'Accounts',
                  'account': 'Accounts', 'language': 'Language',
                  'zuban': 'Language', 'accessibility': 'Accessibility',
                  'privacy': 'Privacy', 'updates': 'Updates',
                  'update settings': 'Updates', 'printers': 'Printers',
                  'printer': 'Printers', 'system settings': 'System',
                  'task manager': 'System', 'processes': 'System'}
FOLDER_WORDS = {'downloads': 'Downloads', 'download': 'Downloads',
                'documents': 'Documents', 'document folder': 'Documents',
                'pictures': 'Pictures', 'tasveeron wala folder': 'Pictures',
                'music folder': 'Music', 'videos': 'Videos',
                'home': '', 'ghar': '', 'trash': '.local/share/Trash/files',
                'kachra': '.local/share/Trash/files'}
OPEN_VERBS = ('kholo', 'khol do', 'kholna', 'open', 'chalao', 'chala do',
              'start', 'launch', 'dikhao', 'show', 'le jao', 'jao')
CLOSE_VERBS = ('band karo', 'band kar do', 'close', 'bandh karo')


def _danger_word(low):
    """Khatarnak lafz poora lafz ho tab hi: 'information' mein
    'format' aur 'installer' mein 'install' danger nahi hai."""
    for word in DANGER_WORDS:
        if re.search(r'\b' + re.escape(word) + r'\b', low):
            return word
    return None


def _negated_or_question(low):
    """'mat karo' / 'nahi karna' / 'kya hai?' wala jumla command
    nahi hai — aisi baat par power/wifi/theme khud na chale."""
    if '?' in low or "don't" in low or 'do not' in low:
        return True
    return bool(re.search(
        r'\b(mat|nahi|nahin|never|cancel|kya|kaise|kahan|kyun|'
        r'matlab|how|what|why|when)\b', low)) or \
        'na karo' in low or 'na kar' in low


# Mustaqbil / bayan wala jumla command nahi hai: "shaam ko restart
# karna", "ek ghante baad band karo", "next week", "karna parega",
# "us ne kaha computer band karo" — yeh sab foran nahi chalna
# chahiye.  Sirf saaf, abhi wala imperative command hai.
_FUTURE_RE = re.compile(
    r'\b(kal|parso|parson|tomorrow|later|shaam|sham|subah|raat ko|'
    r'next week|next month|agle hafte|aglay hafte|agle mahine|'
    r'parega|paregi|paray ga|hoga|hogi|karna hai|karni hai|'
    r'karna hoga|chahiye tha|soch raha|soch rahi|plan hai|'
    r'us ne kaha|usne kaha|unho ne kaha|unhon ne kaha|'
    r'he said|she said|they said|kaha tha|kehta hai|kehti hai)\b'
    r'|\b(ek|do|teen|char|paanch|\d+)\s+'
    r'(ghante|ghanta|minute|minutes|min|second|seconds|din|hafta|'
    r'hafte|mahina|mahine|hour|hours)\s+(baad|bad|later)\b'
    r'|\bbaad mein\b|\bbad mein\b|\bbaad me\b'
    r'|\bshaam ko\b|\bsubah ko\b|\braat ko\b')


def _future_or_statement(low):
    return bool(_FUTURE_RE.search(low))


def _command_blocked(low):
    """Ek hi gate: negation, sawal, ya mustaqbil/bayan — teeno par
    koi state-change command nahi banta.  parse_action ke bilkul
    shuru mein lagta hai taake theme/dark/transparency/adaptive/
    media/file-search sab isi se guzrein, koi raasta gate se
    bahir na rahe."""
    return _negated_or_question(low) or _future_or_statement(low)


def plan_command(text):
    """Return steps: dicts {title, detail, danger}. Offline rule plan;
    chota model (optional download) isi plan ko behtar samjhega."""
    low = (text or '').lower().strip()
    if not low:
        return []
    steps = []
    action = parse_action(text)
    if action and action.get('op') == 'power':
        steps.append({'title': action['title'], 'danger': False,
                      'detail': 'Foran ho jayega — alag confirm nahi'})
        return steps
    for word, app in APP_WORDS.items():
        if _has(low, word) and _has(low, *OPEN_VERBS):
            steps.append({'title': app + ' kholo', 'danger': False,
                          'detail': 'Safe kaam — approval nahi chahiye',
                          'app': app})
            break
    if any(v in low for v in ('search', 'dhoondo', 'dhundo', 'find')):
        steps.append({'title': 'Files mein search karo', 'danger': False,
                      'detail': 'Sirf parhna hai, kuch badlega nahi'})
    if any(v in low for v in ('volume', 'awaz', 'brightness', 'roshni')):
        steps.append({'title': 'Volume/brightness badlo', 'danger': False,
                      'detail': 'Wapas bhi ho sakta hai'})
    danger = _danger_word(low)
    if danger:
        steps.append({'title': 'Khatarnak kaam: ' + danger, 'danger': True,
                      'detail': 'Pehle approval card aayega — bina '
                                'haan ke kuch nahi hoga'})
    if not steps:
        steps.append({'title': 'Samajh nahi aaya — aur wazeh likho',
                      'danger': False,
                      'detail': 'Misaal: "Browser kholo", "purani files '
                                'delete karo"'})
    return steps


# --- Learning memory: preferences/habits, sirf offline, delete option ---
def _memory_file():
    from pathlib import Path
    return Path.home() / '.config/sadique/ai-memory.json'


def _write_json(path, data):
    """Yaad/workflow atomic + sirf apne user ke liye (0600) likho:
    aadha likha file crash par poori yaad kharab nahi karta, aur
    task titles/type text doosre local user ko nahi milte."""
    import json, os, tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent),
                               prefix=path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w') as fh:
            json.dump(data, fh)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_memory():
    import json
    try:
        data = json.loads(_memory_file().read_text())
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def learn(event):
    """Ek adat note karo (masalan 'app:Writer'). Network bilkul nahi."""
    import json, time
    mem = load_memory()
    counts = mem.setdefault('counts', {})
    counts[event] = int(counts.get(event, 0)) + 1
    mem['last'] = {'event': event, 'time': int(time.time())}
    try:
        path = _memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, mem)
    except OSError:
        pass
    return mem


def habits():
    mem = load_memory()
    counts = mem.get('counts', {})
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:6]
    if top:
        return [('Sab se zyada istemal', ', '.join(
            '%s (%d dafa)' % (k.split(':', 1)[-1], v) for k, v in top))]
    return [('Yaad khaali hai', 'AI abhi kuch nahi seekha — '
                                'apps istemal karne se adat banti hai')]


# --- Kaam ki yaad: jo kaam AI se karwaya, woh khud yaad kar le ---
# Har mukammal kaam (app kholna, theme, form bharna, submit...) yahan
# note hota hai taake agli dafa ek click/bolne par dobara ho jaye.
# Sirf kaam ka naam + labels yaad rehte hain — form ki details/values,
# password, OTP, PIN, CNIC kabhi save nahi hote.  Sab offline isi
# computer par (ai-memory.json), "Yaad delete karo" se saaf ho jata hai.
_TASK_SECRET = ('password', 'passcode', 'otp', 'pin', 'cnic', 'card',
                'cvv', 'secret', '2fa', 'verification code',
                'security code', 'one-time code', 'authentication code',
                'login code', 'recovery code', 'access code')


def _is_secret_label(text):
    """Secret lafz lafz ki shuruaat par ho: 'OTP code'/'Pincode'
    secret hai, 'Shopping' mein 'pin' secret nahi."""
    return bool(re.search(
        r'\b(?:password|passcode|otp|pin|cnic|card|cvv|secret|2fa|'
        r'verification\s+code|security\s+code|'
        r'one[-\s]?time\s+(?:code|password)|'
        r'auth(?:entication)?\s+code|login\s+code|'
        r'recovery\s+code|access\s+code)',
        str(text or ''), re.I))

def _clean_task_text(text):
    import re
    text = ' '.join(str(text or '').split())[:160]
    low = text.lower()
    if _is_secret_label(low):
        return ''
    # Form values yaad mein na jayein: email, 4+ digit wale number
    # (OTP/PIN/cell/CNIC) aur "name mein Ali Raza likho" jaisi
    # poori value hamesha chhupao, sirf kaam/labels yaad rahein.
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '•••', text)
    text = re.sub(r'\b\d[\d\- ]{2,}\d\b', '•••', text)
    if any(w in low for w in ('likho', 'bharo', 'fill')):
        text = re.sub(
            r'(?i)\b(mein|main|:)\s+.+?'
            r'(?=\s+(?:likho|likh\s+do|bharo|daalo|dalo)\b|[,;]|$)',
            r'\1 •••', text)
    text = re.sub(
        r'(?i)\b(mera naam|my name is)\s*(?:hai|is|:)?\s+'
        r'[A-Za-z]+(?:\s+[A-Za-z]+){0,2}', r'\1 •••', text)
    return text

def remember_task(title, kind='kaam', detail='', command=''):
    """Mukammal kaam yaad karo.  Dobara wahi kaam ho to count barhta
    hai, list mein sab se upar aa jata hai.  Zyada se zyada 30 kaam."""
    import json, time
    title = _clean_task_text(title)
    if not title:
        return False
    detail = _clean_task_text(detail)
    command = _clean_task_text(command)
    mem = load_memory()
    tasks = [t for t in mem.get('tasks', []) if isinstance(t, dict)]
    key = title.lower()
    old = next((t for t in tasks if str(t.get('title','')).lower() == key), None)
    tasks = [t for t in tasks if str(t.get('title','')).lower() != key]
    tasks.insert(0, {
        'title': title, 'kind': str(kind or 'kaam')[:24],
        'detail': detail, 'command': command,
        'count': (int(old['count']) if old and
                  str(old.get('count', '')).isdigit() else 0) + 1,
        'last': int(time.time())})
    mem['tasks'] = tasks[:MAX_REMEMBERED_TASKS]
    try:
        path = _memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, mem)
        return True
    except OSError:
        return False

def task_history(limit=8):
    tasks = [t for t in load_memory().get('tasks', [])
             if isinstance(t, dict) and t.get('title')]
    return tasks[:limit]

def delete_task(title):
    import json
    mem = load_memory()
    before = mem.get('tasks', [])
    mem['tasks'] = [t for t in before
                    if str(t.get('title','')).lower() != str(title).lower()]
    if len(mem['tasks']) == len(before):
        return False
    try:
        _write_json(_memory_file(), mem)
        return True
    except OSError:
        return False

def find_remembered_task(text):
    """Bolo 'wahi kaam dobara karo' ya kaam ke lafz — yaad se milao."""
    low = (text or '').lower()
    tasks = task_history(30)
    if not tasks:
        return None
    if any(w in low for w in ('wahi kaam', 'dobara karo', 'phir karo',
                              'repeat')) and not any(
            w in low for w in ('form', 'theme', 'browser', 'writer')):
        return tasks[0]
    best, score = None, 0
    for task in tasks:
        words = [w for w in str(task['title']).lower().split() if len(w) > 2]
        hit = sum(1 for w in words if w in low)
        if hit > score:
            best, score = task, hit
    return best if score >= 2 else None


# --- Task queue: jaldi jaldi Enter par kaam line mein ---
# Ek waqt mein 1 active + 20 pending (kul 21) task qabool hote hain.
# Queue sirf isi session ki hai, disk par save nahi hoti — shutdown/
# restart ke baad purane aadhe kaam khud nahi chal parhte.  Mukammal
# kaamon ki alag yaad zyada se zyada 30 unique task rakhti hai.
MAX_PENDING_TASKS = 20
MAX_REMEMBERED_TASKS = 30
_POWER_WORDS = ('computer band', 'shutdown', 'restart', 'reboot',
                'log out', 'logout')

# Masla hal honay ka ishara: user yeh likhe/bole to rukay huway
# masla walay kaam dobara chaltay hain.  Sirf tab jab koi masla
# ruka ho; warna yeh aam command ki tarah jata hai.
_RETRY_WORDS = ('hal ho gaya', 'masla hal', 'theek ho gaya',
                'theek kar diya', 'dobara karo', 'dobara kar do',
                'phir karo', 'phir kar do', 'retry', 'ab kar do',
                'ab karo', 'fixed', 'try again')

class CommandQueue:
    """FIFO queue; masla aaye to prompt kar ke agla kaam chalti hai.

    Masla wala kaam ``issues`` mein ruka rehta hai, baqi pending
    kaam pooray hotay hain.  User masla hal kar ke 'hal ho gaya'
    (ya khaali Enter, jab queue khaali ho) likhe to rukay kaam
    dobara chaltay hain; dobara masla aaye to phir ruk kar prompt
    hota hai — khud bakhud loop nahi chalta.
    """
    def __init__(self, max_pending=MAX_PENDING_TASKS):
        self.max_pending = max_pending
        self.pending = []
        self.active = None
        self.issues = []
        self.done = 0
        self.total = 0
    @property
    def issue(self):
        return self.issues[0] if self.issues else None
    def _power_pending(self):
        texts = ([self.active] if self.active else []) + self.pending
        return any(any(w in t.lower() for w in _POWER_WORDS)
                   for t in texts)
    def enqueue(self, text):
        text = ' '.join(str(text or '').split())[:4000]
        if not text:
            return (False, 'khaali', 0)
        if self._power_pending():
            return (False, 'power', len(self.pending))
        if len(self.pending) >= self.max_pending:
            return (False, 'full', len(self.pending))
        self.pending.append(text)
        self.total += 1
        return (True, '', len(self.pending))
    def start_next(self):
        # Ruka huwa masla aglay kaam ko nahi rokta.
        if self.active is not None or not self.pending:
            return None
        self.active = self.pending.pop(0)
        return self.active
    def finish(self, ok=True, problem=''):
        task, self.active = self.active, None
        if task is None:
            return None
        if ok:
            self.done += 1
        else:
            self.issues.append(
                {'task': task,
                 'problem': str(problem or 'Kaam nahi huwa.'),
                 'number': self.done + len(self.issues) + 1})
        return task
    def is_retry_signal(self, text):
        """'hal ho gaya' jaisa ishara, ya rukay kaam ka wahi text.
        Ishara poora jumla ho tab hi: 'writer ab karo' naya kaam
        hai, woh retry samajh kar ghayab nahi hona chahiye."""
        if not self.issues:
            return False
        clean = ' '.join(str(text or '').split())
        if not clean:
            return False
        if any(clean.lower() == i['task'].lower() for i in self.issues):
            return True
        signal = (r'(?:masla\s+)?(?:hal ho gaya|theek ho gaya|'
                  r'theek kar diya|masla hal(?: kar diya| ho gaya)?|'
                  r'dobara (?:karo|kar do)|phir (?:karo|kar do)|'
                  r'retry|try again|ab (?:karo|kar do)|fixed)')
        return bool(re.fullmatch(
            signal + r'(?:[, ]+(?:' + signal + r'|please))*[.!]?',
            clean.lower()))
    def retry_issue(self, corrected=''):
        """Rukay kaam dobara line ke agay lagao.

        corrected khaali ya hal wala ishara ho to saaray rukay kaam
        apni tartib mein dobara chaltay hain.  Rukay kaam ka wahi
        text dobara likha ho to sirf wohi.  Koi aur text ho to woh
        pehlay rukay kaam ki theek shuda shakal samjha jata hai.
        """
        if not self.issues:
            return None
        # Retry bhi 1 active + 20 pending ki had nahi torta: jagah
        # na ho to masla ruka rehta hai, kaam ghayab nahi hota.
        capacity = self.max_pending - len(self.pending)
        if capacity <= 0:
            return []
        clean = ' '.join(str(corrected or '').split())
        exact = any(clean.lower() == i['task'].lower()
                    for i in self.issues)
        if clean and (exact or not self.is_retry_signal(clean)):
            for i, issue in enumerate(self.issues):
                if clean.lower() == issue['task'].lower():
                    self.issues.pop(i)
                    self.pending.insert(0, issue['task'])
                    return [issue['task']]
            self.issues.pop(0)
            self.pending.insert(0, clean)
            return [clean]
        tasks = [i['task'] for i in self.issues[:capacity]]
        self.issues = self.issues[capacity:]
        self.pending[:0] = tasks
        return tasks
    def resume_after_issue(self):
        # Legacy: pehla ruka kaam chhor do (ab aam raasta nahi).
        return self.issues.pop(0) if self.issues else None
    def clear(self):
        count = (len(self.pending) + len(self.issues) +
                 (1 if self.active else 0))
        self.pending, self.active, self.issues = [], None, []
        self.done = self.total = 0
        return count
    def prompt(self):
        if not self.issues:
            return ''
        first = self.issues[0]
        extra = (' Aur %d masla wala kaam bhi ruka hai.'
                 % (len(self.issues) - 1)) if len(self.issues) > 1 else ''
        return ('Masla task %d par: %s — %s%s Baqi kaam main kar '
                'raha hoon. Masla hal kar ke "hal ho gaya" likho '
                'to yeh kaam bhi kar dunga; Esc = ruka kaam cancel.'
                % (first['number'], first['task'][:70],
                   first['problem'], extra))

def delete_memory():
    try:
        _memory_file().unlink(missing_ok=True)
        return True
    except OSError:
        return False


# --- Seekha huwa kaam (workflow): ek dafa direction, phir khud repeat ---
# User ek dafa dikhata hai (click wali jagah, likhna, Tab/Enter), AI
# steps yaad kar leta hai — sirf isi computer par, offline:
# ~/.config/sadique/ai-workflows.json.  Dobara chalane se pehle preview
# seedha chalta hai; pointer har step par nazar aata hai, Stop hai.
# Jagah screen ke hisse (fraction) mein save hoti hai taake resolution
# badalne par bhi wahi jagah mile.  Password/OTP kabhi record nahi hota.
def _workflows_file():
    from pathlib import Path
    return Path.home() / '.config/sadique/ai-workflows.json'


def load_workflows():
    import json
    try:
        data = json.loads(_workflows_file().read_text())
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _looks_like_password(text):
    """Seekha workflow asal password save na kare: label saaf ho
    tab bhi password jaisi value (bina space, lambi, mili-juli
    classes) type step mein save nahi hoti.  Naam/sheher/email
    is mein nahi aate."""
    text = str(text or '').strip()
    if len(text) < 8 or ' ' in text or '@' in text:
        return False
    classes = sum(bool(re.search(pat, text)) for pat in
                  (r'[a-z]', r'[A-Z]', r'\d', r'[^A-Za-z0-9]'))
    return classes >= 3


def save_workflow(name, steps):
    """Workflow save karo.  Steps: click{x,y,label} type{text,label}
    key{key,label} wait{seconds}.  Ghalat/khaali step reject.
    Password/OTP/PIN/CNIC wala step kabhi save nahi hota — label ya
    likhne wale text mein secret lafz ho to poora workflow reject."""
    import json, time
    name = (name or '').strip()
    if _is_secret_label(name):
        return False
    clean = []
    for step in steps or []:
        if not isinstance(step, dict):
            return False
        kind = step.get('kind')
        blob = (str(step.get('label') or '') + ' ' +
                str(step.get('text') or ''))
        if _is_secret_label(blob):
            return False
        if kind == 'type' and _looks_like_password(step.get('text')):
            return False
        if kind == 'click':
            try:
                x = max(0.0, min(1.0, float(step['x'])))
                y = max(0.0, min(1.0, float(step['y'])))
            except (KeyError, TypeError, ValueError):
                return False
            clean.append({'kind': 'click', 'x': x, 'y': y,
                          'label': str(step.get('label') or 'Click karo')[:80]})
        elif kind == 'type' and str(step.get('text') or '').strip():
            clean.append({'kind': 'type', 'text': str(step['text'])[:500],
                          'label': str(step.get('label') or 'Likhna')[:80]})
        elif kind == 'key' and step.get('key') in ('Tab', 'Return', 'Escape'):
            clean.append({'kind': 'key', 'key': step['key'],
                          'label': str(step.get('label') or step['key'])[:80]})
        elif kind == 'wait':
            try:
                seconds = max(0.2, min(10.0, float(step.get('seconds', 1))))
            except (TypeError, ValueError):
                return False
            clean.append({'kind': 'wait', 'seconds': seconds,
                          'label': 'Thora ruko'})
    if not name or not clean:
        return False
    flows = load_workflows()
    flows[name] = {'steps': clean, 'saved': int(time.time()),
                   'runs': int(flows.get(name, {}).get('runs', 0))}
    try:
        path = _workflows_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, flows)
        return True
    except OSError:
        return False


def delete_workflow(name):
    import json
    flows = load_workflows()
    if name not in flows:
        return False
    del flows[name]
    try:
        _write_json(_workflows_file(), flows)
        return True
    except OSError:
        return False


def workflow_steps_text(name):
    flow = load_workflows().get(name) or {}
    lines = []
    for i, step in enumerate(flow.get('steps', []), 1):
        if step['kind'] == 'type':
            lines.append('%d. %s: "%s"' % (i, step['label'], step['text']))
        else:
            lines.append('%d. %s' % (i, step['label']))
    return lines


def note_workflow_run(name):
    import json
    flows = load_workflows()
    if name in flows:
        flows[name]['runs'] = int(flows[name].get('runs', 0)) + 1
        try:
            _write_json(_workflows_file(), flows)
        except OSError:
            pass


def find_workflow(text):
    """Chat se seekha kaam pehchano: naam ke lafz command mein hon."""
    low = (text or '').lower()
    for name in load_workflows():
        words = [w for w in name.lower().split() if len(w) > 2]
        if words and all(w in low for w in words):
            return name
    return None


# --- Form yaad: sirf labels + jagah, details save nahi hotin ---
# Skydive jesa tareeqa: user ek dafa form ki har field dikha kar sirf
# uska label batata hai, AI label + jagah yaad kar leta hai.  Bharte
# waqt user jo info deta hai wahi labels se match karke bhari jati
# hai.  Field ki jagah badal jaye to sirf usi field ki nayi jagah
# dikha do, baqi labels yaad rehte hain.  Submit site ke apne button
# par hota hai, command milte hi foran — alag confirm nahi.
# Password/OTP/PIN wali field kabhi save nahi hoti.
_SECRET_FIELD = _TASK_SECRET


def save_form(name, fields, submit=None):
    """Form save karo.  fields: [{label, x, y}] — sirf label aur
    jagah, value kabhi save nahi hoti.  submit: {x, y, label} ya None."""
    import json, time
    name = (name or '').strip()
    clean = []
    if _is_secret_label(name):
        return False
    for field in fields or []:
        if not isinstance(field, dict):
            return False
        label = str(field.get('label') or '').strip()[:60]
        if not label:
            continue
        if _is_secret_label(label):
            return False
        try:
            x = max(0.0, min(1.0, float(field['x'])))
            y = max(0.0, min(1.0, float(field['y'])))
        except (KeyError, TypeError, ValueError):
            return False
        clean.append({'label': label, 'x': x, 'y': y})
    if not name or not clean:
        return False
    clean_submit = None
    if submit:
        try:
            clean_submit = {'x': max(0.0, min(1.0, float(submit['x']))),
                            'y': max(0.0, min(1.0, float(submit['y']))),
                            'label': str(submit.get('label') or 'Submit')[:60]}
        except (KeyError, TypeError, ValueError, AttributeError):
            return False
    flows = load_workflows()
    steps = [{'kind': 'click', 'x': f['x'], 'y': f['y'],
              'label': f['label'] + ' wali jagah'} for f in clean]
    flows[name] = {'kind': 'form', 'fields': clean, 'submit': clean_submit,
                   'steps': steps, 'saved': int(time.time()),
                   'runs': int(flows.get(name, {}).get('runs', 0))}
    try:
        path = _workflows_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, flows)
        return True
    except OSError:
        return False


def update_field_place(name, label, x, y):
    """Field badal jaye / jagah hil jaye to sirf usi ki nayi jagah
    yaad karo, baqi labels waisay hi rehte hain."""
    import json
    flows = load_workflows()
    flow = flows.get(name) or {}
    for field in flow.get('fields', []):
        if field['label'].lower() == (label or '').strip().lower():
            field['x'] = max(0.0, min(1.0, float(x)))
            field['y'] = max(0.0, min(1.0, float(y)))
            try:
                _write_json(_workflows_file(), flows)
                return True
            except OSError:
                return False
    return False


# --- Skydive tareeqa: AI khud screen parh kar fields banata hai ---
# Screenshot OCR (tesseract, ISO mein shamil) se labels/placeholders
# parhe jate hain, AI fields ki list bana kar pehle user ko dikhata
# hai; user OK kare to bharta hai, phir agla form/page khud dobara
# check karta hai.  Details save nahi hotin, sirf is waqt ki info
# bhari jati hai.  Password/OTP field kabhi nahi bhari jati.
_PLACEHOLDER_WORDS = ('likhein', 'likhen', 'likho', 'enter', 'type',
                      'yahan', 'here')
_KNOWN_LABELS = {
    'naam': 'Naam', 'name': 'Name', 'sheher': 'Sheher', 'city': 'City',
    'mobile': 'Mobile', 'phone': 'Phone', 'cell': 'Cell', 'email': 'Email',
    'address': 'Address', 'pata': 'Pata', 'age': 'Age', 'umar': 'Umar',
    'father': 'Father', 'walid': 'Walid', 'cnic': 'CNIC',
    'username': 'Username', 'school': 'School', 'class': 'Class',
    'district': 'District', 'zila': 'Zila', 'country': 'Country',
    'mulk': 'Mulk', 'gender': 'Gender', 'date': 'Date', 'tarikh': 'Tarikh',
}
_SUBMIT_WORDS = ('submit', 'bhejo', 'bhejein', 'send', 'next', 'aage',
                 'continue', 'save', 'apply', 'register', 'done')


def _ocr_words(image_path):
    import csv, io, shutil, subprocess
    if not shutil.which('tesseract'):
        return []
    try:
        out = subprocess.run(
            ['tesseract', image_path, 'stdout', '--psm', '11', 'tsv'],
            capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return []
    words = []
    for row in csv.DictReader(io.StringIO(out), delimiter='\t',
                              quoting=csv.QUOTE_NONE):
        try:
            text = (row.get('text') or '').strip()
            conf = float(row.get('conf') or -1)
            if not text or conf < 35:
                continue
            words.append({'text': text, 'x': int(row['left']),
                          'y': int(row['top']), 'w': int(row['width']),
                          'h': int(row['height']), 'conf': conf})
        except Exception:
            continue
    return words


def _clean_word(text):
    return re.sub(r'[^A-Za-zÀ-ÿ]', '', text or '').lower()


def detect_form(image_path, width, height):
    """Screen ki tasveer se form ke fields khud banao.
    Returns {'fields': [{label,x,y}], 'submit': {x,y,label}|None,
             'skipped_secret': int}  x/y screen ke hisse (0-1) mein."""
    if not width or not height:
        return {'fields': [], 'submit': None, 'skipped_secret': 0}
    words = _ocr_words(image_path)
    fields, seen = [], set()
    skipped = 0

    def add(label, cx, cy):
        nonlocal skipped
        label = (label or '').strip(' :.-')[:40]
        if len(label) < 3:
            return
        if any(abs(f['y'] * height - cy) < 34 for f in fields):
            return
        if _is_secret_label(label):
            skipped += 1
            return
        key = (label.lower(), round(cy / 40))
        if key in seen:
            return
        seen.add(key)
        fields.append({'label': label,
                       'x': max(0.0, min(1.0, cx / width)),
                       'y': max(0.0, min(1.0, cy / height))})

    # 1) Placeholder wali fields: "Naam likhein" / "Enter email"
    for i, word in enumerate(words):
        clean = _clean_word(word['text'])
        if clean not in _PLACEHOLDER_WORDS:
            continue
        label = ''
        # Upar wala label (form mein label field ke upar hota hai)
        above = [w for w in words
                 if 0 < word['y'] - w['y'] < 80
                 and abs(w['x'] - (word['x'] - 60)) < 140
                 and _clean_word(w['text']) not in _PLACEHOLDER_WORDS]
        if above:
            label = max(above, key=lambda w: w['y'])['text']
        if not label and i > 0 and abs(words[i - 1]['y'] - word['y']) < 14:
            label = words[i - 1]['text']
        if _clean_word(label) in _KNOWN_LABELS:
            label = _KNOWN_LABELS[_clean_word(label)]
        # Click jagah: placeholder se thora right, field ke andar
        add(label, word['x'] + 130, word['y'] + word['h'] // 2)

    # 2) Mashhoor labels jin ke neeche field hai (placeholder na ho)
    for word in words:
        clean = _clean_word(word['text'])
        if clean not in _KNOWN_LABELS:
            continue
        label = _KNOWN_LABELS[clean]
        if any(f['label'].lower() == label.lower()
               and abs(f['y'] * height - word['y']) < 90 for f in fields):
            continue
        # Label ke neeche khaali jagah = field; right par bhi ho sakti hai
        add(label, word['x'] + 150, word['y'] + word['h'] + 34)

    fields.sort(key=lambda f: f['y'])

    # Submit: lafz mile to wahi, warna fields ke neeche roshan button
    submit = None
    for word in words:
        if _clean_word(word['text']) in _SUBMIT_WORDS:
            submit = {'x': (word['x'] + word['w'] // 2) / width,
                      'y': (word['y'] + word['h'] // 2) / height,
                      'label': word['text']}
            break
    if submit is None and fields:
        submit = _bright_button(image_path, width, height,
                                max(f['y'] for f in fields) * height,
                                sum(f['x'] for f in fields) / len(fields)
                                * width)
    return {'fields': fields, 'submit': submit,
            'skipped_secret': skipped}


def _bright_button(image_path, width, height, below_y, near_x=0):
    """Fields ke neeche roshan rang wala button dhoondo (Submit)."""
    try:
        from PIL import Image
        with Image.open(image_path) as opened:
            im = opened.convert('RGB')
    except Exception:
        return None
    step = 4
    small = im.resize((width // step, height // step))
    px = small.load()
    # Pehla mazboot button hi Submit hai — neeche wallpaper ki roshan
    # streak baad mein aati hai, woh nahi leni.
    rows = []
    for yy in range(int(below_y / step) + 4,
                    min(small.height - 6, int((below_y + 280) / step))):
        run_start = None
        for xx in range(small.width):
            r, g, b = px[xx, yy]
            bright = max(r, g, b) > 150 and (max(r, g, b) - min(r, g, b)) > 90
            if bright and run_start is None:
                run_start = xx
            if (not bright or xx == small.width - 1) and run_start is not None:
                length = (xx - run_start) * step
                centre = (run_start + xx) // 2 * step
                if 110 < length < 520 and (not near_x
                                           or abs(centre - near_x) < 380):
                    rows.append((yy * step, centre))
                run_start = None
    if len(rows) < 3:
        return None
    first_y = rows[0][0]
    group = [r for r in rows if r[0] - first_y < 90]
    return {'x': group[len(group) // 2][1] / width,
            'y': (group[0][0] + group[-1][0]) / 2 / height,
            'label': 'Submit'}

_LABEL_ALIASES = {
    'name': ('name', 'naam'), 'naam': ('naam', 'name'),
    'cell': ('cell', 'mobile', 'phone', 'number'),
    'mobile': ('mobile', 'cell', 'phone', 'number'),
    'phone': ('phone', 'cell', 'mobile', 'number'),
    'city': ('city', 'sheher'), 'sheher': ('sheher', 'city'),
    'email': ('email', 'e-mail'), 'address': ('address', 'pata'),
    'pata': ('pata', 'address'),
}


def _label_words(label):
    return _LABEL_ALIASES.get((label or '').strip().lower(),
                              ((label or '').strip().lower(),))


def _clean_fill_value(value):
    value = re.sub(r'(\s+(aur|and))?\s+(submit(\s+kar(\s+do)?)?|'
                   r'form\s+bharo|bharo|fill|karo)\s*$', '',
                   (value or '').strip(' ,;'), flags=re.I)
    return value.strip()[:500]


def parse_fill_info(text, labels):
    """Label wali info match karo, natural boli bhi:
    "name mein ali likho, cell mein 493939 likho aur submit kar do"
    aur "Naam: Sadique, Sheher: Okara" dono chalte hain."""
    info = {}
    raw = text or ''
    for label in labels:
        if _is_secret_label(label):
            continue
        for word in _label_words(label):
            patterns = (
                re.escape(word) + r'\s*(?:mein|me|main|par)\s+'
                r'(.+?)\s+(?:likho|likh\s*do|bharo|daalo|dalo)'
                r'(?=\s*(?:,|;|aur\b|and\b|submit\b|$|[A-Za-z]+\s+(?:mein|me|main|par)\b))',
                re.escape(word) + r'\s*[:=]\s*([^,;\n]+)')
            for pattern in patterns:
                m = re.search(pattern, raw, re.I)
                if m:
                    value = _clean_fill_value(m.group(1))
                    if value:
                        info[label] = value
                    break
            if label in info:
                break
    return info


def parse_teach_instruction(text):
    """Pehli dafa boli hui hidayat se labels ki tartib samjho.
    Values wapas milti hain sirf is run ke liye, save nahi hotin."""
    raw = text or ''
    found = []
    # "name mein ali likho" / "cell mein 493939 likho"
    for m in re.finditer(
            r'\b([A-Za-z][A-Za-z ]{0,24}?)\s+(?:mein|me|main|par)\s+'
            r'(.+?)\s+(?:likho|likh\s*do|bharo|daalo|dalo)'
            r'(?=\s*(?:,|;|aur\b|and\b|submit\b|$|[A-Za-z]+\s+(?:mein|me|main|par)\b))', raw, re.I):
        label = m.group(1).strip(' ,;').split()[-1].title()
        value = _clean_fill_value(m.group(2))
        if not _is_secret_label(m.group(1)) and value:
            found.append((m.start(), label, value))
    if not found:
        for m in re.finditer(r'\b([A-Za-z][A-Za-z ]{0,24}?)\s*[:=]\s*'
                             r'([^,;\n]+)', raw):
            label = m.group(1).strip(' ,;').split()[-1].title()
            value = _clean_fill_value(m.group(2))
            if not _is_secret_label(m.group(1)) and value:
                found.append((m.start(), label, value))
    labels, values = [], {}
    for _, label, value in sorted(found):
        if label not in labels:
            labels.append(label)
            values[label] = value
    submit = bool(re.search(r'\bsubmit\b', raw, re.I))
    return {'labels': labels, 'values': values, 'submit': submit}


def parse_values_only(text, labels):
    """Agli dafa sirf values: "Sadique 60606" ya "Ali Raza, 493939".
    Tartib wahi jo pehli dafa sikhayi gayi thi."""
    raw = re.sub(r'\s+(submit(\s+kar(\s+do)?)?|form\s+bharo|bharo|'
                 r'fill|karo)\s*$', '', (text or '').strip(), flags=re.I)
    if not raw or not labels:
        return {}
    parts = [p.strip() for p in re.split(r'[,;\n]+', raw) if p.strip()]
    if len(parts) == 1:
        tokens = parts[0].split()
        if len(tokens) < len(labels):
            return {}
        if len(tokens) == len(labels):
            parts = tokens
        elif len(labels) == 2 and re.fullmatch(r'[+\d][\d\- ]*',
                                               tokens[-1]):
            parts = [' '.join(tokens[:-1]), tokens[-1]]
        else:
            # Aakhri fields ko ek ek lafz, pehle ko baqi saara naam/text.
            cut = len(tokens) - len(labels) + 1
            parts = [' '.join(tokens[:cut])] + tokens[cut:]
    if len(parts) != len(labels):
        return {}
    return {label: _clean_fill_value(value)
            for label, value in zip(labels, parts)
            if _clean_fill_value(value)}


def remember_form_pattern(labels, submit=False):
    """Sirf labels ki tartib + submit ki hidayat yaad karo.
    Ali/493939 jaisi values kabhi save nahi hotin."""
    import json, time
    clean = [str(l).strip()[:60] for l in labels or []
             if str(l).strip() and not _is_secret_label(l)]
    if not clean:
        return False
    mem = load_memory()
    mem['form_pattern'] = {'labels': clean, 'submit': bool(submit),
                           'last': int(time.time())}
    try:
        path = _memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, mem)
        return True
    except OSError:
        return False


def load_form_pattern():
    pattern = load_memory().get('form_pattern') or {}
    labels = [str(l) for l in pattern.get('labels', []) if str(l).strip()]
    return {'labels': labels, 'submit': bool(pattern.get('submit'))} \
        if labels else None


def _mouse_pos():
    import subprocess
    try:
        out = subprocess.run(['xdotool', 'getmouselocation'],
                             capture_output=True, text=True,
                             timeout=5).stdout
        parts = dict(kv.split(':') for kv in out.split() if ':' in kv)
        return int(parts['x']), int(parts['y'])
    except Exception:
        return None


def click_at(x_frac, y_frac, width, height):
    """AI cursor click kare, user ka mouse wapas wahin — dual cursor."""
    import shutil, subprocess, time
    if not shutil.which('xdotool'):
        return False
    home = _mouse_pos()
    try:
        subprocess.run(['xdotool', 'mousemove', str(int(x_frac * width)),
                        str(int(y_frac * height))],
                       capture_output=True, timeout=5)
        time.sleep(0.25)
        subprocess.run(['xdotool', 'click', '1'],
                       capture_output=True, timeout=5)
        if home:
            subprocess.run(['xdotool', 'mousemove', str(home[0]),
                            str(home[1])], capture_output=True, timeout=5)
        return True
    except Exception:
        return False


def fill_field(field, value, width, height):
    """Field par click, purani value saaf (Ctrl+A), phir user ki di
    hui info likho.  Value kahin save nahi hoti.
    Secret field (password/passcode/OTP/2FA/verification code...)
    yahan andar bhi band hai: caller bhool jaye tab bhi AI secret
    kabhi nahi bharta."""
    import shutil, subprocess, time
    if _is_secret_label(field.get('label', '')):
        return False
    if not click_at(field['x'], field['y'], width, height):
        return False
    try:
        time.sleep(0.3)
        subprocess.run(['xdotool', 'key', 'ctrl+a'],
                       capture_output=True, timeout=5)
        # Value argv mein nahi: woh ps//proc mein sab ko nazar aati
        # hai.  xdotool --file - stdin se parhta hai.
        subprocess.run(['xdotool', 'type', '--delay', '18', '--file', '-'],
                       input=value, capture_output=True, text=True,
                       timeout=30)
        return True
    except Exception:
        return False


def run_workflow_step(step, width, height):
    """Ek step asal mein chalao (xdotool).  Pointer overlay ai.py
    dikhata hai; yahan sirf asal click/type/key hota hai."""
    import shutil, subprocess, time
    if step['kind'] == 'wait':
        time.sleep(step['seconds'])
        return True
    if not shutil.which('xdotool'):
        return False
    try:
        if step['kind'] == 'click':
            x, y = int(step['x'] * width), int(step['y'] * height)
            subprocess.run(['xdotool', 'mousemove', str(x), str(y)],
                           capture_output=True, timeout=5)
            time.sleep(0.25)
            subprocess.run(['xdotool', 'click', '1'],
                           capture_output=True, timeout=5)
        elif step['kind'] == 'type':
            subprocess.run(['xdotool', 'type', '--delay', '18',
                            '--file', '-'],
                           input=step['text'], capture_output=True,
                           text=True, timeout=30)
        elif step['kind'] == 'key':
            subprocess.run(['xdotool', 'key', step['key']],
                           capture_output=True, timeout=5)
        return True
    except Exception:
        return False


# --- AI chat + system read/write/change ---
# Model ISO mein shamil NAHI hai.  Sirf user ke Download dabane par
# official Qwen GGUF aata hai; engine (llama.cpp) chota hai, ISO mein hai.
MODEL_NAME = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
# Revision pin hai (main badal sakta hai) aur asal download par
# SHA-256 + exact size lazmi check hota hai — sirf GGUF magic
# aur size par bharosa nahi.
MODEL_URL = ('https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/'
             'resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/'
             + MODEL_NAME)
MODEL_SHA256 = ('6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee'
                '38970e434e9407e')
MODEL_BYTES = 1117320736
MODEL_SIZE = '~1.12 GB'


def model_path():
    from pathlib import Path
    return Path.home() / '.local/share/sadique/models' / MODEL_NAME


MODEL_MIN_BYTES = 900_000_000


def _model_marker():
    return model_path().with_suffix('.verified')


def _write_model_marker(size, sha256):
    try:
        _model_marker().write_text(
            '%d %s\n' % (size, str(sha256).lower()), encoding='utf-8')
    except OSError:
        pass


def model_ready(min_bytes=MODEL_MIN_BYTES):
    """Model tayyar tab hi jab exact size + GGUF magic + hash
    marker teeno milen.  Sirf bari file hona kaafi nahi: adhoori/
    badli hui file engine ko de kar crash nahi karwana.
    Marker na ho (purana download) to aik dafa hash verify kar ke
    marker likh do; phir har check tez hai.  min_bytes badla ho
    to yeh test stub hai, wahan magic + size hi check hai."""
    path = model_path()
    try:
        if not path.is_file():
            return False
        size = path.stat().st_size
        with open(path, 'rb') as fh:
            magic = fh.read(4)
        if magic != b'GGUF':
            return False
        if min_bytes != MODEL_MIN_BYTES:
            return size > min_bytes
        if size != MODEL_BYTES:
            return False
        try:
            marker = _model_marker().read_text(
                encoding='utf-8').split()
        except OSError:
            marker = []
        if marker == [str(MODEL_BYTES), MODEL_SHA256]:
            return True
        import hashlib
        digest = hashlib.sha256()
        with open(path, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != MODEL_SHA256:
            return False
        _write_model_marker(size, MODEL_SHA256)
        return True
    except OSError:
        return False


def engine_path():
    import shutil
    for name in ('llama-cli', 'llama'):
        found = shutil.which(name)
        if found:
            return found
    return None


def download_model(progress=None, url=None, min_bytes=MODEL_MIN_BYTES,
                   sha256=None, max_bytes=None):
    """User ke dabane par hi download — khud kabhi nahi chalta.
    .part file mein aata hai; GGUF magic, size, Content-Length se
    poora hona aur (diya gaya ho to) SHA-256 check pass ho tab hi
    asal naam milta hai.  Adhoora/ghalat download .part समेत delete
    ho jata hai, purana tayyar model kabhi kharab nahi hota.
    url/min_bytes/sha256 sirf test ke liye hain (CI stub file use
    karta hai, asal 1.1 GB model CI mein download nahi hota)."""
    import hashlib, shutil, urllib.request
    if url is None and sha256 is None:
        sha256 = MODEL_SHA256
    path = model_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if url is None and \
            shutil.disk_usage(str(path.parent)).free < 1_400_000_000:
        raise ValueError('Disk mein jagah kam hai — model ke liye '
                         'takreeban 1.4 GB khali jagah chahiye')
    part = path.with_suffix('.part')
    req = urllib.request.Request(url or MODEL_URL,
                                 headers={'User-Agent': 'SadiqueOS'})
    done = 0
    digest = hashlib.sha256()
    # Size cap: asal model exact MODEL_BYTES hai; is se bara
    # download beech mein hi rok do, disk bharne ka intezaar nahi.
    cap = max_bytes if max_bytes is not None else MODEL_BYTES
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(part, 'wb') as out:
            total = int(resp.headers.get('Content-Length') or 0)
            if total > cap:
                raise ValueError(
                    'Model download hadd se bara hai (%d bytes) — '
                    'rok diya, kuch save nahi huwa' % total)
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                if done + len(chunk) > cap:
                    raise ValueError(
                        'Model download hadd se bara ho gaya — '
                        'beech mein rok diya, kuch save nahi huwa')
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        if total and done != total:
            raise ValueError('Download adhoora hai (%d/%d bytes) — '
                             'dobara try karo' % (done, total))
        with open(part, 'rb') as fh:
            magic = fh.read(4)
        if magic != b'GGUF' or done <= min_bytes:
            raise ValueError('Download adhoora ya ghalat file aayi')
        if url is None and done != MODEL_BYTES:
            raise ValueError('Model ka size match nahi huwa — '
                             'file delete kar di, dobara download karo')
        if sha256 and digest.hexdigest().lower() != sha256.lower():
            raise ValueError('Model file ka hash match nahi huwa — '
                             'file delete kar di, dobara download karo')
    except Exception:
        part.unlink(missing_ok=True)
        raise
    part.replace(path)
    _write_model_marker(done, digest.hexdigest())
    return path


def delete_model():
    path = model_path()
    path.unlink(missing_ok=True)
    path.with_suffix('.part').unlink(missing_ok=True)
    _model_marker().unlink(missing_ok=True)
    return True


def system_snapshot():
    import os, platform, shutil, time
    from pathlib import Path
    mem = {}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            key, _, rest = line.partition(':')
            mem[key] = int(rest.split()[0]) * 1024
    except Exception:
        pass
    total = mem.get('MemTotal', 0)
    avail = mem.get('MemAvailable', 0)
    disk = shutil.disk_usage(str(Path.home()))
    try:
        up = int(float(Path('/proc/uptime').read_text().split()[0]))
    except Exception:
        up = 0
    lines = [
        'System: SadiqueOS · kernel ' + platform.release(),
        'CPU: %d cores · load %.2f' % (os.cpu_count() or 1, os.getloadavg()[0]),
    ]
    if total:
        lines.append('RAM: %.1f GB total · %.1f GB khaali' %
                     (total / 1e9, avail / 1e9))
    lines.append('Disk (home): %.1f GB total · %.1f GB khaali' %
                 (disk.total / 1e9, disk.free / 1e9))
    lines.append('Uptime: %d ghante %d minute' % (up // 3600, up % 3600 // 60))
    return '\n'.join(lines)


_SECRET_HINTS = ('.ssh', '.gnupg', 'password', 'passwd', 'secret', 'token',
                 'credential', '.env', 'id_rsa', 'id_ed25519', '.key', '.pem')


def _safe_home_path(path):
    from pathlib import Path
    try:
        resolved = Path(path).expanduser().resolve()
        home = Path.home().resolve()
        if home not in resolved.parents and resolved != home:
            return None
        rel = resolved.relative_to(home)
        if any(part.startswith('.') for part in rel.parts):
            return None
        if any(hint in str(rel).lower() for hint in _SECRET_HINTS):
            return None
        return resolved
    except Exception:
        return None


def search_files(query, limit=12, max_dirs=20000):
    from pathlib import Path
    query = (query or '').strip().lower()
    if not query:
        return []
    out = []
    visited = 0
    for root, dirs, files in __import__('os').walk(Path.home()):
        visited += 1
        if visited > max_dirs:
            break  # bohat bara home: UI hamesha ke liye na atke
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for name in files:
            if query in name.lower() and not any(
                    h in name.lower() for h in _SECRET_HINTS):
                out.append(str(Path(root) / name))
                if len(out) >= limit:
                    return out
    return out


def read_text_file(path, limit=6000):
    safe = _safe_home_path(path)
    if safe is None or not safe.is_file():
        return 'Yeh file parhna allowed nahi ya file mili nahi.'
    try:
        return safe.read_text(errors='replace')[:limit]
    except OSError as exc:
        return 'File parhi nahi gayi: %s' % exc


_THEME_WORDS = {'green': 9, 'hara': 9, 'orange': 6, 'narangi': 6,
                'violet': 2, 'purple': 3, 'pink': 4, 'gulabi': 4,
                'red': 5, 'lal': 5, 'yellow': 7, 'peela': 7,
                'teal': 10, 'blue': 1, 'neela': 1, 'cyan': 0}


def _has(low, *words):
    return any(re.search(r'\b' + re.escape(w) + r'\b', low)
               for w in words)


def _percent(low):
    m = re.search(r'(\d{1,3})\s*(?:%|percent|pratishat)?', low)
    return max(0, min(100, int(m.group(1)))) if m else None


def _direction(low):
    """+1 zyada, -1 kam, 0 koi direction nahi. Roman Urdu + English."""
    if _has(low, 'zyada', 'ziada', 'barhao', 'badhao', 'increase', 'up',
            'tez', 'ooncha', 'uncha', 'raise', 'louder', 'brighter'):
        return 1
    if _has(low, 'kam', 'ghatao', 'decrease', 'down', 'halka', 'neecha',
            'lower', 'quieter', 'dimmer', 'andhera'):
        return -1
    return 0


def _power_action(low):
    """Shutdown/restart/sleep/logout/lock — chote kaam, bina model.
    Sab foran (read): type par Enter hi command hai, bolne par
    transcript aate hi chal jata hai — alag confirm nahi, password nahi."""
    # Aam jumla power nahi chalaye: 'computer band hai', 'neend aa
    # rahi hai', 'restart nahi karna', 'shutdown ka matlab kya
    # hai', 'kal band karna hai' — yeh command nahi hain.  Asal
    # command ('computer band karo', akela 'shutdown') foran
    # chalta hai, alag confirm phir bhi nahi.
    if _command_blocked(low):
        return None
    # 'karna' akela imperative nahi hai: "restart karna" bayan/
    # mustaqbil hai, "restart karo/kar do" hi command hai.
    imperative = _has(low, 'karo', 'kar', 'dalo', 'please',
                      'now', 'abhi') or 'kar do' in low
    bare = low.strip(' .!')
    if _has(low, 'lock', 'taala', 'tala') and \
            (_has(low, 'karo', 'kar', 'do') or
             bare in ('lock', 'screen lock', 'lock screen')):
        return {'kind': 'read', 'op': 'power', 'value': 'lock',
                'title': 'Screen lock karo',
                'detail': 'Foran lock ho jayega'}
    table = (
        ('poweroff', ('shutdown', 'shut down', 'power off', 'band kar do '
                      'computer', 'computer band', 'pc band', 'system band',
                      'computer off', 'pc off', 'band karo computer')),
        ('reboot', ('restart', 'reboot', 'dobara chalao', 'phir chalao')),
        ('suspend', ('sleep par dalo', 'sleep karo', 'suspend karo',
                     'computer sleep', 'so jao', 'sleep', 'suspend')),
        ('logout', ('logout', 'log out', 'sign out', 'bahar niklo')),
    )
    for value, phrases in table:
        if any(p in low and (imperative or bare == p or
                             p in ('so jao', 'bahar niklo',
                                   'dobara chalao', 'phir chalao'))
               for p in phrases):
            titles = {'poweroff': 'Computer band karo (shutdown)',
                      'reboot': 'Computer restart karo',
                      'suspend': 'Computer sleep par dalo',
                      'logout': 'Log out karo'}
            return {'kind': 'read', 'op': 'power', 'value': value,
                    'title': titles[value],
                    'detail': 'Foran ho jayega — alag confirm nahi. '
                              'Type par Enter, bolne par bolte hi.'}
    return None


def _danger_guidance(word):
    """Khatarnak kaam AI khud nahi chalata aur password maang kar
    kuch na karna bhi band hai: bina password saaf raasta batao
    taake password dene ki aadat na pare."""
    routes = {
        'delete': 'Files app se file chuno aur Delete dabao — woh '
                  'Trash mein jayegi, wahan se wapas bhi aa sakti hai.',
        'hatao': 'Files app se file chuno aur Delete dabao — woh '
                 'Trash mein jayegi, wahan se wapas bhi aa sakti hai.',
        'mitao': 'Files app se file chuno aur Delete dabao — woh '
                 'Trash mein jayegi, wahan se wapas bhi aa sakti hai.',
        'remove': 'Files app se file chuno aur Delete dabao — woh '
                  'Trash mein jayegi, wahan se wapas bhi aa sakti hai.',
        'uninstall': 'Store app kholo, software chuno aur wahan se '
                     'uninstall karo.',
        'install': 'Store app kholo aur wahan se install karo.',
        'format': 'Installer ke Partition Manager se format karo — '
                  'wahan pehle preview aur confirm aata hai.',
        'partition': 'Installer ke Partition Manager se karo — wahan '
                     'pehle preview aur confirm aata hai.',
        'password': 'Settings > Accounts > Change password se badlo.',
        'factory reset': 'Settings > System > Recovery se karo — '
                         'pehle backup lazmi hai.',
        'update karo': 'Settings > Updates se update karo.',
        'upgrade': 'Settings > Updates se upgrade karo.',
    }
    return ('Yeh khatarnak kaam main khud nahi chalata aur is ke '
            'liye password bhi nahi mangunga. Saaf raasta: ' +
            routes.get(word, 'mutaliqa Settings/Store app se karo.'))


def parse_action(text):
    """Chat command ko action mein badlo.  kind: read (bina password),
    small (theme/appearance jaisi choti, wapas honay wali change —
    foran, alag confirm/password nahi),
    power (shutdown/restart — foran, alag confirm nahi),
    write/danger (base/bari change — approval + password lazmi).
    Yeh sab bina model ke algorithm se hai: Roman Urdu pehle,
    English bhi chalti hai."""
    raw = (text or '').strip()
    low = raw.lower()
    if not low:
        return None
    # Note ka content command nahi hai: "note banao: shaam ko
    # restart karna" sirf note hai.  Lekin compound mein danger
    # note ke peeche na chhupe: content mein alag danger command
    # ho to note wala raasta nahi, neeche danger gate lagega.
    m = re.match(r'(?:note|file)\s+(?:banao|likho|create)\s*[:\-]?\s*(.+)',
                 raw, re.I)
    if m and not _negated_or_question(
            low.split(':', 1)[0] if ':' in low else ''):
        content = m.group(1).strip()
        if not (_danger_word(content.lower()) and
                re.search(r'\b(aur|and)\b', content.lower())):
            return {'kind': 'small', 'op': 'note', 'content': content,
                    'title': 'Note file banao',
                    'detail': 'Documents/Sadique-AI-note.txt mein '
                              'likha jayega'}
    # EK gate, sab se pehle: negation/sawal/mustaqbil-bayan par koi
    # state-change nahi banta (theme/dark/transparency/adaptive/
    # media/file-search/power sab isi se guzarte hain).  Sirf saf
    # parhne walay sawal (waqt/tareekh/battery/hisaab) is ke baad
    # bhi jawab pate hain, woh kuch badalte nahi.
    blocked = _command_blocked(low)
    if not blocked:
        # Danger state-change se PEHLE: compound jumlay mein
        # "theme green karo aur files delete karo" ka delete
        # theme ke peeche nahi chhup sakta.  Aur "delete mat
        # karo" blocked hai, is liye approval bhi nahi khulta.
        danger = _danger_word(low)
        if danger:
            return {'kind': 'danger', 'op': 'danger', 'word': danger,
                    'title': 'Khatarnak kaam: ' + danger,
                    'detail': _danger_guidance(danger)}
        power = _power_action(low)
        if power:
            return power
    # Waqt / tareekh / battery — sirf parhna hai.
    if _has(low, 'waqt', 'time', 'bajay', 'baje') and \
            _has(low, 'kya', 'kitna', 'batao', 'what', 'now', 'abhi'):
        return {'kind': 'read', 'op': 'clock', 'title': 'Waqt batao',
                'detail': 'Sirf parhna hai'}
    if _has(low, 'tareekh', 'date', 'din') and \
            _has(low, 'kya', 'aaj', 'today', 'batao', 'what'):
        return {'kind': 'read', 'op': 'date', 'title': 'Tareekh batao',
                'detail': 'Sirf parhna hai'}
    if 'battery' in low:
        return {'kind': 'read', 'op': 'battery', 'title': 'Battery batao',
                'detail': 'Sirf parhna hai'}
    if blocked:
        # Sawal/negation/mustaqbil: oopar walay saf parhne walay
        # jawab ke ilawa kuch nahi chalega.
        if _has(low, 'madad', 'help', 'commands'):
            return {'kind': 'read', 'op': 'help', 'title': 'Madad',
                    'detail': 'Bina model ke kaam ki list'}
        return None
    # Volume / awaz aur brightness / roshni.
    if (_has(low, 'volume', 'awaz', 'awaaz', 'sound') or
            _has(low, 'mute', 'unmute', 'chup')) and \
            not _negated_or_question(low):
        if _has(low, 'unmute') or ('chup' in low and 'khatam' in low) or \
                (_has(low, 'awaz', 'awaaz', 'volume', 'sound') and
                 _has(low, 'on', 'chalao')):
            value = 'unmute'
        elif _has(low, 'mute', 'chup', 'band', 'off'):
            value = 'mute'
        elif _percent(low) is not None and \
                _has(low, 'karo', 'kar', 'set', 'rakho', 'par'):
            value = _percent(low)
        else:
            value = 10 * (_direction(low) or 1)
            value = ('+' if value > 0 else '-') + str(abs(value))
        return {'kind': 'read', 'op': 'volume', 'value': value,
                'title': 'Awaz (volume) %s karo' % value,
                'detail': 'Chota kaam — foran ho jayega'}
    if _has(low, 'brightness', 'roshni') and \
            not _negated_or_question(low):
        if _percent(low) is not None and \
                _has(low, 'karo', 'kar', 'set', 'rakho', 'par'):
            value = _percent(low)
        else:
            value = ('+' if (_direction(low) or 1) > 0 else '-') + '10'
        return {'kind': 'read', 'op': 'brightness', 'value': value,
                'title': 'Roshni (brightness) %s karo' % value,
                'detail': 'Chota kaam — foran ho jayega'}
    # Wi-Fi / Bluetooth on-off.
    for op, names in (('wifi', ('wifi', 'wi-fi')),
                      ('bluetooth', ('bluetooth',))):
        if any(n in low for n in names) and 'settings' not in low and \
                _has(low, 'on', 'off', 'chalao', 'band') and \
                not _negated_or_question(low):
            on = not _has(low, 'off', 'band')
            return {'kind': 'read', 'op': op, 'value': on,
                    'title': '%s %s karo' % (op.title(),
                                             'ON' if on else 'OFF'),
                    'detail': 'Chota kaam — foran ho jayega'}
    if (_has(low, 'screenshot', 'screen shot') or
            ('tasveer' in low and 'screen' in low)) and \
            not _negated_or_question(low):
        return {'kind': 'read', 'op': 'screenshot',
                'title': 'Screenshot lo',
                'detail': 'Pictures folder mein save hoga'}
    # Media: gana chalao / roko / agla / pichla.
    if _has(low, 'pause', 'roko', 'rok') and \
            _has(low, 'gana', 'gaana', 'music', 'video', 'media'):
        return {'kind': 'read', 'op': 'media', 'value': 'pause',
                'title': 'Media roko', 'detail': 'Chota kaam'}
    if _has(low, 'agla', 'next') and \
            _has(low, 'gana', 'gaana', 'music', 'song', 'track'):
        return {'kind': 'read', 'op': 'media', 'value': 'next',
                'title': 'Agla gana', 'detail': 'Chota kaam'}
    if _has(low, 'pichla', 'previous') and \
            _has(low, 'gana', 'gaana', 'music', 'song', 'track'):
        return {'kind': 'read', 'op': 'media', 'value': 'previous',
                'title': 'Pichla gana', 'detail': 'Chota kaam'}
    # Calculator: "25 * 4 kitna" / "calculate 25*4".
    m = re.search(r'([\d][\d\s\.\+\-\*/%\(\)]*\d)', low)
    if m and _has(low, 'kitna', 'calculate', 'hisaab', 'hisab', 'jawab',
                  'equals') and any(c in m.group(1) for c in '+-*/%'):
        return {'kind': 'read', 'op': 'calc', 'query': m.group(1).strip(),
                'title': 'Hisaab: ' + m.group(1).strip(),
                'detail': 'Sirf hisaab hai'}
    # Web search: "google par mausam search karo".
    m = re.search(r'(?:google|web|internet)(?:\s+par|\s+pe)?\s+(.+?)\s+'
                  r'(?:search|dhoondo|dhundo)(?:\s+karo)?$', low)
    if not m:
        m = re.search(r'(.+?)\s+(?:google|web)\s+(?:par\s+)?'
                      r'(?:search|dhoondo)(?:\s+karo)?$', low)
    if m:
        return {'kind': 'read', 'op': 'websearch',
                'query': m.group(1).strip(),
                'title': 'Google par search: ' + m.group(1).strip(),
                'detail': 'Browser mein khulega'}
    # Website kholo: "youtube kholo", "github.com kholo".
    m = re.search(r'\b([\w\-]+\.(?:com|org|net|pk|io|ai|co))\b', low)
    sites = {'youtube': 'https://www.youtube.com',
             'google': 'https://www.google.com',
             'github': 'https://github.com',
             'facebook': 'https://www.facebook.com',
             'whatsapp': 'https://web.whatsapp.com'}
    if _has(low, *OPEN_VERBS) and not _negated_or_question(low):
        if m:
            return {'kind': 'read', 'op': 'website',
                    'query': 'https://' + m.group(1),
                    'title': m.group(1) + ' kholo',
                    'detail': 'Browser mein khulega'}
        for name, url in sites.items():
            if _has(low, name):
                return {'kind': 'read', 'op': 'website', 'query': url,
                        'title': name.title() + ' kholo',
                        'detail': 'Browser mein khulega'}
        # Settings ka page / folder / app — lambi match pehle.
        for word in sorted(SETTINGS_PAGES, key=len, reverse=True):
            if _has(low, word) and ('settings' in low or
                                    word == 'task manager'):
                return {'kind': 'read', 'op': 'settings_page',
                        'value': SETTINGS_PAGES[word],
                        'title': SETTINGS_PAGES[word] + ' settings kholo',
                        'detail': 'Safe kaam — password nahi chahiye'}
        for word in sorted(FOLDER_WORDS, key=len, reverse=True):
            if _has(low, word) and word not in ('home', 'ghar') or \
                    (word in ('home', 'ghar') and 'folder' in low):
                return {'kind': 'read', 'op': 'folder',
                        'value': FOLDER_WORDS[word],
                        'title': (word.title() or 'Home') + ' folder kholo',
                        'detail': 'Files mein khulega'}
    # App band karo: "browser band karo" (computer band oopar hai).
    if _has(low, *CLOSE_VERBS) and not _negated_or_question(low):
        for word in sorted(APP_WORDS, key=len, reverse=True):
            if _has(low, word):
                return {'kind': 'read', 'op': 'close_app',
                        'app': APP_WORDS[word],
                        'title': APP_WORDS[word] + ' band karo',
                        'detail': 'Chota kaam — foran band hoga'}
    if _has(low, 'madad', 'help', 'kya kar sakte', 'commands'):
        return {'kind': 'read', 'op': 'help', 'title': 'Madad',
                'detail': 'Bina model ke kaam ki list'}
    if any(w in low for w in ('system check', 'system info', 'ram kitni',
                              'disk kitni', 'cpu', 'memory kitni',
                              'storage kitni')):
        return {'kind': 'read', 'op': 'system', 'title': 'System parho',
                'detail': 'Sirf parhna hai — password nahi chahiye'}
    m = re.search(r'(?:file|files)\s+(?:search|dhoondo|dhundo|find)\s+(.+)', low)
    if m:
        return {'kind': 'read', 'op': 'search', 'query': m.group(1).strip(),
                'title': 'Files search: ' + m.group(1).strip(),
                'detail': 'Sirf parhna hai — password nahi chahiye'}
    m = re.search(r'(?:read|parho|kholo)\s+(?:file\s+)?([\w.\- ]+\.(?:txt|md|log|json|csv))', low)
    if m:
        return {'kind': 'read', 'op': 'readfile', 'query': m.group(1).strip(),
                'title': 'File parho: ' + m.group(1).strip(),
                'detail': 'Sirf parhna hai — password nahi chahiye'}
    if 'adaptive' in low and 'theme' in low:
        return {'kind': 'small', 'op': 'adaptive', 'value': True,
                'title': 'Adaptive AI theme coloring ON karo',
                'detail': 'Poori theme wallpaper ke rang se match hogi'}
    if _has(low, 'theme', 'rang') or (
            _has(low, 'karo', 'kar', 'lagao') and
            any(_has(low, w) for w in _THEME_WORDS)):
        for word, index in _THEME_WORDS.items():
            if _has(low, word):
                return {'kind': 'small', 'op': 'theme', 'value': index,
                        'title': 'Theme color %s karo' % word,
                        'detail': 'Poori UI ka rang badlega'}
    m = re.search(r'transparency\s*(\d{2,3})', low)
    if m:
        value = max(30, min(95, int(m.group(1))))
        return {'kind': 'small', 'op': 'glass', 'value': value,
                'title': 'Transparency %d%% karo' % value,
                'detail': 'Glass transparency badlegi'}
    if any(w in low for w in ('dark theme', 'dark mode')):
        return {'kind': 'small', 'op': 'dark', 'value': 0,
                'title': 'Dark theme lagao', 'detail': 'Theme Dark hogi'}
    if any(w in low for w in ('light theme', 'light mode')):
        return {'kind': 'small', 'op': 'dark', 'value': 1,
                'title': 'Light theme lagao', 'detail': 'Theme Light hogi'}
    for word in sorted(APP_WORDS, key=len, reverse=True):
        if _has(low, word) and _has(low, *OPEN_VERBS) and \
                not _negated_or_question(low):
            app = APP_WORDS[word]
            return {'kind': 'read', 'op': 'app', 'app': app,
                    'title': app + ' kholo',
                    'detail': 'Safe kaam — password nahi chahiye'}
    return None


def verify_password(password):
    """Account password sudo se verify karo.  Password store/log nahi
    hota, sirf stdin se sudo ko jata hai."""
    import subprocess
    if not password:
        return False
    try:
        subprocess.run(['sudo', '-k'], capture_output=True, timeout=10)
        proc = subprocess.run(['sudo', '-S', '-v'], input=password + '\n',
                              capture_output=True, text=True, timeout=20)
        return proc.returncode == 0
    except Exception:
        return False
    finally:
        # Verify ke baad sudo ki cached ijazat baqi na rahe.
        try:
            subprocess.run(['sudo', '-k'], capture_output=True, timeout=10)
        except Exception:
            pass


def ai_permission(key, default):
    """AI app ke permission toggles (appearance.json) asal mein
    enforce karo — pehle toggles sirf dikhte thay, kaam nahi karte thay."""
    import json
    from pathlib import Path
    try:
        data = json.loads((Path.home() / '.config/sadique/'
                           'appearance.json').read_text())
        return bool(data.get(key, default))
    except Exception:
        return default


def _run(cmd):
    """Chota command chalao; (theek, output). Test isay mock karte hain
    taake asal shutdown/volume test mein na chale."""
    import shutil, subprocess
    if not shutil.which(cmd[0]):
        return False, cmd[0] + ' nahi mila'
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=15)
        return proc.returncode == 0, (proc.stdout or proc.stderr or '').strip()
    except Exception as exc:
        return False, str(exc)


def _spawn(cmd):
    import shutil, subprocess
    if not shutil.which(cmd[0]):
        return False
    try:
        subprocess.Popen(cmd)
        return True
    except OSError:
        return False


HELP_TEXT = (
    'Bina model ke main yeh kaam kar sakta hoon (Roman Urdu ya English):\n'
    '• "Browser kholo" / "open Writer" / "tasveerein kholo"\n'
    '• "Downloads folder kholo" / "wifi settings kholo"\n'
    '• "YouTube kholo" / "google par mausam search karo"\n'
    '• "Awaz zyada karo" / "volume 40 karo" / "mute karo"\n'
    '• "Roshni kam karo" / "brightness 70 karo"\n'
    '• "Wi-Fi band karo" / "bluetooth on karo"\n'
    '• "Screenshot lo" / "waqt kya hai" / "battery kitni hai"\n'
    '• "25 * 4 kitna" / "system check" / "files search report"\n'
    '• "Screen lock karo" / "computer band karo" / "restart karo" '
    '(foran ho jayega, alag confirm nahi)\n'
    '• "Theme green karo" / "note banao: ..."')


def _execute_small(op, action):
    """Bina model ke chote kaam asal mein chalao.
    (ok, message) wapas: nakami status ke lafzon se guess nahi
    hoti, asal nateeja structured hai."""
    import time
    from pathlib import Path
    value = action.get('value')
    if op == 'help':
        return True, HELP_TEXT
    if op == 'clock':
        return True, 'Abhi waqt hai: ' + time.strftime('%I:%M %p')
    if op == 'date':
        return True, 'Aaj tareekh hai: ' + time.strftime('%A, %d %B %Y')
    if op == 'battery':
        for supply in sorted(Path('/sys/class/power_supply').glob('*')):
            try:
                if (supply / 'type').read_text().strip() != 'Battery':
                    continue
                cap = (supply / 'capacity').read_text().strip()
                status = (supply / 'status').read_text().strip()
                return True, 'Battery %s%% hai (%s).' % (cap, status)
            except OSError:
                continue
        return False, 'Battery nahi mili — yeh desktop ho sakta hai.'
    if op == 'calc':
        import ast, operator
        ops = {ast.Add: operator.add, ast.Sub: operator.sub,
               ast.Mult: operator.mul, ast.Div: operator.truediv,
               ast.Mod: operator.mod, ast.USub: operator.neg}
        def ev(node):
            if isinstance(node, ast.Expression):
                return ev(node.body)
            if isinstance(node, ast.Constant) and \
                    isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.operand))
            raise ValueError('bad')
        try:
            result = ev(ast.parse(action.get('query', ''), mode='eval'))
        except Exception:
            return False, 'Hisaab samajh nahi aaya.'
        if isinstance(result, float) and result.is_integer():
            result = int(result)
        return True, '%s = %s' % (action.get('query', ''), result)
    if op == 'power':
        cmds = {'lock': ['dm-tool', 'lock'],
                'poweroff': ['systemctl', 'poweroff'],
                'reboot': ['systemctl', 'reboot'],
                'suspend': ['systemctl', 'suspend'],
                'logout': ['openbox', '--exit']}
        ok, err = _run(cmds[value])
        done = {'lock': 'Screen lock kar di.',
                'poweroff': 'Computer band ho raha hai. Allah Hafiz!',
                'reboot': 'Computer restart ho raha hai.',
                'suspend': 'Computer sleep par ja raha hai.',
                'logout': 'Log out ho raha hai.'}
        return ok, done[value] if ok else 'Kaam nahi huwa: ' + err
    if op == 'volume':
        if value == 'mute':
            cmd = ['amixer', '-q', 'sset', 'Master', 'mute']
        elif value == 'unmute':
            cmd = ['amixer', '-q', 'sset', 'Master', 'unmute']
        elif isinstance(value, int):
            cmd = ['amixer', '-q', 'sset', 'Master', '%d%%' % value,
                   'unmute']
        else:
            cmd = ['amixer', '-q', 'sset', 'Master',
                   '%s%%' % value[1:] + ('+' if value[0] == '+' else '-'),
                   'unmute']
        ok, err = _run(cmd)
        if not ok:
            return False, 'Awaz nahi badli: ' + err
        ok, out = _run(['amixer', 'sget', 'Master'])
        m = re.search(r'\[(\d+)%\]', out)
        return True, 'Awaz %s kar di.' % (m.group(1) + '%' if m else value)
    if op == 'brightness':
        ok, out = _run(['xrandr', '--query'])
        m = re.search(r'^(\S+) connected', out, re.M)
        if not ok or not m:
            return False, 'Screen nahi mili — roshni nahi badli.'
        output = m.group(1)
        ok, verbose = _run(['xrandr', '--verbose'])
        cur = re.search(r'Brightness:\s*([\d.]+)', verbose)
        level = float(cur.group(1)) if cur else 1.0
        if isinstance(value, int):
            level = value / 100.0
        else:
            level += 0.1 if value[0] == '+' else -0.1
        level = max(0.2, min(1.0, level))
        ok, err = _run(['xrandr', '--output', output,
                        '--brightness', '%.2f' % level])
        return ok, ('Roshni %d%% kar di.' % round(level * 100)) if ok \
            else 'Roshni nahi badli: ' + err
    if op == 'wifi':
        ok, err = _run(['nmcli', 'radio', 'wifi',
                        'on' if value else 'off'])
        return ok, ('Wi-Fi %s kar diya.' % ('ON' if value else 'OFF')) \
            if ok else 'Wi-Fi nahi badla: ' + err
    if op == 'bluetooth':
        ok, err = _run(['rfkill', 'unblock' if value else 'block',
                        'bluetooth'])
        return ok, ('Bluetooth %s kar diya.' % ('ON' if value else 'OFF')) \
            if ok else 'Bluetooth nahi badla: ' + err
    if op == 'screenshot':
        folder = Path.home() / 'Pictures'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / time.strftime('Screenshot-%Y%m%d-%H%M%S.png')
        ok, err = _run(['gnome-screenshot', '-f', str(path)])
        return ok, ('Screenshot save ho gaya: ' + str(path)) if ok \
            else 'Screenshot nahi huwa: ' + err
    if op == 'media':
        ok, _err = _run(['playerctl', value])
        if not ok:
            key = {'pause': 'XF86AudioPlay', 'next': 'XF86AudioNext',
                   'previous': 'XF86AudioPrev'}[value]
            ok, _err = _run(['xdotool', 'key', key])
        return ok, 'Ho gaya.' if ok else 'Media control nahi chala.'
    if op == 'website':
        ok = _spawn(['sadique-browser', action.get('query', '')])
        return ok, 'Browser mein khol diya.' if ok else 'Browser nahi khula.'
    if op == 'websearch':
        from urllib.parse import quote_plus
        url = 'https://www.google.com/search?q=' + \
            quote_plus(action.get('query', ''))
        ok = _spawn(['sadique-browser', url])
        return ok, 'Google search khol di.' if ok else 'Browser nahi khula.'
    if op == 'settings_page':
        return True, 'APP:SettingsPage:' + str(value)
    if op == 'folder':
        path = Path.home() / value if value else Path.home()
        ok = _spawn(['sadique-files', str(path)])
        return ok, 'Folder khol diya.' if ok else 'Files nahi khula.'
    if op == 'close_app':
        cmd = APP_COMMANDS.get(action.get('app', ''), ('',))[0]
        # Anchored pattern: sirf wohi app band ho, koi aur process
        # jis ke command mein yeh naam aa jaye woh nahi.
        ok, err = _run(['pkill', '-f', '^' + re.escape(cmd) + r'( |$)']) \
            if cmd else (False, '')
        return ok, (action.get('app', '') + ' band kar diya.') if ok \
            else action.get('app', '') + ' chal hi nahi raha tha.'
    return False, 'Action samajh nahi aaya.'


def execute_action_result(action, password=None):
    """Structured nateeja: {'ok', 'message', 'code'}.

    Read aur small foran bina password/confirm.  Danger par
    password maang kar kuch na karna band hai: bina password
    saaf raasta (guidance) milta hai, ok=False taake queue usay
    masla samjhe aur baqi kaam chalte rahein.  Nakami kabhi
    status ke lafzon se guess nahi hoti."""
    def result(ok, message, code=''):
        return {'ok': bool(ok), 'message': message,
                'code': code or ('done' if ok else 'failed')}
    if not action:
        return result(False, 'Koi action nahi.', 'no-action')
    op = action.get('op')
    if op == 'danger' or action.get('kind') == 'danger':
        return result(False, _danger_guidance(action.get('word', '')),
                      'guidance')
    if op in ('app', 'settings_page', 'folder', 'website', 'websearch',
              'close_app') and not ai_permission('ai_apps', True):
        return result(False, 'Apps chalana AI permissions mein OFF '
                      'hai — AI app se ON karo.', 'permission')
    if op in ('search', 'readfile', 'note', 'screenshot') and \
            not ai_permission('ai_files', True):
        return result(False, 'Files parhna AI permissions mein OFF '
                      'hai — AI app se ON karo.', 'permission')
    if op in ('theme', 'adaptive', 'glass', 'dark') and \
            not ai_permission('ai_settings', False):
        return result(False, 'Settings badalna AI permissions mein '
                      'OFF hai — AI app se ON karo, phir dobara '
                      'bolo — foran apply hoga.', 'permission')
    if op == 'system':
        return result(True, system_snapshot())
    if op == 'search':
        found = search_files(action.get('query', ''))
        return result(bool(found),
                      ('Files mili:\n' + '\n'.join(found)) if found
                      else 'Koi file nahi mili.',
                      'done' if found else 'not-found')
    if op == 'readfile':
        found = search_files(action.get('query', ''), limit=1)
        if not found:
            return result(False, 'File nahi mili.', 'not-found')
        text = read_text_file(found[0])
        ok = not text.startswith('Yeh file parhna allowed nahi')
        return result(ok, text, 'done' if ok else 'not-allowed')
    if op == 'app':
        return result(True, 'APP:' + action.get('app', ''))
    if op in ('power', 'volume', 'brightness', 'wifi', 'bluetooth',
              'screenshot', 'media', 'clock', 'date', 'battery', 'calc',
              'website', 'websearch', 'settings_page', 'folder',
              'close_app', 'help'):
        ok, message = _execute_small(op, action)
        return result(ok, message)
    if op == 'note':
        from pathlib import Path
        folder = Path.home() / 'Documents'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'Sadique-AI-note.txt'
        if path.exists():
            path.with_suffix('.txt.bak').write_bytes(path.read_bytes())
        path.write_text(action.get('content', '') + '\n')
        return result(True, 'Note likh diya: ' + str(path))
    if op in ('theme', 'adaptive', 'glass', 'dark'):
        import midnight as ui
        if op == 'theme':
            ui.options['theme_color'] = action['value']
            ui.options['adaptive_theme'] = False
            ui.options['adaptive_accent'] = False
            ui.change('accent', action['value'])
            return result(True, 'Theme color badal diya.')
        if op == 'adaptive':
            ui.options['adaptive_accent'] = False
            ui.change('adaptive_theme', True)
            return result(True, 'Adaptive AI theme coloring ON kar di.')
        if op == 'glass':
            ui.change('glass', action['value'])
            return result(True, 'Transparency %d%% kar di.'
                          % action['value'])
        ui.change('theme', action['value'])
        return result(True, 'Theme badal di.')
    return result(False, 'Action samajh nahi aaya.', 'unknown')


def execute_action(action, password=None):
    """Sirf message chahiye to yeh; asal nateeja structured hai."""
    return execute_action_result(action, password)['message']


def chat_reply_result(text, history=None):
    """Structured chat nateeja {'ok','message','code'}: queue
    nakami isi se pehchanti hai, status lafzon se guess nahi."""
    action = parse_action(text)
    if action and action['kind'] in ('read', 'small', 'danger'):
        return execute_action_result(action)
    low0 = (text or '').lower()
    if _has(low0, 'salam', 'assalam', 'hello', 'hi', 'hey') or \
            any(w in low0 for w in ('model', 'download', 'chat')):
        pass  # sirf maloomat hai, neeche offline jawab milega
    elif _command_blocked(low0):
        # Negation/mustaqbil/bayan: kuch nahi kiya, aur yeh
        # nakami bhi nahi — user ne kaha hi tha mat karo / baad mein.
        return {'ok': True, 'code': 'not-a-command',
                'message': 'Theek hai, kuch nahi kiya — yeh abhi '
                           'wala command nahi laga. Jab karna ho '
                           'to saaf bolo, masalan "restart karo".'}
    engine = engine_path()
    if model_ready() and engine:
        import subprocess
        prompt = ('<|im_start|>system\nTum SadiqueOS ke local AI ho. '
                  'Roman Urdu mein mukhtasar jawab do. System change ka '
                  'waada mat karo; khatarnak kaam AI khud nahi chalata, saaf raasta batata hai.'
                  '<|im_end|>\n<|im_start|>user\n' + (text or '') +
                  '<|im_end|>\n<|im_start|>assistant\n')
        cmd = [engine]
        if engine.endswith('llama'):
            cmd.append('cli')
        cmd += ['-m', str(model_path()), '-c', '4096', '-n', '256',
                '--temp', '0.7', '-p', prompt]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL, timeout=180)
            out = (proc.stdout or '').strip()
            if '<|im_end|>' in out:
                out = out.split('<|im_end|>')[0]
            out = out[-3000:]
            return {'ok': bool(out),
                    'code': 'done' if out else 'model-empty',
                    'message': out or 'Model ne jawab nahi diya.'}
        except Exception as exc:
            return {'ok': False, 'code': 'model-error',
                    'message': 'Model chala nahi: %s' % exc}
    low = (text or '').lower()
    if _has(low, 'salam', 'assalam', 'hello', 'hi', 'hey'):
        return {'ok': True, 'code': 'done', 'message': (
                'Walaikum assalam! Main SadiqueOS ka local AI hoon. '
                'System check, files search, theme change aur note '
                'likhne mein madad kar sakta hoon.')}
    if any(w in low for w in ('model', 'download', 'chat')):
        return {'ok': True, 'code': 'done', 'message': (
                'Poori chat ke liye chota model download karo: '
                'Qwen2.5-1.5B, %s. Model ISO mein shamil nahi hai, '
                '6 GB RAM par chalega. Neeche Download button hai.'
                % MODEL_SIZE)}
    return {'ok': False, 'code': 'unknown', 'message': (
            'Yeh baat bina model ke samajh nahi aayi. Bina model ke '
            'main kaam kar sakta hoon: "browser kholo", "awaz zyada '
            'karo", "computer band karo", "waqt kya hai" — poori list '
            'ke liye "madad" likho. Asal chat ke liye model download '
            'karo (%s, ISO mein shamil nahi).' % MODEL_SIZE)}


def chat_reply(text, history=None):
    """Model download ho to llama.cpp se asal chat; warna halka
    offline jawab + system/read madad.  Kabhi network nahi."""
    return chat_reply_result(text, history)['message']


# --- Approval ki qism: choti change preview, bari approval+password ---
def approval_requirement(action):
    """'none' = parhna/app kholna/chota kaam, bina rukawat.
    Har aam kaam 'none' hai: type par pehla Enter ya bolna hi
    command hai — theme/transparency, shutdown/restart/sleep/logout,
    submit/send, seekha kaam, sab foran, alag confirm/preview nahi.
    'approval_password' = base/bari/khatarnak change: approval card
    + account password lazmi, pill se khud kabhi nahi chalti."""
    if not action:
        return 'none'
    kind = action.get('kind')
    if kind == 'small':
        return 'none'
    if kind == 'read':
        return 'none'
    if kind == 'danger':
        # Password maang kar kuch na karna band: sirf saaf raasta.
        return 'guidance'
    return 'approval_password'


# --- Preview snapshot: Cancel par purani setting bilkul wapas ---
PREVIEW_KEYS = ('theme_color', 'accent', 'adaptive_theme',
                'adaptive_accent', 'glass', 'theme', 'custom_accent',
                'custom_theme_color')


def preview_snapshot(options):
    """Preview lagane se pehle appearance values note karo."""
    return {k: options.get(k) for k in PREVIEW_KEYS}


def preview_restore(options, snapshot):
    """Snapshot wapas options mein rakho.  Jo keys asal mein badli
    theen un ki list wapas milti hai (caller ek ui.change se poora
    options save + apply kar deta hai)."""
    changed = []
    for key, value in (snapshot or {}).items():
        if value is not None and options.get(key) != value:
            options[key] = value
            changed.append(key)
    return changed


# --- AI pill kab chhupe: maximized/fullscreen/installer/power ---
_PILL_HIDE_TITLES = ('installer', 'power', 'shutdown', 'restart',
                     'sadiqueos setup', 'install sadiqueos')


def pill_should_hide(active, pill_rect, work_active=False,
                     approval_pending=False):
    """Pill doosri app ko dhakay to chhup jaye, warna nazar aaye.
    active: {title, class, maximized, fullscreen, geometry(x,y,w,h),
             is_pill} ya None.  pill_rect: (x, y, w, h).
    Kaam chal raha ho (form bharna) ya approval pending ho to pill
    kabhi nahi chhupti — Stop hamesha haath mein rahe."""
    if work_active or approval_pending or not active:
        return False
    if active.get('is_pill'):
        return False
    if active.get('fullscreen') or active.get('maximized'):
        return True
    title = (str(active.get('title') or '') + ' ' +
             str(active.get('class') or '')).lower()
    if any(word in title for word in _PILL_HIDE_TITLES):
        return True
    geo = active.get('geometry')
    if geo and pill_rect:
        ax, ay, aw, ah = geo
        px, py, pw, ph = pill_rect
        overlap_x = min(ax + aw, px + pw) - max(ax, px)
        overlap_y = min(ay + ah, py + ph) - max(ay, py)
        # Pill ka bara hissa dhaka ho tab hi chhupo — kinara chhoona
        # (chhoti app oopar tak aana) pill gayab karne ki wajah nahi.
        if overlap_x > pw * 0.5 and overlap_y > ph * 0.5:
            return True
    return False
