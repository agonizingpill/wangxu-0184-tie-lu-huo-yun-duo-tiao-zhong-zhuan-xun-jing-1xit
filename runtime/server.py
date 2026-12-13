from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.client import HTTPConnection
import traceback
from runtime.routes import route
from runtime.codec import encode, decode
from runtime.validation import require, Problem


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def request_body(self):
        length = self.headers.get('Content-Length', '0')
        require(length.isdigit() and len(length) < 9, 'bad_length', status=400)
        size = int(length)
        require(size <= 1048576, 'too_large', status=413)
        raw = self.rfile.read(size)
        require(len(raw) == size, 'incomplete_body', status=400)
        return raw

    def proxy(self, raw):
        upstream = HTTPConnection(self.server.upstream, timeout=12)
        allowed = ['Authorization', 'Idempotency-Key', 'If-Match', 'Content-Type']
        headers = {k: self.headers[k] for k in allowed if k in self.headers}
        try:
            upstream.request(self.command, self.path, raw, headers)
            response = upstream.getresponse()
            return response.status, response.read()
        except OSError as exc:
            raise Problem('service_offline', status=502) from exc
        finally:
            upstream.close()

    def dispatch(self):
        raw = self.request_body()
        if self.server.upstream:
            return self.proxy(raw)
        body = decode(raw) if raw else {}
        require(isinstance(body, dict), 'object_required')
        result = route(self.server.store, self.command, self.path, self.headers, body)
        return 200, encode(result).encode()

    def handle_request(self):
        try:
            code, data = self.dispatch()
        except Problem as exc:
            code, data = exc.status, encode(exc.details()).encode()
        except Exception:
            traceback.print_exc()
            code, data = 500, b'{"error":"server_error"}'
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_request


def make_server(path, host, port, upstream=None):
    server = ThreadingHTTPServer((host, port), Handler)
    server.store = path
    server.upstream = upstream
    return server
