from pathlib import Path
import tempfile
from runtime.commands import run, perform
from runtime.storage import initialize, transaction
from runtime.codec import decode
from runtime.validation import Problem


def examples():
    return decode((Path(__file__).resolve().parents[1] / 'examples' / 'flow.json').read_text())


def seed(path):
    inserted = 0
    with transaction(path) as db:
        if db.execute('SELECT 1 FROM revisions LIMIT 1').fetchone():
            return {'seeded': 0, 'reason': 'database_in_use'}
        for step in examples():
            if 'error' in step:
                continue
            perform(db, step['action'], step['body'], 'admin')
            inserted += 1
    return {'seeded': inserted}


def demonstrate():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'example.db'
        initialize(path)
        result = []
        for step in examples():
            action, body = step['action'], step['body']
            try:
                output = run(path, action, body)
                if 'error' in step or any(output[k] != v for k, v in step['expect'].items()):
                    raise RuntimeError(f'Unexpected outcome for {action}: {output}')
            except Problem as exc:
                if exc.code != step.get('error'):
                    raise
                output = exc.details()
            result.append({'action': action, 'request': body, 'response': output})
        return result
