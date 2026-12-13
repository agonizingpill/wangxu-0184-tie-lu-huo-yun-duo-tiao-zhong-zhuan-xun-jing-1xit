import sys
import subprocess
from runtime.codec import decode, encode
from tests import StoreCase


class TerminalTests(StoreCase):
    def invoke(self, *args, stdin=None):
        return subprocess.run([sys.executable, '-m', 'app', '--db', str(self.path), *args],
                              text=True, capture_output=True, input=stdin, timeout=15)

    def test_standard_input(self):
        first = self.flow[0]
        result = self.invoke(first['action'], '-', stdin=encode(first['body']))
        self.assertEqual(result.returncode, 0, result.stderr)
        output = decode(result.stdout)
        for field, value in first['expect'].items():
            self.assertEqual(value, output[field])

    def test_dirty_payload(self):
        result = self.invoke(self.flow[0]['action'], '[]')
        self.assertEqual(result.returncode, 2)
        self.assertEqual('object_required', decode(result.stderr)['error'])

    def test_demo_is_isolated(self):
        previous = self.state()
        result = self.invoke('demo')
        self.assertEqual(0, result.returncode, result.stderr)
        lines = [decode(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(lines), len(self.flow))
        self.assertEqual(previous, self.state())
