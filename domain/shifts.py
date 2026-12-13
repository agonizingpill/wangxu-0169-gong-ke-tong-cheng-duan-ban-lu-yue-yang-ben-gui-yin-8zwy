"""招募时段的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ShiftsRecord:
    shift: str
    trade: str
    city: str
    begins: int
    ends: int
    grace: int
    rev: int

    identity = 'shift'
    schema = """
CREATE TABLE IF NOT EXISTS "shifts" (
    "shift" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("shift")) > 0),
    "trade" TEXT NOT NULL CHECK(length(trim("trade")) > 0),
    "city" TEXT NOT NULL CHECK(length(trim("city")) > 0),
    "begins" INTEGER NOT NULL,
    "ends" INTEGER NOT NULL,
    "grace" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "shifts_trade" ON "shifts"("trade", "shift");
CREATE INDEX IF NOT EXISTS "shifts_city" ON "shifts"("city", "shift");
"""

    def __post_init__(self):
        self.shift = check('shift', self.shift, str)
        self.trade = check('trade', self.trade, str)
        self.city = check('city', self.city, str)
        self.begins = check('begins', self.begins, int)
        self.ends = check('ends', self.ends, int)
        self.grace = check('grace', self.grace, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.shift, 'different_record')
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
            self.shift,
            self.trade,
            self.city,
            self.begins,
            self.ends,
            self.grace,
            self.rev,
        )
        db.execute('''
            INSERT INTO "shifts" ("shift", "trade", "city", "begins", "ends", "grace", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("shift") DO UPDATE SET
                "trade" = excluded."trade",
                "city" = excluded."city",
                "begins" = excluded."begins",
                "ends" = excluded."ends",
                "grace" = excluded."grace",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            shift=row['shift'],
            trade=row['trade'],
            city=row['city'],
            begins=row['begins'],
            ends=row['ends'],
            grace=row['grace'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "shifts" WHERE "shift" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "shifts" ORDER BY "shift"')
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
        source = ' FROM "shifts" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "shift" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
