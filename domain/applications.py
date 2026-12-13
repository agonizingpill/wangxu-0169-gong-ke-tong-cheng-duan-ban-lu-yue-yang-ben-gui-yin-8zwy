"""末触点绑定的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ApplicationsRecord:
    application: str
    worker: str
    shift: str
    applied_at: int
    credited: str
    rev: int

    identity = 'application'
    schema = """
CREATE TABLE IF NOT EXISTS "applications" (
    "application" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("application")) > 0),
    "worker" TEXT NOT NULL CHECK(length(trim("worker")) > 0),
    "shift" TEXT NOT NULL CHECK(length(trim("shift")) > 0),
    "applied_at" INTEGER NOT NULL,
    "credited" TEXT NOT NULL CHECK(length(trim("credited")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "applications_worker" ON "applications"("worker", "application");
CREATE INDEX IF NOT EXISTS "applications_shift" ON "applications"("shift", "application");
"""

    def __post_init__(self):
        self.application = check('application', self.application, str)
        self.worker = check('worker', self.worker, str)
        self.shift = check('shift', self.shift, str)
        self.applied_at = check('applied_at', self.applied_at, int)
        self.credited = check('credited', self.credited, str)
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
            self.worker,
            self.shift,
            self.applied_at,
            self.credited,
            self.rev,
        )
        db.execute('''
            INSERT INTO "applications" ("application", "worker", "shift", "applied_at", "credited", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("application") DO UPDATE SET
                "worker" = excluded."worker",
                "shift" = excluded."shift",
                "applied_at" = excluded."applied_at",
                "credited" = excluded."credited",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            application=row['application'],
            worker=row['worker'],
            shift=row['shift'],
            applied_at=row['applied_at'],
            credited=row['credited'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "applications" WHERE "application" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "applications" ORDER BY "application"')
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
        source = ' FROM "applications" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "application" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
