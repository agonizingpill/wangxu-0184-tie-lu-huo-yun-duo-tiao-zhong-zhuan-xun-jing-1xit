from runtime.changes import changes
from runtime.commands import query
from runtime.validation import Problem
from tests import StoreCase


class FeedTests(StoreCase):
    def test_cursor_and_limit(self):
        self.before(len(self.flow))
        page = changes(self.path, limit=2)
        self.assertTrue(page['more'])
        following = changes(self.path, after=page['cursor'])
        self.assertEqual(changes(self.path)['changes'], page['changes']+following['changes'])
        self.assertEqual([], changes(self.path, following['cursor'])['changes'])

    def test_deltas_reconstruct_records(self):
        self.before(len(self.flow))
        state = {}
        for delta in changes(self.path)['changes']:
            key = delta['entity'], delta['id']
            current = state.setdefault(key, {})
            for field, edit in delta['delta'].items():
                self.assertEqual(current.get(field), edit['from'])
                current[field] = edit['to']
        for (entity, ref), record in state.items():
            saved = query(self.path, entity, ref)
            for name, expected in record.items():
                self.assertEqual(expected, saved[name])

    def test_invalid_limit(self):
        with self.assertRaises(Problem):
            changes(self.path, limit=-1)
