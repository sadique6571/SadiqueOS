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
DANGER_WORDS = ('delete', 'hatao', 'mitao', 'remove', 'uninstall', 'install',
                'shutdown', 'band karo', 'restart', 'format', 'partition',
                'password', 'factory reset', 'update karo', 'upgrade')
APP_WORDS = {'browser': 'Browser', 'files': 'Files', 'file': 'Files',
             'writer': 'Writer', 'word': 'Writer', 'sheets': 'Sheets',
             'excel': 'Sheets', 'notes': 'Notes', 'notepad': 'Notes',
             'settings': 'Settings', 'terminal': 'Terminal',
             'store': 'Store', 'player': 'Player', 'music': 'Player'}


def plan_command(text):
    """Return steps: dicts {title, detail, danger}. Offline rule plan;
    chota model (optional download) isi plan ko behtar samjhega."""
    low = (text or '').lower().strip()
    if not low:
        return []
    steps = []
    for word, app in APP_WORDS.items():
        if word in low and any(v in low for v in
                               ('open', 'kholo', 'chalao', 'start', 'launch')):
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
    for word in DANGER_WORDS:
        if word in low:
            steps.append({'title': 'Khatarnak kaam: ' + word, 'danger': True,
                          'detail': 'Pehle approval card aayega — bina '
                                    'haan ke kuch nahi hoga'})
            break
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
        path.write_text(json.dumps(mem))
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
_TASK_SECRET = ('password', 'otp', 'pin', 'cnic', 'card', 'cvv', 'secret')

def _clean_task_text(text):
    import re
    text = ' '.join(str(text or '').split())[:160]
    low = text.lower()
    if any(w in low for w in _TASK_SECRET):
        return ''
    # Form values yaad mein na jayein: lambi digit runs (cell/CNIC
    # jaisi) aur "name mein ali likho" jaisi value hamesha chhupao,
    # sirf kaam/labels yaad rahein.
    text = re.sub(r'\d[\d\- ]{3,}\d', '•••', text)
    if any(w in low for w in ('likho', 'bharo', 'fill')):
        text = re.sub(r'(?i)\b(mein|main|:)\s+\S+', r'\1 •••', text)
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
        'count': int((old or {}).get('count', 0)) + 1,
        'last': int(time.time())})
    mem['tasks'] = tasks[:30]
    try:
        path = _memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(mem))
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
        _memory_file().write_text(json.dumps(mem))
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
# dialog OK/Cancel lazmi hai; pointer har step par nazar aata hai.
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


def save_workflow(name, steps):
    """Workflow save karo.  Steps: click{x,y,label} type{text,label}
    key{key,label} wait{seconds}.  Ghalat/khaali step reject."""
    import json, time
    name = (name or '').strip()
    clean = []
    for step in steps or []:
        kind = step.get('kind')
        if kind == 'click':
            clean.append({'kind': 'click',
                          'x': max(0.0, min(1.0, float(step['x']))),
                          'y': max(0.0, min(1.0, float(step['y']))),
                          'label': str(step.get('label') or 'Click karo')[:80]})
        elif kind == 'type' and str(step.get('text') or '').strip():
            clean.append({'kind': 'type', 'text': str(step['text'])[:500],
                          'label': str(step.get('label') or 'Likhna')[:80]})
        elif kind == 'key' and step.get('key') in ('Tab', 'Return', 'Escape'):
            clean.append({'kind': 'key', 'key': step['key'],
                          'label': str(step.get('label') or step['key'])[:80]})
        elif kind == 'wait':
            clean.append({'kind': 'wait',
                          'seconds': max(0.2, min(10.0,
                                                  float(step.get('seconds', 1)))),
                          'label': 'Thora ruko'})
    if not name or not clean:
        return False
    flows = load_workflows()
    flows[name] = {'steps': clean, 'saved': int(time.time()),
                   'runs': int(flows.get(name, {}).get('runs', 0))}
    try:
        path = _workflows_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(flows))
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
        _workflows_file().write_text(json.dumps(flows))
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
            _workflows_file().write_text(json.dumps(flows))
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
# par hota hai, hamesha pehle approval preview (OK/Cancel) ke baad.
# Password/OTP/PIN wali field kabhi save nahi hoti.
_SECRET_FIELD = ('password', 'otp', 'pin', 'cnic', 'card', 'cvv')


