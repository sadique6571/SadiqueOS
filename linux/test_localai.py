"""Local AI ke offline tests: classification, labels-only yaad,
form pattern, secret reject.  Koi network/model nahi chahiye.
CI mein chalta hai taake AI ki testing build mein ho."""
import os, sys, tempfile, unittest
from pathlib import Path

# Yaad hamesha temp HOME mein, asal user ki yaad test na chhue.
os.environ['HOME'] = tempfile.mkdtemp(prefix='sadique-ai-test-')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import localai as L


class Classification(unittest.TestCase):
    def test_small_theme_no_password(self):
        a = L.parse_action('theme green karo')
        self.assertEqual(a['kind'], 'small')

    def test_danger_needs_approval_password(self):
        a = L.parse_action('purani files delete karo')
        self.assertIn(a['kind'], ('danger', 'write'))

    def test_read_system(self):
        a = L.parse_action('system check karo')
        self.assertEqual(a['kind'], 'read')

    def test_power_statement_not_command(self):
        for text in ('computer band hai', 'restart nahi karna',
                     'neend aa rahi hai', 'information batao'):
            action = L.parse_action(text)
            self.assertFalse(action and action.get('op') == 'power', text)
        self.assertEqual(L.parse_action('computer band karo')['value'],
                         'poweroff')

    def test_plan_delete_danger(self):
        steps = L.plan_command('browser kholo aur purani files delete karo')
        self.assertTrue(any(s['danger'] for s in steps))
        self.assertTrue(any(not s['danger'] for s in steps))


class Memory(unittest.TestCase):
    def setUp(self):
        L.delete_memory()

    def test_task_remembered_counted(self):
        L.remember_task('Form bhar kar submit karna', 'form')
        L.remember_task('Form bhar kar submit karna', 'form')
        hist = L.task_history()
        self.assertEqual(hist[0]['count'], 2)

    def test_values_never_saved(self):
        L.remember_task('name mein ali likho cell mein 493939 likho',
                        'chat', command='sadique 60606')
        blob = Path(os.environ['HOME'],
                    '.config/sadique/ai-memory.json').read_text()
        self.assertNotIn('493939', blob)
        self.assertNotIn('60606', blob)
        self.assertNotIn('ali', blob)

    def test_secret_task_rejected(self):
        self.assertFalse(L.remember_task('password badlo'))
        self.assertEqual(L.task_history(), [])


class FormPattern(unittest.TestCase):
    def test_teach_parse(self):
        t = L.parse_teach_instruction(
            'name mein ali likho cell mein 493939 likho aur submit kar do')
        self.assertEqual(t['labels'], ['Name', 'Cell'])
        self.assertTrue(t['submit'])

    def test_values_only_repeat(self):
        v = L.parse_values_only('sadique 60606', ['Name', 'Cell'])
        self.assertEqual(v, {'Name': 'sadique', 'Cell': '60606'})

    def test_secret_field_form_rejected(self):
        ok = L.save_form('t', [{'label': 'Name', 'x': .5, 'y': .5},
                               {'label': 'Password', 'x': .5, 'y': .6}])
        self.assertFalse(ok)

    def test_pattern_labels_only(self):
        L.remember_form_pattern(['Name', 'Cell'], submit=True)
        pat = L.load_form_pattern()
        self.assertEqual(pat['labels'], ['Name', 'Cell'])
        self.assertTrue(pat['submit'])


class Permissions(unittest.TestCase):
    def test_settings_off_by_default(self):
        a = L.parse_action('theme green karo')
        out = L.execute_action(a)
        self.assertIn('OFF', out)

    def test_apps_on_by_default(self):
        a = L.parse_action('browser kholo')
        self.assertTrue(L.execute_action(a).startswith('APP:'))


class OfflineEngine(unittest.TestCase):
    def test_summary_keywords(self):
        text = ('SadiqueOS ek desktop hai. SadiqueOS mein glass theme hai. '
                'AI local chalta hai aur form bharta hai.')
        out = L.analyze_text(text)
        self.assertTrue(out)
        self.assertTrue(any('SadiqueOS' in body for _t, body in out))

    def test_numbers(self):
        out = L.analyze_numbers([10, 20, 30])
        self.assertIn('Total 60', out[0][1])


class ModelCap(unittest.TestCase):
    def test_download_size_cap_aborts(self):
        import hashlib
        stub = Path(tempfile.mkdtemp()) / 'stub.gguf'
        stub.write_bytes(b'GGUF' + b'x' * 4096)
        with self.assertRaises(ValueError):
            L.download_model(url=stub.as_uri(), min_bytes=10,
                             sha256=hashlib.sha256(
                                 stub.read_bytes()).hexdigest(),
                             max_bytes=1024)
        self.assertFalse(L.model_path().with_suffix('.part').exists())

    def test_model_ready_exact_size_magic_hash_marker(self):
        import hashlib
        from unittest import mock
        blob = b'GGUF' + b'y' * 2048
        path = L.model_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        digest = hashlib.sha256(blob).hexdigest()
        with mock.patch.object(L, 'MODEL_BYTES', len(blob)), \
                mock.patch.object(L, 'MODEL_SHA256', digest):
            self.assertTrue(L.model_ready())
            marker = L._model_marker()
            self.assertTrue(marker.exists())
            # Size badle to ready nahi, marker ke bawajood.
            path.write_bytes(blob + b'z')
            self.assertFalse(L.model_ready())
            path.write_bytes(b'XXXX' + blob[4:])
            self.assertFalse(L.model_ready())


if __name__ == '__main__':
    unittest.main()
