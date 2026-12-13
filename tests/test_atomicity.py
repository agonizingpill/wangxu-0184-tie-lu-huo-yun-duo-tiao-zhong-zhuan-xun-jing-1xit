from concurrent.futures import ThreadPoolExecutor
from runtime.commands import run, perform
from runtime.storage import transaction
from runtime.scenario import seed
from runtime.validation import Problem
from tests import StoreCase


class AtomicWrites(StoreCase):
    def test_parallel_retries_commit_once(self):
        first = self.flow[0]
        def submit(i):
            return run(self.path, first['action'], first['body'], token='r1')
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(submit, range(8)))
        self.assertTrue(all(x == results[0] for x in results))
        with transaction(self.path, False) as db:
            self.assertEqual(1, db.execute('SELECT count(*) FROM sys_receipts').fetchone()[0])

    def test_receipt_cannot_change_operation(self):
        first, second = self.flow[:2]
        run(self.path, first['action'], first['body'], token='fixed')
        self.denied(second['action'], second['body'], 'request_id_reused', token='fixed')

    def test_transaction_restores_writes_and_receipts(self):
        first = self.flow[0]
        previous = self.state()
        with self.assertRaises(Problem):
            with transaction(self.path) as db:
                perform(db, first['action'], first['body'], 'operator', 'atomic')
                perform(db, first['action'], {}, 'operator')
        self.assertEqual(previous, self.state())

    def test_seed_preserves_live_data(self):
        self.assertGreater(seed(self.path)['seeded'], 0)
        previous = self.state()
        self.assertEqual(0, seed(self.path)['seeded'])
        self.assertEqual(previous, self.state())
