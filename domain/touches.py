"""岗位曝光预估的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class TouchesRecord:
    touch: str
    worker: str
    shift: str
    minute: int
    cvr: float
    support: int
    model_stamp: int
    rev: int

    identity = 'touch'
    schema = """
CREATE TABLE IF NOT EXISTS "touches" (
    "touch" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("touch")) > 0),
    "worker" TEXT NOT NULL CHECK(length(trim("worker")) > 0),
    "shift" TEXT NOT NULL CHECK(length(trim("shift")) > 0),
    "minute" INTEGER NOT NULL,
    "cvr" REAL NOT NULL,
    "support" INTEGER NOT NULL,
    "model_stamp" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "touches_worker" ON "touches"("worker", "touch");
CREATE INDEX IF NOT EXISTS "touches_shift" ON "touches"("shift", "touch");
"""

    def __post_init__(self):
        self.touch = check('touch', self.touch, str)
        self.worker = check('worker', self.worker, str)
        self.shift = check('shift', self.shift, str)
        self.minute = check('minute', self.minute, int)
        self.cvr = check('cvr', self.cvr, float)
        self.support = check('support', self.support, int)
        self.model_stamp = check('model_stamp', self.model_stamp, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.touch, 'different_record')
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
            self.touch,
            self.worker,
            self.shift,
            self.minute,
            self.cvr,
            self.support,
            self.model_stamp,
            self.rev,
        )
        db.execute('''
            INSERT INTO "touches" ("touch", "worker", "shift", "minute", "cvr", "support", "model_stamp", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("touch") DO UPDATE SET
                "worker" = excluded."worker",
                "shift" = excluded."shift",
                "minute" = excluded."minute",
                "cvr" = excluded."cvr",
                "support" = excluded."support",
                "model_stamp" = excluded."model_stamp",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            touch=row['touch'],
            worker=row['worker'],
            shift=row['shift'],
            minute=row['minute'],
            cvr=row['cvr'],
            support=row['support'],
            model_stamp=row['model_stamp'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "touches" WHERE "touch" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "touches" ORDER BY "touch"')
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
        source = ' FROM "touches" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "touch" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
