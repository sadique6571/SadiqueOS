"""AI asal kaam kare — is ke offline tests.

Model yahan download NAHI hota: chat engine stub hai aur download
logic nakli (mock) file se check hoti hai — size, GGUF magic,
adhoora download, hash mismatch, delete.  Asal ~1.1 GB model sirf
user ke app mein Download dabane par aata hai; CI mein stub hi
chalega taake AI test alag, tez aur bina ISO ke ho.

Chalao:  python3 linux/test_ai_work.py -v
"""
import hashlib, json, os, subprocess, sys, tempfile, types, unittest
import urllib.request
from pathlib import Path
from unittest import mock

# Yaad/model hamesha temp HOME mein, asal user ka data test na chhue.
os.environ['HOME'] = tempfile.mkdtemp(prefix='sadique-ai-work-')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import localai as L

HOME = Path(os.environ['HOME'])
CONFIG = HOME / '.config/sadique'


def set_permissions(**values):
    CONFIG.mkdir(parents=True, exist_ok=True)
    (CONFIG / 'appearance.json').write_text(json.dumps(values))


class FakeMidnight(types.ModuleType):
    """Theme change asal GTK ke baghair: options + change() record."""
    def __init__(self):
        super().__init__('midnight')
        self.reset()

    def reset(self):
        self.options = {'theme_color': -1, 'accent': 0,
                        'adaptive_theme': False, 'adaptive_accent': False,
                        'glass': 70, 'theme': 0, 'custom_accent': '',
                        'custom_theme_color': ''}
        self.changes = []

    def change(self, key, value):
        self.options[key] = value
        self.changes.append((key, value))


FAKE_UI = FakeMidnight()


class Base(unittest.TestCase):
    def setUp(self):
        L.delete_memory()
        L.delete_model()
        for name in ('ai-workflows.json', 'appearance.json'):
            (CONFIG / name).unlink(missing_ok=True)
        FAKE_UI.reset()
        sys.modules['midnight'] = FAKE_UI

    def memory_blob(self):
        return (CONFIG / 'ai-memory.json').read_text()

    def workflows_blob(self):
        return (CONFIG / 'ai-workflows.json').read_text()


class OpenAppWork(Base):
    def test_parse_open_apps(self):
        for text, app in (('browser kholo', 'Browser'),
                          ('writer open karo', 'Writer'),
                          ('store chalao', 'Store'),
                          ('settings kholo', 'Settings')):
            action = L.parse_action(text)
            self.assertEqual(action['op'], 'app', text)
            self.assertEqual(action['app'], app, text)
            self.assertEqual(L.approval_requirement(action), 'none')

    def test_plan_open_plus_danger(self):
        steps = L.plan_command('browser kholo aur purani files delete karo')
        self.assertTrue(any(s.get('app') == 'Browser' and not s['danger']
                            for s in steps))
        self.assertTrue(any(s['danger'] for s in steps))

    def test_chat_open_app_actually_returns_app(self):
        self.assertEqual(L.chat_reply('browser kholo'), 'APP:Browser')
        self.assertEqual(L.execute_action(L.parse_action('writer kholo')),
                         'APP:Writer')

    def test_system_read_work(self):
        out = L.execute_action(L.parse_action('system check karo'))
        self.assertIn('System:', out)
        self.assertIn('Disk', out)


