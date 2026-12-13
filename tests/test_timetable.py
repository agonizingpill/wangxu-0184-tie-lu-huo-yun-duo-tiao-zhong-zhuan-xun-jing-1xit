from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_timetable_outcome(self):
        self.before(3)
        result = run(self.path, 'timetable', {'train': 'G1', 'departure': 'A', 'arrival': 'B', 'start_min': 30, 'end_min': 90, 'tonnes': 5})
        for column, expected in {'held': 0}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'trains', 'G1'))

    def test_trains_filter(self):
        self.before(4)
        items = query(self.path, 'trains', criteria={'train': 'G1'})
        self.assertEqual(1, items['total'])
        self.assertEqual('G1', items['items'][0]['train'])

    def test_timetable_idempotent_retry(self):
        self.before(3)
        body = {'train': 'G1', 'departure': 'A', 'arrival': 'B', 'start_min': 30, 'end_min': 90, 'tonnes': 5}
        result = run(self.path, 'timetable', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'timetable', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_timetable_stale_write(self):
        self.before(4)
        self.denied('timetable', {'train': 'G1', 'departure': 'A', 'arrival': 'B', 'start_min': 30, 'end_min': 90, 'tonnes': 5}, 'outdated', expected=0)

    def test_trains_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'trains', 'G1')
        versions = query(self.path, 'trains', 'G1', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_train(self):
        self.before(3)
        body = {'train': 'G1', 'departure': 'A', 'arrival': 'B', 'start_min': 30, 'end_min': 90, 'tonnes': 5}
        del body['train']
        self.denied('timetable', body, 'missing')

    def test_capacity_conflict_after_9(self):
        self.before(9)
        self.denied('timetable', {'train': 'G1', 'departure': 'A', 'arrival': 'B', 'start_min': 30, 'end_min': 90, 'tonnes': 4}, 'capacity_conflict')
