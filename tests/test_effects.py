from runtime.effects import affected
from runtime.changes import changes
from runtime.validation import Problem
from tests import StoreCase


class CommitView(StoreCase):
    def test_committed_writes_are_traceable(self):
        self.before(len(self.flow))
        events = changes(self.path)['changes']
        for event in events:
            receipt = affected(self.path, event['entity'], event['id'], event['revision'])
            self.assertEqual(event['operation'], receipt['command'])
            for change in receipt['writes']:
                self.assertEqual(change['before'] + 1, change['after'])
                self.assertTrue(any(row['entity'] == change['table'] and row['id'] == change['id']
                                    and row['revision'] == change['after'] and
                                    row['operation'] == event['operation'] for row in events))

    def test_missing_commit(self):
        self.before(1)
        first = changes(self.path)['changes'][0]
        with self.assertRaises(Problem) as caught:
            affected(self.path, first['entity'], first['id'], 999)
        self.assertEqual(caught.exception.status, 404)
