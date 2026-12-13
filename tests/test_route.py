from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_route_outcome(self):
        self.before(7)
        result = run(self.path, 'route', {'journey': 'J', 'shipment': 'S'})
        for column, expected in {'legs': ['G1', 'G3'], 'eta': 180}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'journeys', 'J'))

    def test_journeys_filter(self):
        self.before(8)
        items = query(self.path, 'journeys', criteria={'journey': 'J'})
        self.assertEqual(1, items['total'])
        self.assertEqual('J', items['items'][0]['journey'])

    def test_route_idempotent_retry(self):
        self.before(7)
        body = {'journey': 'J', 'shipment': 'S'}
        result = run(self.path, 'route', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'route', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_route_stale_write(self):
        self.before(8)
        self.denied('route', {'journey': 'J', 'shipment': 'S'}, 'outdated', expected=0)

    def test_journeys_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'journeys', 'J')
        versions = query(self.path, 'journeys', 'J', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_journey(self):
        self.before(7)
        body = {'journey': 'J', 'shipment': 'S'}
        del body['journey']
        self.denied('route', body, 'missing')

    def test_already_routed_after_9(self):
        self.before(9)
        self.denied('route', {'journey': 'J2', 'shipment': 'S'}, 'already_routed')
