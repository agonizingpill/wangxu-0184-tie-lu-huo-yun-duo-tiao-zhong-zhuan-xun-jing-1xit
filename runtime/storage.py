import sqlite3
import uuid
from pathlib import Path
from contextlib import contextmanager, closing
from domain import TABLES
from runtime.validation import require, Problem
from runtime.codec import encode, decode


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(Path(__file__).with_name('ledger.sql').read_text())
        for model in TABLES.values():
            db.executescript(model.schema)


@contextmanager
def transaction(path, write=True):
    with closing(connect(path)) as db:
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
            db.commit()
        except sqlite3.OperationalError as exc:
            db.rollback()
            raise Problem('database_unavailable', status=503) from exc
        except Exception:
            db.rollback()
            raise


class Unit:
    def __init__(self, db, actor, operation):
        self.db = db
        self.actor = actor
        self.operation = operation
        self.operation_id = uuid.uuid4().hex

    def one(self, entity, ref):
        model = TABLES[entity]
        return model.find(self.db, ref)

    def rows(self, entity):
        return TABLES[entity].scan(self.db)

    def save(self, entity, data):
        model = TABLES[entity]
        payload = dict(data)
        ref = payload[model.identity]
        previous = self.one(entity, ref)
        version = previous['rev'] if previous else 0
        require(payload.pop('rev', version) == version, 'outdated', status=409)
        saved = model(**payload, rev=version + 1)
        saved.write(self.db)
        result = saved.as_record()
        self.db.execute('''INSERT INTO revisions(entity,ref,rev,actor,operation,operation_id,snapshot)
                           VALUES (?,?,?,?,?,?,?)''',
                        (entity, ref, saved.rev, self.actor, self.operation, self.operation_id, encode(result)))
        return result


def timeline(db, entity, ref, after=0):
    require(entity in TABLES, 'unknown_entity', status=404)
    history = db.execute('''SELECT * FROM revisions WHERE entity=? AND ref=? AND rev>?
                            ORDER BY rev LIMIT 100''', (entity, ref, after))
    return [dict(item) | {'snapshot': decode(item['snapshot'])} for item in history]
