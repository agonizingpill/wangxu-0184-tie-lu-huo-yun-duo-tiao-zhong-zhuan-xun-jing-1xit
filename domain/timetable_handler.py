"""区段运能。业务写入与关联状态变更共享一个事务。"""

from domain.trains import TrainsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'trains'
COMMAND = 'timetable'
TITLE = '区段运能'
INPUTS = {
    'train': 'str',
    'departure': 'str',
    'arrival': 'str',
    'start_min': 'int',
    'end_min': 'int',
    'tonnes': 'int',
}
OUTPUTS = ['held']


def apply(_u, body):
    shape(body, INPUTS)
    train = check('train', body['train'], str)
    departure = check('departure', body['departure'], str)
    arrival = check('arrival', body['arrival'], str)
    start_min = check('start_min', body['start_min'], int)
    end_min = check('end_min', body['end_min'], int)
    tonnes = check('tonnes', body['tonnes'], int)
    one = _u.one
    old = _u.one(TABLE, train)
    require(departure != arrival and one('yards', departure) and one('yards', arrival), 'invalid_segment')
    require(0 <= start_min < end_min and tonnes > 0, 'invalid_schedule')
    held = old['held'] if old else 0
    require(tonnes >= held, 'capacity_conflict')
    if held:
        require([old[k] for k in ('departure', 'arrival', 'start_min', 'end_min')] == [departure, arrival, start_min, end_min], 'held_segment')
    return _u.save(TABLE, {
        'train': train,
        'departure': departure,
        'arrival': arrival,
        'start_min': start_min,
        'end_min': end_min,
        'tonnes': tonnes,
        'held': held,
    })
