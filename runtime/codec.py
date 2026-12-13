import json
from runtime.validation import Problem


def encode(value):
    try:
        text = json.dumps(value, ensure_ascii=False, allow_nan=False,
                          sort_keys=True, separators=(',', ':'))
        text.encode('utf-8')
        return text
    except (TypeError, ValueError, RecursionError) as exc:
        raise Problem('not_json') from exc


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise Problem('duplicate_field', name)
        result[name] = value
    return result


def decode(raw):
    try:
        data = json.loads(raw, object_pairs_hook=unique)
        encode(data)
        return data
    except Problem:
        raise
    except (TypeError, ValueError, RecursionError) as exc:
        raise Problem('invalid_json', status=400) from exc
