"""时刻图寻径。业务写入与关联状态变更共享一个事务。"""

from domain.journeys import JourneysRecord as Model
from runtime.validation import require, shape, check

TABLE = 'journeys'
COMMAND = 'route'
TITLE = '时刻图寻径'
INPUTS = {
    'journey': 'str',
    'shipment': 'str',
}
OUTPUTS = ['legs', 'via', 'eta', 'timetable_revs', 'yard_revs', 'issue']


def apply(_u, body):
    shape(body, INPUTS)
    journey = check('journey', body['journey'], str)
    shipment = check('shipment', body['shipment'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, journey)
    freight = one('consignments', shipment)
    require(freight, 'unknown_shipment')
    require(not any((h['shipment'] == shipment and h['active'] for h in rows('holds'))), 'already_routed')
    require(not old or old['shipment'] == shipment, 'journey_reused')
    issue = freight['rev']
    network = {y['yard']: y for y in rows('yards') if y['accepting']}
    origin = freight['origin']
    best = {origin: (freight['ready'], [], [origin])}
    for wagon in sorted(rows('trains'), key=lambda w: w['start_min']):
        src, dst = (wagon['departure'], wagon['arrival'])
        if src not in network or dst not in network or src not in best:
            continue
        if wagon['tonnes'] - wagon['held'] < freight['load'] or wagon['end_min'] > freight['deadline']:
            continue
        previous, path, stops = best[src]
        departure_min = previous + (network[src]['dwell'] if path else 0)
        if departure_min <= wagon['start_min'] and (dst not in best or best[dst][0] > wagon['end_min']):
            best[dst] = (wagon['end_min'], path + [wagon['train']], stops + [dst])
    eta, legs, via = best.get(freight['destination'], (-1, [], []))
    timetable_revs = {t: one('trains', t)['rev'] for t in legs}
    yard_revs = {y: network[y]['rev'] for y in via}
    return _u.save(TABLE, {
        'journey': journey,
        'shipment': shipment,
        'legs': legs,
        'via': via,
        'eta': eta,
        'timetable_revs': timetable_revs,
        'yard_revs': yard_revs,
        'issue': issue,
    })
