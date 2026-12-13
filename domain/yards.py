"""站场换装的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class YardsRecord:
    yard: str
    dwell: int
    accepting: bool
    rev: int

    identity = 'yard'
    schema = """
CREATE TABLE IF NOT EXISTS "yards" (
    "yard" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("yard")) > 0),
    "dwell" INTEGER NOT NULL,
    "accepting" INTEGER NOT NULL CHECK("accepting" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.yard = check('yard', self.yard, str)
        self.dwell = check('dwell', self.dwell, int)
        self.accepting = check('accepting', self.accepting, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.yard, 'different_record')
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
            self.yard,
            self.dwell,
            self.accepting,
            self.rev,
        )
        db.execute('''
            INSERT INTO "yards" ("yard", "dwell", "accepting", "rev")
            VALUES (?, ?, ?, ?)
            ON CONFLICT("yard") DO UPDATE SET
                "dwell" = excluded."dwell",
                "accepting" = excluded."accepting",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            yard=row['yard'],
            dwell=row['dwell'],
            accepting=bool(row['accepting']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "yards" WHERE "yard" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "yards" ORDER BY "yard"')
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
        source = ' FROM "yards" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "yard" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
