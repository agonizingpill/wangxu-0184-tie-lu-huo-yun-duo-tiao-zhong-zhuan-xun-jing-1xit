import math


class Problem(ValueError):
    def __init__(self, code, field=None, status=422):
        super().__init__(code)
        self.code = code
        self.field = field
        self.status = status

    def details(self):
        return {'error': self.code, 'field': self.field}


def require(valid, code, field=None, status=422):
    if not valid:
        raise Problem(code, field, status)


def shape(data, names):
    require(isinstance(data, dict), 'object_required')
    missing = set(names) - data.keys()
    extra = data.keys() - set(names)
    if missing:
        raise Problem('missing', min(missing))
    if extra:
        raise Problem('unknown_field', min(extra))


def check(name, value, kind):
    if kind is float and type(value) is int:
        value = float(value)
    require(type(value) is kind, 'wrong_type', name)
    if kind is str:
        require(value.strip() and '\x00' not in value, 'blank', name)
        require(len(value) <= 8192, 'text_too_long', name)
    elif kind is int:
        require(abs(value) < 2**63, 'out_of_range', name)
    elif kind is float:
        require(math.isfinite(value), 'not_finite', name)
    elif kind is list:
        require(len(value) <= 4096, 'list_too_long', name)
        for part in value:
            check(name, part, str)
    elif kind is dict:
        require(len(value) <= 4096, 'map_too_large', name)
        for key in value:
            check(name, key, str)
    return value
