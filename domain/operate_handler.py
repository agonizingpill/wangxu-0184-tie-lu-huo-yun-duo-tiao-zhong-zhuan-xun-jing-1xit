"""站场换装。业务写入与关联状态变更共享一个事务。"""

from domain.yards import YardsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'yards'
COMMAND = 'operate'
TITLE = '站场换装'
INPUTS = {
    'yard': 'str',
    'dwell': 'int',
    'accepting': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    yard = check('yard', body['yard'], str)
    dwell = check('dwell', body['dwell'], int)
    accepting = check('accepting', body['accepting'], bool)
    rows = _u.rows
    old = _u.one(TABLE, yard)
    require(0 <= dwell <= 720, 'invalid_dwell')
    if old and (not accepting or dwell != old['dwell']):
        for booking in rows('holds'):
            require(not booking['active'] or yard not in booking['via'], 'occupied_yard')
    return _u.save(TABLE, {
        'yard': yard,
        'dwell': dwell,
        'accepting': accepting,
    })
