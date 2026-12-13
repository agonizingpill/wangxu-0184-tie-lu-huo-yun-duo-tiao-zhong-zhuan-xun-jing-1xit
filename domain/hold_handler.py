"""联程留舱与释放。业务写入与关联状态变更共享一个事务。"""

from domain.holds import HoldsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'holds'
COMMAND = 'hold'
TITLE = '联程留舱与释放'
INPUTS = {
    'ticket': 'str',
    'journey': 'str',
    'active': 'bool',
}
OUTPUTS = ['shipment', 'segments', 'via', 'tonnes']


def apply(_u, body):
    shape(body, INPUTS)
    ticket = check('ticket', body['ticket'], str)
    journey = check('journey', body['journey'], str)
    active = check('active', body['active'], bool)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, ticket)
    if active:
        require(not old, 'ticket_exists')
        trip = one('journeys', journey)
        require(trip and trip['legs'], 'unreachable')
        shipment = trip['shipment']
        demand = one('consignments', shipment)
        require(trip['issue'] == demand['rev'], 'retender')
        require(not any((h['active'] and h['shipment'] == shipment for h in rows('holds'))), 'duplicate_booking')
        segments, via, tonnes = (trip['legs'], trip['via'], demand['load'])
        require(all((one('yards', y)['rev'] == trip['yard_revs'][y] for y in via)), 'yard_changed')
    else:
        require(old and old['active'] and (old['journey'] == journey), 'not_active')
        shipment, segments, via, tonnes = [old[k] for k in ('shipment', 'segments', 'via', 'tonnes')]
    for leg in segments:
        wagon = one('trains', leg)
        if active:
            require(wagon['rev'] == trip['timetable_revs'][leg], 'timetable_changed')
        wagon['held'] += tonnes if active else -tonnes
        require(0 <= wagon['held'] <= wagon['tonnes'], 'load_conflict')
        save('trains', wagon)
    return _u.save(TABLE, {
        'ticket': ticket,
        'journey': journey,
        'active': active,
        'shipment': shipment,
        'segments': segments,
        'via': via,
        'tonnes': tonnes,
    })
