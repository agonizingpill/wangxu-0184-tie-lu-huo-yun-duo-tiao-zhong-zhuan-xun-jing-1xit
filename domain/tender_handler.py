"""货运时窗。业务写入与关联状态变更共享一个事务。"""

from domain.consignments import ConsignmentsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'consignments'
COMMAND = 'tender'
TITLE = '货运时窗'
INPUTS = {
    'shipment': 'str',
    'origin': 'str',
    'destination': 'str',
    'ready': 'int',
    'deadline': 'int',
    'load': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    shipment = check('shipment', body['shipment'], str)
    origin = check('origin', body['origin'], str)
    destination = check('destination', body['destination'], str)
    ready = check('ready', body['ready'], int)
    deadline = check('deadline', body['deadline'], int)
    load = check('load', body['load'], int)
    one = _u.one
    rows = _u.rows

    require(origin != destination and one('yards', origin) and one('yards', destination), 'bad_endpoints')
    require(0 <= ready < deadline and load > 0, 'bad_freight')
    require(not any((b['active'] and b['shipment'] == shipment for b in rows('holds'))), 'freight_locked')
    return _u.save(TABLE, {
        'shipment': shipment,
        'origin': origin,
        'destination': destination,
        'ready': ready,
        'deadline': deadline,
        'load': load,
    })
