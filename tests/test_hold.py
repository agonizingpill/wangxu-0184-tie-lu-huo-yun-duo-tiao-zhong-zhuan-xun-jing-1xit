from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_hold_outcome(self):
        self.before(8)
        result = run(self.path, 'hold', {'ticket': 'H', 'journey': 'J', 'active': True})
        for column, expected in {'via': ['A', 'B', 'C']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'holds', 'H'))

    def test_holds_filter(self):
        self.before(9)
        items = query(self.path, 'holds', criteria={'ticket': 'H'})
        self.assertEqual(1, items['total'])
        self.assertEqual('H', items['items'][0]['ticket'])

    def test_hold_idempotent_retry(self):
        self.before(8)
        body = {'ticket': 'H', 'journey': 'J', 'active': True}
        result = run(self.path, 'hold', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'hold', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_hold_stale_write(self):
        self.before(9)
        self.denied('hold', {'ticket': 'H', 'journey': 'J', 'active': True}, 'outdated', expected=0)

    def test_holds_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'holds', 'H')
        versions = query(self.path, 'holds', 'H', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_ticket(self):
        self.before(8)
        body = {'ticket': 'H', 'journey': 'J', 'active': True}
        del body['ticket']
        self.denied('hold', body, 'missing')

    def test_duplicate_booking_after_9(self):
        self.before(9)
        self.denied('hold', {'ticket': 'H2', 'journey': 'J', 'active': True}, 'duplicate_booking')

    def test_unreachable_after_14(self):
        self.before(14)
        self.denied('hold', {'ticket': 'H3', 'journey': 'J', 'active': True}, 'unreachable')

    def test_timetable_changed_after_11(self):
        self.before(11)
        self.denied('hold', {'ticket': 'H2', 'journey': 'J', 'active': True}, 'timetable_changed')
