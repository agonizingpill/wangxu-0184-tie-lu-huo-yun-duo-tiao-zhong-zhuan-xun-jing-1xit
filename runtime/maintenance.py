from contextlib import closing
import os
from pathlib import Path
import time
from runtime.codec import decode, encode
from runtime.storage import connect, transaction
from runtime.validation import require
from domain import TABLES


def watermark(db):
    return db.execute('SELECT coalesce(max(seq),0) FROM revisions').fetchone()[0]


def project(db):
    state = db.execute("SELECT watermark FROM maintenance WHERE job='project'").fetchone()
    start = state[0] if state else 0
    for entity, inserts, updates, seq in db.execute('''
        SELECT entity, SUM(rev=1), SUM(rev>1), MAX(seq)
        FROM revisions WHERE seq>? GROUP BY entity''', (start,)):
        db.execute('''INSERT INTO counters VALUES(?,?,?,?)
                      ON CONFLICT(entity) DO UPDATE SET
                      inserts=inserts+excluded.inserts,
                      updates=updates+excluded.updates,
                      watermark=excluded.watermark''', (entity, inserts, updates, seq))
    return [dict(item) for item in db.execute('SELECT * FROM counters ORDER BY entity')]


def audit(db):
    integrity = db.execute('PRAGMA quick_check').fetchone()[0]
    require(integrity == 'ok', 'database_corrupt')
    examined = 0
    for entity, model in TABLES.items():
        actual = model.scan(db)
        for record in actual:
            latest = db.execute('''SELECT snapshot FROM revisions WHERE entity=? AND ref=?
                                   ORDER BY rev DESC LIMIT 1''',
                                (entity, record[model.identity])).fetchone()
            require(latest and decode(latest[0]) == record, 'snapshot_mismatch', entity)
        total = db.execute('SELECT COUNT(DISTINCT ref) FROM revisions WHERE entity=?',
                           (entity,)).fetchone()[0]
        require(total == len(actual), 'missing_rows', entity)
        examined += total
    return {'verified': examined, 'integrity': integrity}


def snapshot(path):
    destination = Path(str(path) + '.backup')
    staging = destination.with_suffix('.partial')
    with closing(connect(path)) as db, closing(connect(staging)) as target:
        db.backup(target)
        target.execute('PRAGMA journal_mode=DELETE')
        result = audit(target)
        seq = watermark(target)
    os.replace(staging, destination)
    return seq, result


def cycle(path, job):
    if job == 'snapshot':
        seq, result = snapshot(path)
    with transaction(path) as db:
        if job != 'snapshot':
            seq = watermark(db)
            result = {'audit': audit, 'project': project}[job](db)
        db.execute('INSERT OR REPLACE INTO maintenance VALUES(?,?,?,?)',
                   (job, seq, encode(result), time.time()))
    return result


def status(path):
    with transaction(path, write=False) as db:
        jobs = {}
        for row in db.execute('SELECT * FROM maintenance'):
            jobs[row['job']] = {
                'watermark': row['watermark'], 'detail': decode(row['detail']),
                'healthy': time.time() - row['heartbeat'] < 45,
            }
        return {'watermark': watermark(db), 'jobs': jobs}


def serve_job(path, job):
    interval = {'project': 2, 'audit': 6, 'snapshot': 15}[job]
    while True:
        cycle(path, job)
        time.sleep(interval)
