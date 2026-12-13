from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_tender_outcome(self):
        self.before(6)
        result = run(self.path, 'tender', {'shipment': 'S', 'origin': 'A', 'destination': 'C', 'ready': 15, 'deadline': 200, 'load': 5})
        for column, expected in {'load': 5}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'consignments', 'S'))

    def test_consignments_filter(self):
        self.before(7)
        items = query(self.path, 'consignments', criteria={'shipment': 'S'})
        self.assertEqual(1, items['total'])
        self.assertEqual('S', items['items'][0]['shipment'])

    def test_tender_idempotent_retry(self):
        self.before(6)
        body = {'shipment': 'S', 'origin': 'A', 'destination': 'C', 'ready': 15, 'deadline': 200, 'load': 5}
        result = run(self.path, 'tender', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'tender', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_tender_stale_write(self):
        self.before(7)
        self.denied('tender', {'shipment': 'S', 'origin': 'A', 'destination': 'C', 'ready': 15, 'deadline': 200, 'load': 5}, 'outdated', expected=0)

    def test_consignments_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'consignments', 'S')
        versions = query(self.path, 'consignments', 'S', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_shipment(self):
        self.before(6)
        body = {'shipment': 'S', 'origin': 'A', 'destination': 'C', 'ready': 15, 'deadline': 200, 'load': 5}
        del body['shipment']
        self.denied('tender', body, 'missing')

    def test_freight_locked_after_9(self):
        self.before(9)
        self.denied('tender', {'shipment': 'S', 'origin': 'A', 'destination': 'C', 'ready': 15, 'deadline': 220, 'load': 2}, 'freight_locked')
