from runtime.changes import changes
from runtime.effects import affected
import sys
from urllib.parse import urlsplit, parse_qs
from domain import ACTIONS, NAME
from runtime.commands import run, query
from runtime.validation import Problem, require
from runtime.security import identity, login
from runtime.maintenance import status
from runtime.scenario import seed
from runtime.codec import decode


def number(value, default=None):
    if value is None:
        return default
    require(value.isascii() and value.isdigit() and len(value) <= 9, 'bad_number')
    return int(value)


def route(path, method, target, headers, body):
    url = urlsplit(target)
    parts = url.path.strip('/').split('/')
    if method == 'GET' and url.path == '/health':
        return {'service': NAME, 'ready': True, 'python': sys.version.split()[0],
                'watermark': status(path)['watermark'], 'commands': list(ACTIONS)}
    if method == 'POST' and url.path == '/login':
        return {'token': login(body.get('role'), body.get('password'))}
    actor = identity(headers.get('Authorization', ''))
    if method == 'GET' and url.path == '/catalog':
        return {name: {'table': module.TABLE, 'summary': module.TITLE,
                       'inputs': module.INPUTS, 'outputs': module.OUTPUTS}
                for name, module in ACTIONS.items()}
    if method == 'GET' and url.path == '/changes':
        params = parse_qs(url.query)
        return changes(path, number(params.get('after', ['0'])[0]),
                       entity=params.get('entity', [None])[0])
    if method == 'GET' and url.path == '/status':
        return status(path)
    if method == 'POST' and url.path == '/seed':
        require(actor == 'admin', 'forbidden', status=403)
        return seed(path)
    if len(parts) == 2:
        kind, name = parts
        if method == 'GET' and kind == 'effects':
            params = parse_qs(url.query)
            return affected(path, name, params.get('id', [None])[0],
                            number(params.get('rev', [None])[0]))
        if method == 'POST' and kind == 'actions':
            return run(path, name, body, actor, headers.get('Idempotency-Key'),
                       number(headers.get('If-Match')))
        if method == 'GET' and kind in ('records', 'history'):
            params = parse_qs(url.query, keep_blank_values=True)
            require(all(len(v) == 1 for v in params.values()), 'repeated_argument')
            fields = {k: v[0] for k, v in params.items()}
            require(not set(fields) - {'id','limit','after','where'}, 'unknown_parameter')
            return query(path, name, fields.get('id'), kind == 'history',
                         number(fields.get('after'), 0), number(fields.get('limit'), 50),
                         decode(fields.get('where', '{}')))
    raise Problem('no_route', status=404)
