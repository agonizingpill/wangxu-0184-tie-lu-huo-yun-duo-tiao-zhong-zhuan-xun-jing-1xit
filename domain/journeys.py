"""时刻图寻径的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class JourneysRecord:
    journey: str
    shipment: str
    legs: list
    via: list
    eta: int
    timetable_revs: dict
    yard_revs: dict
    issue: int
    rev: int

    identity = 'journey'
    schema = """
CREATE TABLE IF NOT EXISTS "journeys" (
    "journey" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("journey")) > 0),
    "shipment" TEXT NOT NULL CHECK(length(trim("shipment")) > 0),
    "legs" TEXT NOT NULL CHECK(json_valid("legs") AND json_type("legs") = 'array'),
    "via" TEXT NOT NULL CHECK(json_valid("via") AND json_type("via") = 'array'),
    "eta" INTEGER NOT NULL,
    "timetable_revs" TEXT NOT NULL CHECK(json_valid("timetable_revs") AND json_type("timetable_revs") = 'object'),
    "yard_revs" TEXT NOT NULL CHECK(json_valid("yard_revs") AND json_type("yard_revs") = 'object'),
    "issue" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "journeys_shipment" ON "journeys"("shipment", "journey");
"""

    def __post_init__(self):
        self.journey = check('journey', self.journey, str)
        self.shipment = check('shipment', self.shipment, str)
        self.legs = check('legs', self.legs, list)
        self.via = check('via', self.via, list)
        self.eta = check('eta', self.eta, int)
        self.timetable_revs = check('timetable_revs', self.timetable_revs, dict)
        self.yard_revs = check('yard_revs', self.yard_revs, dict)
        self.issue = check('issue', self.issue, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.journey, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.journey,
            self.shipment,
            encode(self.legs),
            encode(self.via),
            self.eta,
            encode(self.timetable_revs),
            encode(self.yard_revs),
            self.issue,
            self.rev,
        )
        db.execute('''
            INSERT INTO "journeys" ("journey", "shipment", "legs", "via", "eta", "timetable_revs", "yard_revs", "issue", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("journey") DO UPDATE SET
                "shipment" = excluded."shipment",
                "legs" = excluded."legs",
                "via" = excluded."via",
                "eta" = excluded."eta",
                "timetable_revs" = excluded."timetable_revs",
                "yard_revs" = excluded."yard_revs",
                "issue" = excluded."issue",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            journey=row['journey'],
            shipment=row['shipment'],
            legs=decode(row['legs']),
            via=decode(row['via']),
            eta=row['eta'],
            timetable_revs=decode(row['timetable_revs']),
            yard_revs=decode(row['yard_revs']),
            issue=row['issue'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "journeys" WHERE "journey" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "journeys" ORDER BY "journey"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "journeys" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "journey" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
