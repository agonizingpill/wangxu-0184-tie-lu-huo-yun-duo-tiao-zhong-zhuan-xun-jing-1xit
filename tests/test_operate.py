from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_operate_outcome(self):
        self.before(0)
        result = run(self.path, 'operate', {'yard': 'A', 'dwell': 20, 'accepting': True})
        for column, expected in {'accepting': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'yards', 'A'))

    def test_yards_filter(self):
        self.before(1)
        items = query(self.path, 'yards', criteria={'yard': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['yard'])

    def test_operate_idempotent_retry(self):
        self.before(0)
        body = {'yard': 'A', 'dwell': 20, 'accepting': True}
        result = run(self.path, 'operate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'operate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_operate_stale_write(self):
        self.before(1)
        self.denied('operate', {'yard': 'A', 'dwell': 20, 'accepting': True}, 'outdated', expected=0)

    def test_yards_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'yards', 'A')
        versions = query(self.path, 'yards', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_yard(self):
        self.before(0)
        body = {'yard': 'A', 'dwell': 20, 'accepting': True}
        del body['yard']
        self.denied('operate', body, 'missing')

    def test_occupied_yard_after_9(self):
        self.before(9)
        self.denied('operate', {'yard': 'B', 'dwell': 35, 'accepting': True}, 'occupied_yard')

    def test_occupied_yard_after_9_case_1(self):
        self.before(9)
        self.denied('operate', {'yard': 'B', 'dwell': 20, 'accepting': False}, 'occupied_yard')
