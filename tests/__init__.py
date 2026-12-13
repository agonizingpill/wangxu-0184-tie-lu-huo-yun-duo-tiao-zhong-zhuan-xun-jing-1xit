import tempfile
import unittest
from pathlib import Path
from runtime.commands import run
from runtime.storage import initialize, transaction
from runtime.scenario import examples
from runtime.validation import Problem


class StoreCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'state.db'
        initialize(self.path)
        self.flow = examples()

    def before(self, count):
        for step in self.flow[:count]:
            if 'expect' in step:
                run(self.path, step['action'], step['body'])

    def state(self):
        with transaction(self.path, write=False) as db:
            return list(db.iterdump())

    def denied(self, action, body, error, **options):
        previous = self.state()
        with self.assertRaises(Problem) as rejected:
            run(self.path, action, body, **options)
        self.assertEqual(error, rejected.exception.code)
        self.assertEqual(previous, self.state())
