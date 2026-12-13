from runtime.maintenance import cycle, status, audit
from runtime.storage import transaction
from runtime.validation import Problem
from tests import StoreCase


class BackgroundWork(StoreCase):
    def test_counter_restart(self):
        self.before(len(self.flow))
        result = cycle(self.path, 'project')
        self.assertEqual(result, cycle(self.path, 'project'))
        self.assertEqual(sum(x['inserts'] + x['updates'] for x in result),
                         status(self.path)['watermark'])

    def test_audit_detects_missing_revision(self):
        self.before(1)
        with transaction(self.path) as db:
            db.execute('DELETE FROM revisions')
            with self.assertRaises(Problem):
                audit(db)

    def test_snapshot_survives_more_commits(self):
        self.before(1)
        snapshot = cycle(self.path, 'snapshot')
        with transaction(str(self.path) + '.backup', False) as db:
            self.assertEqual(snapshot, audit(db))
        self.assertTrue(status(self.path)['jobs']['snapshot']['healthy'])