class WithoutModelCommands(Base):
    """Bina model algorithm: Roman Urdu pehle, English bhi."""

    def test_open_things_roman_urdu_and_english(self):
        for text, app in (('tasveerein kholo', 'Photos'),
                          ('open photos', 'Photos'),
                          ('gana chalao', 'Player'),
                          ('terminal kholo', 'Terminal'),
                          ('dukaan kholo', 'Store')):
            action = L.parse_action(text)
            self.assertEqual((action['op'], action['app']),
                             ('app', app), text)
        self.assertEqual(L.parse_action('downloads folder kholo')['op'],
                         'folder')
        self.assertEqual(
            L.parse_action('wifi settings kholo')['value'], 'Network')
        self.assertEqual(L.parse_action('youtube kholo')['op'], 'website')
        self.assertEqual(
            L.parse_action('google par mausam search karo')['query'],
            'mausam')
        self.assertEqual(L.parse_action('browser band karo')['op'],
                         'close_app')

    def test_shutdown_restart_immediate_no_confirm_no_password(self):
        for text, value in (('computer band karo', 'poweroff'),
                            ('shutdown karo', 'poweroff'),
                            ('restart karo', 'reboot'),
                            ('sleep par dalo', 'suspend'),
                            ('log out karo', 'logout')):
            action = L.parse_action(text)
            self.assertEqual(action['kind'], 'read', text)
            self.assertEqual(action['value'], value, text)
            self.assertEqual(L.approval_requirement(action), 'none')
        calls = []
        with mock.patch.object(
                L, '_run',
                side_effect=lambda cmd: calls.append(cmd) or (True, '')):
            out = L.execute_action(L.parse_action('computer band karo'))
        self.assertEqual(calls, [['systemctl', 'poweroff']])
        self.assertIn('band ho raha', out)
        # Lock foran hai, confirm bhi nahi.
        self.assertEqual(L.parse_action('screen lock karo')['kind'],
                         'read')

    def test_every_task_direct_on_first_enter_no_confirm(self):
        here = Path(__file__).resolve().parent
        pill = (here / 'aibar.py').read_text()
        app = (here / 'ai.py').read_text()
        # Pill: pehla Enter hi command hai, doosra confirm nahi.
        self.assertNotIn("inline_approval('", pill)
        self.assertNotIn('Submit karoon?', pill)
        self.assertNotIn('Bhejoon?', pill)
        self.assertNotIn('rakhoon?', pill)
        self.assertIn("entry.connect('activate', send)", pill)
        self.assertNotIn('_approve_click', pill)
        self.assertNotIn('_approval', pill)
        # Tick/cross confirm button nahi: Enter haan, Esc cancel,
        # aur pill par sirf ek hi ✕ (band karne wala) hai.
        self.assertNotIn('approve_btn', pill)
        self.assertNotIn('reject_btn', pill)
        self.assertEqual(pill.count("glass_button('✕'"), 1)
        self.assertNotIn('Enter = haan, Esc = cancel', pill)
        # X glyph pill button ke bilkul centre mein, X aur mic baray.
        self.assertIn('child.set_xalign(0.5); child.set_yalign(0.5)', pill)
        self.assertIn('b.set_size_request(ref_px(40), ref_px(40))', pill)
        self.assertIn('close_btn.set_size_request(ref_px(44), ref_px(44))',
                      pill)
        self.assertIn('mic_btn.set_size_request(ref_px(44), ref_px(44))',
                      pill)
        self.assertIn("ui.symbol('audio-input-microphone', ref_px(24))",
                      pill)
        # AI app: preview/workflow/confirm dialog nahi, sab foran;
        # sirf password/teach entry apna Enter chalati hai.
        self.assertNotIn('def confirm(', app)
        self.assertNotIn('OK/Cancel', app)
        self.assertIn('run_workflow(name)', app)
        self.assertNotIn("action['kind'] == 'confirm'", app)
        self.assertNotIn("action['kind'] == 'confirm'", pill)
        self.assertIn("pw.connect('activate'", app)
        self.assertIn("name_entry.connect('activate'", app)
        self.assertIn("type_entry.connect('activate'", app)

    def test_small_tasks_volume_brightness_wifi(self):
        self.assertEqual(L.parse_action('awaz zyada karo')['value'], '+10')
        self.assertEqual(L.parse_action('volume kam karo')['value'], '-10')
        self.assertEqual(L.parse_action('volume 40 karo')['value'], 40)
        self.assertEqual(L.parse_action('mute karo')['value'], 'mute')
        self.assertEqual(L.parse_action('roshni kam karo')['value'], '-10')
        self.assertEqual(L.parse_action('brightness 70 karo')['value'], 70)
        self.assertFalse(L.parse_action('wifi band karo')['value'])
        self.assertTrue(L.parse_action('bluetooth on karo')['value'])
        calls = []
        with mock.patch.object(
                L, '_run',
                side_effect=lambda cmd: calls.append(cmd) or
                (True, '[55%]')):
            out = L.execute_action(L.parse_action('awaz zyada karo'))
        self.assertEqual(calls[0][:4],
                         ['amixer', '-q', 'sset', 'Master'])
        self.assertIn('55%', out)

    def test_clock_calc_help_screenshot(self):
        self.assertEqual(L.parse_action('waqt kya hai')['op'], 'clock')
        self.assertEqual(L.parse_action('what is the time')['op'], 'clock')
        self.assertEqual(L.execute_action(
            L.parse_action('25 * 4 kitna')), '25 * 4 = 100')
        self.assertIn('computer band karo',
                      L.execute_action(L.parse_action('madad')))
        self.assertEqual(L.parse_action('screenshot lo')['op'],
                         'screenshot')
        self.assertEqual(L.parse_action('battery kitni hai')['op'],
                         'battery')


class DirectSmallChange(Base):
    def test_theme_direct_no_preview_confirm(self):
        set_permissions(ai_settings=True)
        action = L.parse_action('theme green karo')
        self.assertEqual(L.approval_requirement(action), 'none')
        before = L.preview_snapshot(FAKE_UI.options)
        out = L.execute_action(action)  # foran apply, confirm/password nahi
        self.assertIn('badal diya', out)
        self.assertEqual(FAKE_UI.options['accent'], 9)
        self.assertNotEqual(before['accent'], 9)

    def test_transparency_direct_apply(self):
        set_permissions(ai_settings=True)
        action = L.parse_action('transparency 55 karo')
        self.assertEqual(action['op'], 'glass')
        before = L.preview_snapshot(FAKE_UI.options)
        L.execute_action(action)
        self.assertEqual(FAKE_UI.options['glass'], 55)
        changed = L.preview_restore(FAKE_UI.options, before)
        self.assertIn('glass', changed)
        self.assertEqual(FAKE_UI.options['glass'], 70)

    def test_dark_light_and_adaptive_are_small(self):
        for text in ('dark theme lagao', 'light mode karo',
                     'adaptive theme on karo'):
            action = L.parse_action(text)
            self.assertEqual(action['kind'], 'small', text)
            self.assertEqual(L.approval_requirement(action), 'none')

    def test_small_change_blocked_when_permission_off(self):
        set_permissions(ai_settings=False)
        out = L.execute_action(L.parse_action('theme green karo'))
        self.assertIn('OFF', out)
        self.assertEqual(FAKE_UI.changes, [])  # kuch apply nahi huwa


