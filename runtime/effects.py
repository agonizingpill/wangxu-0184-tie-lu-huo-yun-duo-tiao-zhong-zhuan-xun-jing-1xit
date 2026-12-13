"""Find all records affected by the same write as a given revision."""
from domain import TABLES
from runtime.storage import transaction
from runtime.validation import require


def affected(path, entity, ref, revision):
    require(entity in TABLES, 'unknown_entity', status=404)
    require(ref and revision and revision > 0, 'revision_required')
    with transaction(path, write=False) as db:
        event = db.execute('''SELECT operation_id,operation FROM revisions
                              WHERE entity=? AND ref=? AND rev=?''',
                           (entity, ref, revision)).fetchone()
        require(event, 'missing_revision', status=404)
        batch = db.execute('''SELECT entity, ref, rev FROM revisions
                              WHERE operation_id=? ORDER BY seq''', (event[0],))
        writes = []
        for table, key, version in batch:
            current = TABLES[table].find(db, key)
            writes.append({'table': table, 'id': key, 'before': version - 1,
                           'after': version, 'superseded': current['rev'] > version})
        return {'command': event[1], 'writes': writes}
