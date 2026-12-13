"""班次签退追补的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class AttendanceRecord:
    application: str
    clock_in: int
    clock_out: int
    received: int
    minutes: int
    qualified: bool
    rev: int

    identity = 'application'
    schema = """
CREATE TABLE IF NOT EXISTS "attendance" (
    "application" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("application")) > 0),
    "clock_in" INTEGER NOT NULL,
    "clock_out" INTEGER NOT NULL,
    "received" INTEGER NOT NULL,
    "minutes" INTEGER NOT NULL,
    "qualified" INTEGER NOT NULL CHECK("qualified" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.application = check('application', self.application, str)
        self.clock_in = check('clock_in', self.clock_in, int)
        self.clock_out = check('clock_out', self.clock_out, int)
        self.received = check('received', self.received, int)
        self.minutes = check('minutes', self.minutes, int)
        self.qualified = check('qualified', self.qualified, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.application, 'different_record')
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
            self.application,
            self.clock_in,
            self.clock_out,
            self.received,
            self.minutes,
            self.qualified,
            self.rev,
        )
        db.execute('''
            INSERT INTO "attendance" ("application", "clock_in", "clock_out", "received", "minutes", "qualified", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("application") DO UPDATE SET
                "clock_in" = excluded."clock_in",
                "clock_out" = excluded."clock_out",
                "received" = excluded."received",
                "minutes" = excluded."minutes",
                "qualified" = excluded."qualified",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            application=row['application'],
            clock_in=row['clock_in'],
            clock_out=row['clock_out'],
            received=row['received'],
            minutes=row['minutes'],
            qualified=bool(row['qualified']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "attendance" WHERE "application" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "attendance" ORDER BY "application"')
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
        source = ' FROM "attendance" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "application" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
