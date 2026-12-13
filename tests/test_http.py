from threading import Thread
from http.client import HTTPConnection
from runtime.server import make_server
from runtime.codec import encode, decode
from runtime.security import login
from tests import StoreCase


class HTTPTest(StoreCase):
    def setUp(self):
        super().setUp()
        self.http = make_server(self.path, '127.0.0.1', 0)
        thread = Thread(target=self.http.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def send(self, method, endpoint, payload=b'', role=None):
        conn = HTTPConnection(*self.http.server_address, timeout=5)
        self.addCleanup(conn.close)
        headers = {}
        if role:
            headers['Authorization'] = 'Bearer ' + login(role, role + '-demo')
        conn.request(method, endpoint, payload, headers)
        response = conn.getresponse()
        return response.status, decode(response.read())

    def test_guest_has_no_records(self):
        self.assertEqual(401, self.send('GET', '/catalog')[0])

    def test_viewer_cannot_mutate(self):
        step = self.flow[0]
        status, result = self.send('POST', '/actions/'+step['action'],
                                   encode(step['body']).encode(), 'viewer')
        self.assertEqual((status, result['error']), (403, 'forbidden'))

    def test_corrupt_json(self):
        self.assertEqual(400, self.send('POST', '/login', b'{')[0])
        status, result = self.send('POST', '/login', b'{"role":1,"role":2}')
        self.assertEqual(result['error'], 'duplicate_field')
        self.assertEqual(status, 422)

    def test_live_requests(self):
        for step in self.flow:
            with self.subTest(command=step['action']):
                status, result = self.send('POST', '/actions/'+step['action'],
                                           encode(step['body']).encode(), 'operator')
                if 'error' in step:
                    self.assertEqual(422, status)
                    self.assertEqual(step['error'], result['error'])
                else:
                    self.assertEqual(200, status)
                    for name, expected in step['expect'].items():
                        self.assertEqual(expected, result[name])
