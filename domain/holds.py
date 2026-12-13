"""联程留舱与释放的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class HoldsRecord:
    ticket: str
    journey: str
    active: bool
    shipment: str
    segments: list
    via: list
    tonnes: int
    rev: int

    identity = 'ticket'
    schema = """
CREATE TABLE IF NOT EXISTS "holds" (
    "ticket" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("ticket")) > 0),
    "journey" TEXT NOT NULL CHECK(length(trim("journey")) > 0),
    "active" INTEGER NOT NULL CHECK("active" IN (0, 1)),
    "shipment" TEXT NOT NULL CHECK(length(trim("shipment")) > 0),
    "segments" TEXT NOT NULL CHECK(json_valid("segments") AND json_type("segments") = 'array'),
    "via" TEXT NOT NULL CHECK(json_valid("via") AND json_type("via") = 'array'),
    "tonnes" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "holds_journey" ON "holds"("journey", "ticket");
"""

    def __post_init__(self):
        self.ticket = check('ticket', self.ticket, str)
        self.journey = check('journey', self.journey, str)
        self.active = check('active', self.active, bool)
        self.shipment = check('shipment', self.shipment, str)
        self.segments = check('segments', self.segments, list)
        self.via = check('via', self.via, list)
        self.tonnes = check('tonnes', self.tonnes, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.ticket, 'different_record')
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
            self.ticket,
            self.journey,
            self.active,
            self.shipment,
            encode(self.segments),
            encode(self.via),
            self.tonnes,
            self.rev,
        )
        db.execute('''
            INSERT INTO "holds" ("ticket", "journey", "active", "shipment", "segments", "via", "tonnes", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("ticket") DO UPDATE SET
                "journey" = excluded."journey",
                "active" = excluded."active",
                "shipment" = excluded."shipment",
                "segments" = excluded."segments",
                "via" = excluded."via",
                "tonnes" = excluded."tonnes",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            ticket=row['ticket'],
            journey=row['journey'],
            active=bool(row['active']),
            shipment=row['shipment'],
            segments=decode(row['segments']),
            via=decode(row['via']),
            tonnes=row['tonnes'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "holds" WHERE "ticket" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "holds" ORDER BY "ticket"')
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
        source = ' FROM "holds" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "ticket" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
