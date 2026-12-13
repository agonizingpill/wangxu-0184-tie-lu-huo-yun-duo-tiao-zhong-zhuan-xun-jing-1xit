"""区段运能的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class TrainsRecord:
    train: str
    departure: str
    arrival: str
    start_min: int
    end_min: int
    tonnes: int
    held: int
    rev: int

    identity = 'train'
    schema = """
CREATE TABLE IF NOT EXISTS "trains" (
    "train" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("train")) > 0),
    "departure" TEXT NOT NULL CHECK(length(trim("departure")) > 0),
    "arrival" TEXT NOT NULL CHECK(length(trim("arrival")) > 0),
    "start_min" INTEGER NOT NULL,
    "end_min" INTEGER NOT NULL,
    "tonnes" INTEGER NOT NULL,
    "held" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "trains_departure" ON "trains"("departure", "train");
CREATE INDEX IF NOT EXISTS "trains_arrival" ON "trains"("arrival", "train");
"""

    def __post_init__(self):
        self.train = check('train', self.train, str)
        self.departure = check('departure', self.departure, str)
        self.arrival = check('arrival', self.arrival, str)
        self.start_min = check('start_min', self.start_min, int)
        self.end_min = check('end_min', self.end_min, int)
        self.tonnes = check('tonnes', self.tonnes, int)
        self.held = check('held', self.held, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.train, 'different_record')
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
            self.train,
            self.departure,
            self.arrival,
            self.start_min,
            self.end_min,
            self.tonnes,
            self.held,
            self.rev,
        )
        db.execute('''
            INSERT INTO "trains" ("train", "departure", "arrival", "start_min", "end_min", "tonnes", "held", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("train") DO UPDATE SET
                "departure" = excluded."departure",
                "arrival" = excluded."arrival",
                "start_min" = excluded."start_min",
                "end_min" = excluded."end_min",
                "tonnes" = excluded."tonnes",
                "held" = excluded."held",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            train=row['train'],
            departure=row['departure'],
            arrival=row['arrival'],
            start_min=row['start_min'],
            end_min=row['end_min'],
            tonnes=row['tonnes'],
            held=row['held'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "trains" WHERE "train" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "trains" ORDER BY "train"')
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
        source = ' FROM "trains" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "train" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