def save_form(name, fields, submit=None):
    """Form save karo.  fields: [{label, x, y}] — sirf label aur
    jagah, value kabhi save nahi hoti.  submit: {x, y, label} ya None."""
    import json, time
    name = (name or '').strip()
    clean = []
    for field in fields or []:
        label = str(field.get('label') or '').strip()[:60]
        if not label:
            continue
        if any(w in label.lower() for w in _SECRET_FIELD):
            return False
        clean.append({'label': label,
                      'x': max(0.0, min(1.0, float(field['x']))),
                      'y': max(0.0, min(1.0, float(field['y'])))})
    if not name or not clean:
        return False
    clean_submit = None
    if submit:
        clean_submit = {'x': max(0.0, min(1.0, float(submit['x']))),
                        'y': max(0.0, min(1.0, float(submit['y']))),
                        'label': str(submit.get('label') or 'Submit')[:60]}
    flows = load_workflows()
    steps = [{'kind': 'click', 'x': f['x'], 'y': f['y'],
              'label': f['label'] + ' wali jagah'} for f in clean]
    flows[name] = {'kind': 'form', 'fields': clean, 'submit': clean_submit,
                   'steps': steps, 'saved': int(time.time()),
                   'runs': int(flows.get(name, {}).get('runs', 0))}
    try:
        path = _workflows_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(flows))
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
                _workflows_file().write_text(json.dumps(flows))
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
        if any(w in label.lower() for w in _SECRET_FIELD):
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
        im = Image.open(image_path).convert('RGB')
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
        if label.lower() not in _SECRET_FIELD and value:
            found.append((m.start(), label, value))
    if not found:
        for m in re.finditer(r'\b([A-Za-z][A-Za-z ]{0,24}?)\s*[:=]\s*'
                             r'([^,;\n]+)', raw):
            label = m.group(1).strip(' ,;').split()[-1].title()
            value = _clean_fill_value(m.group(2))
            if label.lower() not in _SECRET_FIELD and value:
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
             if str(l).strip()
             and str(l).strip().lower() not in _SECRET_FIELD]
    if not clean:
        return False
    mem = load_memory()
    mem['form_pattern'] = {'labels': clean, 'submit': bool(submit),
                           'last': int(time.time())}
    try:
        path = _memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(mem))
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
    hui info likho.  Value kahin save nahi hoti."""
    import shutil, subprocess, time
    if not click_at(field['x'], field['y'], width, height):
        return False
    try:
        time.sleep(0.3)
        subprocess.run(['xdotool', 'key', 'ctrl+a'],
                       capture_output=True, timeout=5)
        subprocess.run(['xdotool', 'type', '--delay', '18', '--', value],
                       capture_output=True, timeout=30)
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
                            '--', step['text']],
                           capture_output=True, timeout=30)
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
MODEL_URL = ('https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/'
             'resolve/main/' + MODEL_NAME)
MODEL_SIZE = '~1.12 GB'


def model_path():
    from pathlib import Path
    return Path.home() / '.local/share/sadique/models' / MODEL_NAME


def model_ready():
    path = model_path()
    try:
        return path.is_file() and path.stat().st_size > 900_000_000
    except OSError:
        return False


def engine_path():
    import shutil
    for name in ('llama-cli', 'llama'):
        found = shutil.which(name)
        if found:
            return found
    return None


def download_model(progress=None):
    """User ke dabane par hi download.  .part file, GGUF magic aur
    size check ke baad hi asal naam milta hai."""
    import shutil, urllib.request
    path = model_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(str(path.parent)).free < 1_400_000_000:
        raise ValueError('Disk mein jagah kam hai — model ke liye '
                         'takreeban 1.4 GB khali jagah chahiye')
    part = path.with_suffix('.part')
    req = urllib.request.Request(MODEL_URL, headers={'User-Agent': 'SadiqueOS'})
    done = 0
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(part, 'wb') as out:
            total = int(resp.headers.get('Content-Length') or 0)
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except Exception:
        part.unlink(missing_ok=True)
        raise
    with open(part, 'rb') as fh:
        magic = fh.read(4)
    if magic != b'GGUF' or done < 900_000_000:
        part.unlink(missing_ok=True)
        raise ValueError('Download adhoora ya ghalat file aayi')
    part.replace(path)
    return path


def delete_model():
    model_path().unlink(missing_ok=True)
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


def search_files(query, limit=12):
    from pathlib import Path
    query = (query or '').strip().lower()
    if not query:
        return []
    out = []
    for root, dirs, files in __import__('os').walk(Path.home()):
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


def parse_action(text):
    """Chat command ko action mein badlo.  kind: read (bina password),
    small (theme/appearance jaisi choti, wapas honay wali change —
    sirf preview dialog OK/Cancel, password nahi),
    write/danger (base/bari change — approval + password lazmi)."""
    raw = (text or '').strip()
    low = raw.lower()
    if not low:
        return None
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
    if 'theme' in low or 'rang' in low:
        for word, index in _THEME_WORDS.items():
            if word in low:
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
    m = re.search(r'(?:note|file)\s+(?:banao|likho|create)\s*[:\-]?\s*(.+)', raw, re.I)
    if m and any(w in low for w in ('note', 'file')):
        content = m.group(1).strip()
        return {'kind': 'write', 'op': 'note', 'content': content,
                'title': 'Note file banao',
                'detail': 'Documents/Sadique-AI-note.txt mein likha jayega'}
    for word in DANGER_WORDS:
        if word in low:
            return {'kind': 'danger', 'op': 'danger', 'word': word,
                    'title': 'Khatarnak kaam: ' + word,
                    'detail': 'Approval + password ke baad hi hoga'}
    for word, app in APP_WORDS.items():
        if word in low and any(v in low for v in
                               ('open', 'kholo', 'chalao', 'start', 'launch')):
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


def execute_action(action, password=None):
    """Read aur small (preview OK ke baad) bina password;
    write/danger (base/bari change) sirf approval ke baad bulaya
    jata hai aur yahan password dobara verify hota hai."""
    if not action:
        return 'Koi action nahi.'
    kind = action.get('kind')
    if kind not in ('read', 'small'):
        if not verify_password(password or ''):
            return 'Password ghalat hai — kuch nahi badla.'
    op = action.get('op')
    if op == 'app' and not ai_permission('ai_apps', True):
        return 'Apps chalana AI permissions mein OFF hai — AI app se ON karo.'
    if op in ('search', 'readfile') and not ai_permission('ai_files', True):
        return 'Files parhna AI permissions mein OFF hai — AI app se ON karo.'
    if op in ('theme', 'adaptive', 'glass', 'dark') and \
            not ai_permission('ai_settings', False):
        return ('Settings badalna AI permissions mein OFF hai — '
                'AI app se ON karo, phir preview OK par apply hoga.')
    if op == 'system':
        return system_snapshot()
    if op == 'search':
        found = search_files(action.get('query', ''))
        return ('Files mili:\n' + '\n'.join(found)) if found else 'Koi file nahi mili.'
    if op == 'readfile':
        found = search_files(action.get('query', ''), limit=1)
        return read_text_file(found[0]) if found else 'File nahi mili.'
    if op == 'app':
        return 'APP:' + action.get('app', '')
    if op == 'note':
        from pathlib import Path
        folder = Path.home() / 'Documents'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'Sadique-AI-note.txt'
        if path.exists():
            path.with_suffix('.txt.bak').write_bytes(path.read_bytes())
        path.write_text(action.get('content', '') + '\n')
        return 'Note likh diya: ' + str(path)
    if op in ('theme', 'adaptive', 'glass', 'dark'):
        import midnight as ui
        if op == 'theme':
            ui.options['theme_color'] = action['value']
            ui.change('accent', action['value'])
            return 'Theme color badal diya.'
        if op == 'adaptive':
            ui.change('adaptive_theme', True)
            return 'Adaptive AI theme coloring ON kar di.'
        if op == 'glass':
            ui.change('glass', action['value'])
            return 'Transparency %d%% kar di.' % action['value']
        ui.change('theme', action['value'])
        return 'Theme badal di.'
    if op == 'danger':
        return ('Approval aur password mil gaya, lekin yeh khatarnak kaam '
                'AI khud nahi chalata — mutaliqa Settings/Store se karo.')
    return 'Action samajh nahi aaya.'


def chat_reply(text, history=None):
    """Model download ho to llama.cpp se asal chat; warna halka offline
    jawab + system/read madad.  Kabhi network nahi."""
    action = parse_action(text)
    if action and action['kind'] == 'read':
        return execute_action(action)
    if action:
        return 'ACTION'
    engine = engine_path()
    if model_ready() and engine:
        import subprocess
        prompt = ('<|im_start|>system\nTum SadiqueOS ke local AI ho. '
                  'Roman Urdu mein mukhtasar jawab do. System change ka '
                  'waada mat karo; woh approval aur password se hota hai.'
                  '<|im_end|>\n<|im_start|>user\n' + (text or '') +
                  '<|im_end|>\n<|im_start|>assistant\n')
        cmd = [engine]
        if engine.endswith('llama'):
            cmd.append('cli')
        cmd += ['-m', str(model_path()), '-c', '4096', '-n', '256',
                '--temp', '0.7', '-p', prompt]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=180)
            out = (proc.stdout or '').strip()
            if '<|im_end|>' in out:
                out = out.split('<|im_end|>')[0]
            return out[-3000:] or 'Model ne jawab nahi diya.'
        except Exception as exc:
            return 'Model chala nahi: %s' % exc
    low = (text or '').lower()
    if any(w in low for w in ('salam', 'hello', 'hi', 'hey')):
        return ('Walaikum assalam! Main SadiqueOS ka local AI hoon. '
                'System check, files search, theme change aur note '
                'likhne mein madad kar sakta hoon.')
    if any(w in low for w in ('model', 'download', 'chat')):
        return ('Poori chat ke liye chota model download karo: '
                'Qwen2.5-1.5B, %s. Model ISO mein shamil nahi hai, '
                '6 GB RAM par chalega. Neeche Download button hai.'
                % MODEL_SIZE)
    return ('Abhi halka offline mode hai — asal chat ke liye model '
            'download karo (%s, ISO mein shamil nahi). Tab tak likho: '
            '"system check", "files search report", "theme green karo" '
            'ya "note banao: ...".' % MODEL_SIZE)
