import hashlib
from domain import ACTIONS, TABLES
from runtime.storage import Unit, transaction, timeline
from runtime.codec import encode, decode
from runtime.validation import Problem, require, check


def perform(db, command, body, actor, token=None, expected=None):
    require(actor in ('operator', 'admin'), 'forbidden', status=403)
    require(command in ACTIONS, 'unknown_command', status=404)
    require(isinstance(body, dict), 'object_required')
    if token is not None:
        require(len(check('request_id', token, str)) <= 128, 'bad_request_id')
        raw = encode([command, body, expected]).encode()
        fingerprint = hashlib.sha256(raw).hexdigest()
        receipt = db.execute('SELECT * FROM sys_receipts WHERE actor=? AND request_id=?',
                             (actor, token)).fetchone()
        if receipt:
            require(receipt['fingerprint'] == fingerprint, 'request_id_reused', status=409)
            return decode(receipt['outcome'])
    module = ACTIONS[command]
    unit = Unit(db, actor, command)
    if expected is not None:
        check('expected', expected, int)
        current = unit.one(module.TABLE, check('id', body.get(module.Model.identity), str))
        require(expected == (current['rev'] if current else 0), 'outdated', status=409)
    try:
        result = module.apply(unit, body)
    except Problem:
        raise
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError, RecursionError) as exc:
        raise Problem('malformed_input') from exc
    if token is not None:
        db.execute('INSERT INTO sys_receipts VALUES(?,?,?,?)',
                   (actor, token, fingerprint, encode(result)))
    return result


def run(path, command, body, actor='operator', token=None, expected=None):
    with transaction(path) as db:
        return perform(db, command, body, actor, token, expected)


def query(path, entity, ref=None, history=False, after=0, limit=50, criteria=None):
    require(entity in TABLES, 'unknown_entity', status=404)
    require(1 <= limit <= 100 and after >= 0, 'bad_page')
    with transaction(path, write=False) as db:
        model = TABLES[entity]
        if history:
            require(ref is not None, 'id_required')
            return timeline(db, entity, ref, after)
        if ref is not None:
            result = model.find(db, ref)
            require(result is not None, 'missing_record', status=404)
            return result
        return model.select(db, criteria or {}, limit, after)
