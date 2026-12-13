"""货运时窗的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ConsignmentsRecord:
    shipment: str
    origin: str
    destination: str
    ready: int
    deadline: int
    load: int
    rev: int

    identity = 'shipment'
    schema = """
CREATE TABLE IF NOT EXISTS "consignments" (
    "shipment" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("shipment")) > 0),
    "origin" TEXT NOT NULL CHECK(length(trim("origin")) > 0),
    "destination" TEXT NOT NULL CHECK(length(trim("destination")) > 0),
    "ready" INTEGER NOT NULL,
    "deadline" INTEGER NOT NULL,
    "load" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "consignments_origin" ON "consignments"("origin", "shipment");
CREATE INDEX IF NOT EXISTS "consignments_destination" ON "consignments"("destination", "shipment");
"""

    def __post_init__(self):
        self.shipment = check('shipment', self.shipment, str)
        self.origin = check('origin', self.origin, str)
        self.destination = check('destination', self.destination, str)
        self.ready = check('ready', self.ready, int)
        self.deadline = check('deadline', self.deadline, int)
        self.load = check('load', self.load, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.shipment, 'different_record')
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
            self.shipment,
            self.origin,
            self.destination,
            self.ready,
            self.deadline,
            self.load,
            self.rev,
        )
        db.execute('''
            INSERT INTO "consignments" ("shipment", "origin", "destination", "ready", "deadline", "load", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("shipment") DO UPDATE SET
                "origin" = excluded."origin",
                "destination" = excluded."destination",
                "ready" = excluded."ready",
                "deadline" = excluded."deadline",
                "load" = excluded."load",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            shipment=row['shipment'],
            origin=row['origin'],
            destination=row['destination'],
            ready=row['ready'],
            deadline=row['deadline'],
            load=row['load'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "consignments" WHERE "shipment" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "consignments" ORDER BY "shipment"')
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
        source = ' FROM "consignments" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "shipment" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