class ApprovalDanger(Base):
    def test_note_direct_danger_needs_password(self):
        # Danger par password mang kar kuch na karna khatam:
        # bina password saaf raasta (guidance) milta hai.
        self.assertEqual(L.approval_requirement(
            L.parse_action('note banao: kal ka kaam')), 'none')
        for text in ('purani files delete karo', 'app install karo'):
            action = L.parse_action(text)
            self.assertEqual(L.approval_requirement(action),
                             'guidance', text)
            result = L.execute_action_result(action)
            self.assertFalse(result['ok'])
            self.assertEqual(result['code'], 'guidance')
            self.assertIn('password bhi nahi mangunga',
                          result['message'])

    def test_note_written_directly_with_backup(self):
        out = L.execute_action(L.parse_action('note banao: pehla note'))
        self.assertIn('Note likh diya', out)
        L.execute_action(L.parse_action('note banao: doosra note'))
        note = HOME / 'Documents/Sadique-AI-note.txt'
        self.assertIn('doosra note', note.read_text())
        self.assertIn('pehla note',
                      note.with_suffix('.txt.bak').read_text())

    def test_danger_never_runs_even_with_password(self):
        action = L.parse_action('purani files delete karo')
        with mock.patch.object(L, 'verify_password', return_value=True):
            out = L.execute_action(action, password='theek')
        self.assertIn('khud nahi chalata', out)

    def test_verify_password_uses_sudo_stdin_only(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append((cmd, kw))
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch('subprocess.run', side_effect=fake_run):
            self.assertFalse(L.verify_password(''))
            self.assertEqual(calls, [])  # khaali password par sudo nahi
            self.assertTrue(L.verify_password('testpw'))
        self.assertEqual(calls[0][0], ['sudo', '-k'])
        self.assertEqual(calls[1][0], ['sudo', '-S', '-v'])
        self.assertEqual(calls[1][1]['input'], 'testpw\n')
        self.assertEqual(calls[2][0], ['sudo', '-k'])  # cached ijazat saaf

    def test_verify_password_wrong(self):
        bad = subprocess.CompletedProcess([], 1)
        with mock.patch('subprocess.run', return_value=bad):
            self.assertFalse(L.verify_password('ghalat'))


class Permissions(Base):
    def test_apps_off_blocks_open(self):
        set_permissions(ai_apps=False)
        out = L.execute_action(L.parse_action('browser kholo'))
        self.assertIn('OFF', out)

    def test_files_off_blocks_search_and_read(self):
        set_permissions(ai_files=False)
        self.assertIn('OFF', L.execute_action(
            L.parse_action('files search report')))
        self.assertIn('OFF', L.execute_action(
            L.parse_action('read file report.txt')))

    def test_defaults_apps_files_on_settings_off(self):
        self.assertTrue(L.ai_permission('ai_apps', True))
        self.assertTrue(L.ai_permission('ai_files', True))
        self.assertFalse(L.ai_permission('ai_settings', False))


class FormWork(Base):
    def test_teach_labels_only_values_not_saved(self):
        teach = L.parse_teach_instruction(
            'name mein ali likho cell mein 493939 likho aur submit kar do')
        self.assertEqual(teach['labels'], ['Name', 'Cell'])
        self.assertTrue(teach['submit'])
        L.remember_form_pattern(teach['labels'], submit=teach['submit'])
        L.remember_task('Form bhar kar submit karna', 'form',
                        'Labels: Name, Cell',
                        'name mein ali likho cell mein 493939 likho')
        blob = self.memory_blob()
        self.assertNotIn('ali', blob)
        self.assertNotIn('493939', blob)
        pattern = L.load_form_pattern()
        self.assertEqual(pattern['labels'], ['Name', 'Cell'])
        self.assertTrue(pattern['submit'])

    def test_repeat_with_values_only(self):
        self.assertEqual(L.parse_values_only('sadique 60606',
                                             ['Name', 'Cell']),
                         {'Name': 'sadique', 'Cell': '60606'})
        self.assertEqual(
            L.parse_fill_info('Naam: Sadique, Sheher: Okara',
                              ['Name', 'City']),
            {'Name': 'Sadique', 'City': 'Okara'})

    def test_secret_fields_never_saved(self):
        for label in ('Password', 'OTP', 'PIN', 'CNIC', 'Card number'):
            ok = L.save_form('t', [{'label': 'Name', 'x': .5, 'y': .5},
                                   {'label': label, 'x': .5, 'y': .6}])
            self.assertFalse(ok, label)

    def test_saved_form_has_labels_and_places_only(self):
        self.assertTrue(L.save_form(
            'Admission form',
            [{'label': 'Name', 'x': .4, 'y': .3},
             {'label': 'Cell', 'x': .4, 'y': .45}],
            submit={'x': .5, 'y': .8, 'label': 'Submit'}))
        blob = self.workflows_blob()
        self.assertIn('Name', blob)
        self.assertNotIn('"ali"', blob)  # value nahi, sirf labels/jagah
        # Jagah badal jaye to sirf usi field ki nayi jagah yaad ho.
        self.assertTrue(L.update_field_place('Admission form', 'Cell',
                                             .6, .5))
        flow = L.load_workflows()['Admission form']
        cell = next(f for f in flow['fields'] if f['label'] == 'Cell')
        self.assertEqual((cell['x'], cell['y']), (.6, .5))

    def test_detect_form_skips_secret_field(self):
        def word(text, x, y):
            return {'text': text, 'x': x, 'y': y, 'w': 60, 'h': 20,
                    'conf': 90}
        words = [word('Name', 100, 100), word('likhein', 170, 100),
                 word('Cell', 100, 200), word('likhein', 170, 200),
                 word('Password', 100, 300), word('likhein', 210, 300),
                 word('Submit', 100, 420)]
        with mock.patch.object(L, '_ocr_words', return_value=words):
            found = L.detect_form('/tmp/fake.png', 1000, 800)
        labels = [f['label'] for f in found['fields']]
        self.assertIn('Name', labels)
        self.assertIn('Cell', labels)
        self.assertNotIn('Password', labels)
        self.assertGreaterEqual(found['skipped_secret'], 1)
        self.assertEqual(found['submit']['label'], 'Submit')

    def test_click_dual_cursor_restores_user_mouse(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            out = 'x:10 y:20 screen:0 window:1' \
                if 'getmouselocation' in cmd else ''
            return subprocess.CompletedProcess(cmd, 0, stdout=out)

        with mock.patch('shutil.which', return_value='/usr/bin/xdotool'), \
                mock.patch('subprocess.run', side_effect=fake_run), \
                mock.patch('time.sleep', return_value=None):
            self.assertTrue(L.click_at(.5, .25, 1000, 800))
        moves = [c for c in calls if 'mousemove' in c]
        self.assertEqual(moves[0][-2:], ['500', '200'])   # AI cursor gaya
        self.assertEqual(moves[-1][-2:], ['10', '20'])    # user ka wapas
        self.assertTrue(any('click' in c for c in calls))

    def test_fill_field_clears_then_types(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            out = 'x:1 y:2 screen:0 window:1' \
                if 'getmouselocation' in cmd else ''
            return subprocess.CompletedProcess(cmd, 0, stdout=out)

        inputs = []
        def fake_run2(cmd, **kw):
            inputs.append(kw.get('input'))
            return fake_run(cmd, **kw)
        with mock.patch('shutil.which', return_value='/usr/bin/xdotool'), \
                mock.patch('subprocess.run', side_effect=fake_run2), \
                mock.patch('time.sleep', return_value=None):
            ok = L.fill_field({'label': 'Name', 'x': .4, 'y': .3},
                              'Sadique', 1000, 800)
        self.assertTrue(ok)
        flat = [' '.join(c) for c in calls]
        self.assertTrue(any('ctrl+a' in c for c in flat))
        # Value argv (ps) mein nahi, xdotool stdin mein jati hai.
        self.assertTrue(any('type' in c and '--file' in c for c in flat))
        self.assertFalse(any('Sadique' in c for c in flat))
        self.assertIn('Sadique', inputs)

    def test_workflow_steps_and_secret_reject(self):
        self.assertTrue(L.save_workflow('Admission bharna', [
            {'kind': 'click', 'x': .4, 'y': .3, 'label': 'Name wali jagah'},
            {'kind': 'type', 'text': 'Sadique', 'label': 'Name likho'},
            {'kind': 'key', 'key': 'Tab', 'label': 'Tab dabao'}]))
        self.assertEqual(L.find_workflow('admission bharna karo'),
                         'Admission bharna')
        self.assertFalse(L.save_workflow('ghalat', [
            {'kind': 'type', 'text': '1234', 'label': 'Password likho'}]))
        self.assertFalse(L.save_workflow('ghalat2', [
            {'kind': 'type', 'text': 'otp 493939', 'label': 'Code likho'}]))
        # 'shopping' mein 'pin' hai lekin secret nahi — reject na ho.
        self.assertTrue(L.save_workflow('shopping list', [
            {'kind': 'type', 'text': 'doodh', 'label': 'Shopping likho'}]))
        self.assertTrue(L.delete_workflow('shopping list'))


class TaskMemory(Base):
    def test_remember_repeat_forget(self):
        L.remember_task('Theme color green karo', 'setting', '',
                        'theme green karo')
        L.remember_task('Browser kholo', 'chat/app', '', 'browser kholo')
        again = L.find_remembered_task('wahi kaam dobara karo')
        self.assertEqual(again['title'], 'Browser kholo')
        self.assertTrue(L.delete_task('Browser kholo'))
        self.assertEqual([t['title'] for t in L.task_history()],
                         ['Theme color green karo'])
        L.delete_memory()
        self.assertEqual(L.task_history(), [])

    def test_secret_tasks_and_values_never_remembered(self):
        for title in ('password badlo', 'otp likho', 'pin change karo',
                      'cnic bharo'):
            self.assertFalse(L.remember_task(title), title)
        L.remember_task('cell mein 03001234567 likho', 'form')
        self.assertNotIn('03001234567', self.memory_blob())


class FileWork(Base):
    def setUp(self):
        super().setUp()
        docs = HOME / 'Documents'
        docs.mkdir(parents=True, exist_ok=True)
        (docs / 'report.txt').write_text('quarterly report')
        (docs / 'token-secret.txt').write_text('nahi parhna')
        hidden = HOME / '.hidden'
        hidden.mkdir(exist_ok=True)
        (hidden / 'notes.txt').write_text('chhupa huwa')

    def test_search_finds_safe_files_only(self):
        found = L.search_files('report')
        self.assertTrue(any(p.endswith('report.txt') for p in found))
        self.assertEqual(L.search_files('token-secret'), [])
        self.assertEqual(L.search_files('notes'), [])  # hidden folder nahi

    def test_read_safe_and_reject_unsafe(self):
        self.assertIn('quarterly',
                      L.read_text_file(str(HOME / 'Documents/report.txt')))
        self.assertIn('allowed nahi', L.read_text_file('/etc/passwd'))
        self.assertIn('allowed nahi',
                      L.read_text_file(str(HOME / '.hidden/notes.txt')))


class FakeResponse:
    def __init__(self, data, total=None):
        self.data = data
        self.headers = {'Content-Length': str(
            len(data) if total is None else total)}
        self.pos = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, size=-1):
        chunk = self.data[self.pos:self.pos + size]
        self.pos += len(chunk)
        return chunk


class ModelStub(Base):
    """Model download logic nakli file se — asal model kabhi nahi."""

    def download(self, data, total=None, **kw):
        kw.setdefault('url', 'https://example.invalid/model.gguf')
        kw.setdefault('min_bytes', 10)
        with mock.patch.object(urllib.request, 'urlopen',
                               return_value=FakeResponse(data, total)):
            return L.download_model(**kw)

    def test_good_stub_model_saved_and_ready(self):
        data = b'GGUF' + b'x' * 200
        seen = []
        path = self.download(data, progress=lambda d, t: seen.append(d),
                             sha256=hashlib.sha256(data).hexdigest())
        self.assertTrue(path.is_file())
        self.assertTrue(L.model_ready(min_bytes=10))
        self.assertTrue(seen)
        self.assertFalse(path.with_suffix('.part').exists())

    def test_wrong_magic_rejected_and_cleaned(self):
        with self.assertRaises(ValueError):
            self.download(b'NOPE' + b'x' * 200)
        self.assertFalse(L.model_path().exists())
        self.assertFalse(L.model_path().with_suffix('.part').exists())

    def test_incomplete_download_rejected(self):
        data = b'GGUF' + b'x' * 100
        with self.assertRaises(ValueError):
            self.download(data, total=len(data) + 5000)
        self.assertFalse(L.model_path().exists())
        self.assertFalse(L.model_path().with_suffix('.part').exists())

    def test_too_small_rejected(self):
        with self.assertRaises(ValueError):
            self.download(b'GGUFxx', min_bytes=1000)
        self.assertFalse(L.model_path().exists())

    def test_hash_mismatch_rejected(self):
        data = b'GGUF' + b'x' * 200
        with self.assertRaises(ValueError):
            self.download(data, sha256='0' * 64)
        self.assertFalse(L.model_path().exists())

    def test_network_failure_leaves_no_part(self):
        with mock.patch.object(urllib.request, 'urlopen',
                               side_effect=OSError('net band')):
            with self.assertRaises(OSError):
                L.download_model(url='https://example.invalid/m.gguf',
                                 min_bytes=10)
        self.assertFalse(L.model_path().with_suffix('.part').exists())

    def test_delete_model_removes_model_and_part(self):
        path = L.model_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'GGUF' + b'x' * 50)
        path.with_suffix('.part').write_bytes(b'adhoora')
        self.assertTrue(L.delete_model())
        self.assertFalse(path.exists())
        self.assertFalse(path.with_suffix('.part').exists())
        self.assertFalse(L.model_ready(min_bytes=10))

    def test_chat_uses_stub_engine_no_download(self):
        captured = {}

        def fake_run(cmd, **kw):
            captured['cmd'] = cmd
            return subprocess.CompletedProcess(
                cmd, 0, stdout='Stub jawab<|im_end|>fazool')

        with mock.patch.object(L, 'model_ready', return_value=True), \
                mock.patch.object(L, 'engine_path',
                                  return_value='/fake/llama-cli'), \
                mock.patch('subprocess.run', side_effect=fake_run):
            out = L.chat_reply('tum kaun ho')
        self.assertEqual(out, 'Stub jawab')
        self.assertIn('-m', captured['cmd'])
        self.assertTrue(any('tum kaun ho' in part
                            for part in captured['cmd']))

    def test_chat_without_model_offline_reply(self):
        with mock.patch.object(L, 'model_ready', return_value=False):
            out = L.chat_reply('model download karna hai')
        self.assertIn('download', out.lower())
        self.assertIn('ISO mein shamil nahi', out)


class PillVisibility(Base):
    PILL = (576, 18, 520, 54)  # 1672 canvas par darmiyan oopar

    def test_maximized_and_fullscreen_hide(self):
        for key in ('maximized', 'fullscreen'):
            self.assertTrue(L.pill_should_hide(
                {key: True, 'geometry': (0, 0, 1672, 941)}, self.PILL), key)

    def test_installer_and_power_hide(self):
        for title in ('SadiqueOS Installer', 'Power', 'Shutdown'):
            self.assertTrue(L.pill_should_hide(
                {'title': title, 'geometry': (400, 200, 800, 500)},
                self.PILL), title)

    def test_small_app_below_pill_stays(self):
        self.assertFalse(L.pill_should_hide(
            {'title': 'Writer', 'geometry': (200, 300, 900, 500)},
            self.PILL))

    def test_app_covering_pill_hides(self):
        self.assertTrue(L.pill_should_hide(
            {'title': 'Store', 'geometry': (300, 0, 1100, 700)},
            self.PILL))

    def test_never_hide_during_work_or_approval(self):
        active = {'maximized': True, 'geometry': (0, 0, 1672, 941)}
        self.assertFalse(L.pill_should_hide(active, self.PILL,
                                            work_active=True))
        self.assertFalse(L.pill_should_hide(active, self.PILL,
                                            approval_pending=True))

    def test_own_pill_and_no_window_stay(self):
        self.assertFalse(L.pill_should_hide({'is_pill': True}, self.PILL))
        self.assertFalse(L.pill_should_hide(None, self.PILL))


class PillSourceRegressions(Base):
    """Pill defects dobara na aayein — source par halki jaanch."""

    @classmethod
    def setUpClass(cls):
        here = Path(__file__).parent
        cls.aibar = (here / 'aibar.py').read_text()
        cls.ai = (here / 'ai.py').read_text()

    def test_no_pink_border(self):
        for src in (self.aibar, self.ai):
            self.assertNotIn('255,150,170', src)
            self.assertNotIn('#ff93a6', src)

    def test_esc_and_close_actually_close(self):
        self.assertIn('def close_pill()', self.aibar)
        self.assertIn('close_pill()  # khaali pill', self.aibar)
        self.assertIn("connect('delete-event'", self.aibar)

    def test_auto_hide_and_direct_small_wired(self):
        self.assertIn('pill_should_hide', self.aibar)
        self.assertIn('def small_direct', self.aibar)
        self.assertNotIn("inline_approval('", self.aibar)

    def test_placeholder_contrast_and_slow_glow(self):
        self.assertIn('entry placeholder {{color:#ffffff;opacity:1;font-weight:bold;}}',
                      self.aibar)
        self.assertIn('timeout_add(120, tick)', self.aibar)
        self.assertNotIn('timeout_add(50, tick)', self.aibar)




class TaskQueueWork(Base):
    def test_queue_twenty_pending_fifo_and_full_prompt(self):
        q = L.CommandQueue()
        self.assertTrue(q.enqueue('pehla')[0])
        self.assertEqual(q.start_next(), 'pehla')
        for i in range(20):
            self.assertTrue(q.enqueue('task %d' % i)[0])
        ok, why, waiting = q.enqueue('ikteeswan')
        self.assertFalse(ok); self.assertEqual(why, 'full')
        self.assertEqual(waiting, 20)
        q.finish(True)
        self.assertEqual(q.start_next(), 'task 0')

    def test_queue_issue_prompts_then_next_pending_runs(self):
        # Masla aaye to prompt, lekin queue rukti nahi: baqi
        # pending pooray hotay hain, masla wala ruka rehta hai.
        q = L.CommandQueue()
        for text in ('browser kholo', 'writer kholo', 'store kholo'):
            q.enqueue(text)
        self.assertEqual(q.start_next(), 'browser kholo')
        q.finish(False, 'Browser nahi khula.')
        prompt = q.prompt()
        self.assertIn('Masla task 1', prompt)
        self.assertIn('Baqi kaam main kar raha hoon', prompt)
        self.assertIn('"hal ho gaya"', prompt)
        self.assertEqual(q.start_next(), 'writer kholo')
        q.finish(True)
        self.assertEqual(q.start_next(), 'store kholo')
        q.finish(True)
        self.assertIsNone(q.start_next())
        self.assertEqual([i['task'] for i in q.issues],
                         ['browser kholo'])

    def test_queue_retry_after_user_fixes_problem(self):
        q = L.CommandQueue()
        for text in ('browser kholo', 'writer kholo'):
            q.enqueue(text)
        q.start_next(); q.finish(False, 'Browser nahi khula.')
        q.start_next(); q.finish(True)
        self.assertTrue(q.is_retry_signal('hal ho gaya'))
        self.assertTrue(q.is_retry_signal('masla hal kar diya, dobara karo'))
        self.assertFalse(q.is_retry_signal('store kholo'))
        self.assertEqual(q.retry_issue('hal ho gaya'),
                         ['browser kholo'])
        self.assertEqual(q.issues, [])
        self.assertEqual(q.start_next(), 'browser kholo')
        q.finish(True)
        self.assertEqual(q.done, 2)

    def test_queue_multiple_issues_retry_in_order_no_loop(self):
        q = L.CommandQueue()
        for text in ('browser kholo', 'writer kholo', 'store kholo'):
            q.enqueue(text)
        q.start_next(); q.finish(False, 'Browser nahi khula.')
        q.start_next(); q.finish(False, 'Writer nahi khula.')
        self.assertIn('Aur 1 masla wala', q.prompt())
        self.assertEqual(q.start_next(), 'store kholo')
        q.finish(True)
        # Bina ishara dobara nahi chalta (loop nahi).
        self.assertIsNone(q.start_next())
        self.assertEqual(q.retry_issue(),
                         ['browser kholo', 'writer kholo'])
        self.assertEqual(q.start_next(), 'browser kholo')
        q.finish(False, 'Phir nahi khula.')
        self.assertEqual(q.start_next(), 'writer kholo')
        q.finish(True)
        self.assertEqual([i['task'] for i in q.issues],
                         ['browser kholo'])

    def test_queue_retry_exact_task_and_corrected_text(self):
        q = L.CommandQueue()
        q.enqueue('browser kholo'); q.enqueue('writer kholo')
        q.start_next(); q.finish(False, 'Browser nahi khula.')
        q.start_next(); q.finish(False, 'Writer nahi khula.')
        self.assertTrue(q.is_retry_signal('browser kholo'))
        self.assertEqual(q.retry_issue('browser kholo'),
                         ['browser kholo'])
        self.assertEqual([i['task'] for i in q.issues],
                         ['writer kholo'])
        q.start_next(); q.finish(True)
        self.assertEqual(q.retry_issue('writer dobara kholo'),
                         ['writer dobara kholo'])
        self.assertEqual(q.start_next(), 'writer dobara kholo')
        q.finish(True)
        self.assertEqual(q.clear(), 0)

    def test_queue_clear_counts_held_issues(self):
        q = L.CommandQueue()
        q.enqueue('browser kholo'); q.enqueue('writer kholo')
        q.start_next(); q.finish(False, 'Browser nahi khula.')
        self.assertEqual(q.clear(), 2)
        self.assertEqual(q.issues, [])
        self.assertIsNone(q.issue)

    def test_queue_rejects_tasks_after_shutdown(self):
        q = L.CommandQueue()
        q.enqueue('computer band karo')
        ok, why, _ = q.enqueue('browser kholo')
        self.assertFalse(ok); self.assertEqual(why, 'power')

    def test_remembered_tasks_cap_thirty(self):
        for i in range(35):
            L.remember_task('kaam number %d karo' % i)
        self.assertEqual(len(L.task_history(100)), 30)


class SafetyParsing(Base):
    """Aam jumla ghalti se power/delete/format na chala de."""

    def test_power_statements_and_negation_do_not_trigger(self):
        for text in ('computer band hai', 'computer band ho gaya hai',
                     'computer band mat karo', 'restart nahi karna',
                     'shutdown ka matlab kya hai', 'neend aa rahi hai',
                     'sleep kya hota hai', 'logout ka button kahan hai',
                     'restart ho gaya tha', 'screen lock hai',
                     'kal computer band karna hai',
                     'baad mein restart karo'):
            action = L.parse_action(text)
            self.assertFalse(action and action.get('op') == 'power', text)

    def test_power_commands_still_immediate(self):
        for text, value in (('computer band karo', 'poweroff'),
                            ('shutdown', 'poweroff'),
                            ('restart karo', 'reboot'),
                            ('sleep par dalo', 'suspend'),
                            ('log out karo', 'logout'),
                            ('screen lock karo', 'lock')):
            action = L.parse_action(text)
            self.assertEqual(action['value'], value, text)
            self.assertEqual(L.approval_requirement(action), 'none')

    def test_danger_whole_word_only(self):
        self.assertIsNone(L.parse_action('information batao'))
        self.assertEqual(L.parse_action('disk format karo')['kind'],
                         'danger')
        action = L.parse_action('installer kholo')
        self.assertEqual((action['op'], action['app']),
                         ('app', 'Installer'))
        self.assertEqual(L.parse_action('app install karo')['kind'],
                         'danger')

    def test_volume_band_is_mute_and_negation_blocks(self):
        self.assertEqual(L.parse_action('awaz band karo')['value'], 'mute')
        self.assertEqual(L.parse_action('volume off karo')['value'], 'mute')
        for text in ('awaz zyada mat karo', 'wifi band mat karo',
                     'wifi on hai kya', 'browser band mat karo',
                     'downloads folder mat kholo', 'screenshot mat lo'):
            self.assertIsNone(L.parse_action(text), text)

    def test_theme_and_note_parsing(self):
        self.assertIsNone(L.parse_action('theme covered karo'))
        self.assertEqual(L.parse_action('orange karo')['op'], 'theme')
        action = L.parse_action('note banao: theme green')
        self.assertEqual(action['op'], 'note')
        self.assertEqual(action['content'], 'theme green')

    def test_secret_values_masked_in_memory(self):
        L.remember_task('mera code 4939 hai browser kholo', 'chat/app',
                        '', 'email ali@example.com par bhejo')
        L.remember_task('name mein Ali Raza likho cell mein 03001234567 '
                        'likho', 'form')
        L.remember_task('browser kholo mera naam Ali Raza hai', 'chat/app')
        blob = self.memory_blob()
        for secret in ('4939', 'ali@example.com', 'Ali', 'Raza',
                       '03001234567'):
            self.assertNotIn(secret, blob)
        mode = (CONFIG / 'ai-memory.json').stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_teach_secret_phrase_rejected_shopping_ok(self):
        teach = L.parse_teach_instruction(
            'otp code mein 1234 likho aur submit kar do')
        self.assertEqual(teach['labels'], [])
        self.assertTrue(L.save_form(
            'shopping form', [{'label': 'Shopping', 'x': .5, 'y': .5}]))
        self.assertFalse(L.save_form(
            'x', [{'label': 'OTP code', 'x': .5, 'y': .5}]))

    def test_malformed_workflow_form_no_crash(self):
        self.assertFalse(L.save_workflow('x', [{'kind': 'click'}]))
        self.assertFalse(L.save_workflow('x', ['ghalat']))
        self.assertFalse(L.save_form('x', [{'label': 'Name'}]))
        self.assertFalse(L.save_form('x', [{'label': 'Name', 'x': 'a',
                                            'y': .5}]))

    def test_note_blocked_when_files_permission_off(self):
        set_permissions(ai_files=False)
        out = L.execute_action(L.parse_action('note banao: kuch'))
        self.assertIn('OFF', out)

    def test_model_pinned_revision_hash_and_default_check(self):
        self.assertIn('91cad51170dc346986eccefdc2dd33a9da36ead9',
                      L.MODEL_URL)
        self.assertEqual(len(L.MODEL_SHA256), 64)
        self.assertEqual(L.MODEL_BYTES, 1117320736)
        # Asal raasta (url=None) stub file ko hash par reject kare,
        # network mock hai — asal model download nahi hota.
        data = b'GGUF' + b'x' * 200
        with mock.patch.object(urllib.request, 'urlopen',
                               return_value=FakeResponse(data)):
            with self.assertRaises(ValueError):
                L.download_model(min_bytes=10)
        self.assertFalse(L.model_path().exists())
        self.assertFalse(L.model_path().with_suffix('.part').exists())

    def test_queue_retry_signal_narrow_and_cap(self):
        q = L.CommandQueue()
        q.enqueue('browser kholo'); q.start_next()
        q.finish(False, 'nahi khula')
        self.assertFalse(q.is_retry_signal('writer ab karo'))
        self.assertFalse(q.is_retry_signal('fixed wala browser kholo'))
        self.assertTrue(q.is_retry_signal('hal ho gaya'))
        # Cap: 1 active + 20 pending ke baad retry had na tore.
        q = L.CommandQueue()
        q.enqueue('pehla'); q.start_next()
        for i in range(20):
            q.enqueue('task %d' % i)
        q.finish(False, 'masla')
        self.assertEqual(len(q.pending), 20)
        self.assertEqual(q.retry_issue('hal ho gaya'), [])
        self.assertEqual(len(q.pending), 20)
        self.assertEqual(len(q.issues), 1)

    def test_pill_and_app_safety_source(self):
        here = Path(__file__).parent
        pill = (here / 'aibar.py').read_text()
        app = (here / 'ai.py').read_text()
        # Adhoora form khud submit nahi hota, info ka intezaar hai.
        self.assertIn('Adhoori info par bhar kar submit nahi', pill)
        self.assertNotIn('baqi bhar raha hoon', pill)
        # Screenshot private temp + delete, purana stale nahi.
        self.assertIn('mkstemp', pill)
        self.assertNotIn('/tmp/sadique-ai-scan.png', pill)
        # Queue atki na rahe, model chat thread mein.
        self.assertIn('_ensure_queue_poll', pill)
        self.assertIn('chat_thread', pill)
        self.assertIn('chat_thread', app)
        # Jhoota bhejna / form lafz boundary.
        self.assertNotIn("set_status('Bhej diya.')", pill)
        self.assertIn(r"\b(bharo|bharna|bhar do|fill|form)\b", pill)
        # Reject button par Enter Approve na kare; download label.
        self.assertIn('Gtk.Button)) and focus is not entry', app)
        self.assertIn('download_btn.set_label', app)
        self.assertIn('command.lower() != low', app)


class BetaGate(Base):
    def test_future_statement_never_powers(self):
        for text in ('shaam ko restart karna', 'ek ghante baad band karo',
                     'next week restart karo', 'restart karna parega',
                     'us ne kaha computer band karo', 'restart karna',
                     'kal computer band karo'):
            self.assertIsNone(L.parse_action(text), text)
        self.assertEqual(
            L.parse_action('restart karo')['op'], 'power')

    def test_negation_question_gate_all_state_changes(self):
        for text in ('theme green mat karo', 'dark theme kya hai',
                     'transparency 55 mat karo',
                     'adaptive theme on mat karo',
                     'agla gana mat chalao',
                     'files search mat karo report',
                     'awaz zyada mat karo', 'wifi band mat karo',
                     'browser mat kholo'):
            self.assertIsNone(L.parse_action(text), text)
        self.assertIsNotNone(L.parse_action('waqt kya hai'))

    def test_compound_danger_not_hidden(self):
        action = L.parse_action('theme green karo aur files delete karo')
        self.assertEqual(action['kind'], 'danger')
        self.assertIsNone(L.parse_action('delete mat karo'))
        note = L.parse_action('note banao: shaam ko restart karna')
        self.assertEqual(note['op'], 'note')

    def test_secret_labels_fill_and_save_blocked(self):
        for label in ('Passcode', 'Verification code', '2FA code',
                      'Security code', 'One-time code'):
            self.assertTrue(L._is_secret_label(label), label)
            self.assertFalse(L.fill_field(
                {'label': label, 'x': 0.5, 'y': 0.5}, '123456',
                1920, 1080))
        self.assertFalse(L.save_workflow(
            'test-secret', [{'kind': 'type', 'label': 'Passcode',
                             'text': '123456'}]))

    def test_workflow_never_saves_real_password(self):
        self.assertFalse(L.save_workflow(
            'test-pw', [{'kind': 'type', 'label': 'Name',
                         'text': 'Xk9!mQ2#vL8p'}]))
        self.assertTrue(L.save_workflow(
            'test-name', [{'kind': 'type', 'label': 'Name',
                           'text': 'Sadique'}]))

    def test_structured_result_and_queue_source(self):
        result = L.chat_reply_result('delete mat karo')
        self.assertTrue(result['ok'])
        self.assertEqual(result['code'], 'not-a-command')
        aibar = (Path(__file__).resolve().parent / 'aibar.py').read_text()
        self.assertIn('_queue_problem', aibar)
        self.assertIn('pending-form', aibar)
        self.assertNotIn('_FAILURE_WORDS', aibar)


if __name__ == '__main__':
    unittest.main()
