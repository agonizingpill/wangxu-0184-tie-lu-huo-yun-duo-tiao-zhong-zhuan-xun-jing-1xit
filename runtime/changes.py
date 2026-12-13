from domain import TABLES
from runtime.codec import decode
from runtime.storage import transaction
from runtime.validation import require


def changes(path, after=0, limit=50, entity=None):
    require(after >= 0 and 0 < limit <= 100, 'invalid_page')
    require(entity is None or entity in TABLES, 'unknown_entity', status=404)
    with transaction(path, write=False) as db:
        batch = db.execute('''
            SELECT r.seq, r.entity, r.ref, r.rev, r.operation, r.snapshot, p.snapshot AS previous
            FROM revisions AS r LEFT JOIN revisions AS p
              ON p.entity=r.entity AND p.ref=r.ref AND p.rev=r.rev-1
            WHERE r.seq > ? AND (? IS NULL OR r.entity=?)
            ORDER BY r.seq LIMIT ?
        ''', (after, entity, entity, limit+1)).fetchall()
        changeset = []
        for item in batch[:limit]:
            model = TABLES[item['entity']]
            current = decode(item['snapshot'])
            previous = decode(item['previous']) if item['previous'] else None
            change = model(**current).difference(previous)
            changeset.append({
                'seq': item['seq'], 'entity': item['entity'], 'id': item['ref'],
                'revision': item['rev'], 'operation': item['operation'], 'delta': change,
            })
        return {'changes': changeset, 'more': len(batch) > limit,
                'cursor': changeset[-1]['seq'] if changeset else after}
