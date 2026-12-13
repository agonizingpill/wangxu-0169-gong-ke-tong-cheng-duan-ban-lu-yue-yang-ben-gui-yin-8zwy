"""成熟样本封账的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class SamplesRecord:
    touch: str
    watermark: int
    shift: str
    label: str
    rev: int

    identity = 'touch'
    schema = """
CREATE TABLE IF NOT EXISTS "samples" (
    "touch" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("touch")) > 0),
    "watermark" INTEGER NOT NULL,
    "shift" TEXT NOT NULL CHECK(length(trim("shift")) > 0),
    "label" TEXT NOT NULL CHECK(length(trim("label")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.touch = check('touch', self.touch, str)
        self.watermark = check('watermark', self.watermark, int)
        self.shift = check('shift', self.shift, str)
        self.label = check('label', self.label, str)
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
            self.watermark,
            self.shift,
            self.label,
            self.rev,
        )
        db.execute('''
            INSERT INTO "samples" ("touch", "watermark", "shift", "label", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("touch") DO UPDATE SET
                "watermark" = excluded."watermark",
                "shift" = excluded."shift",
                "label" = excluded."label",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            touch=row['touch'],
            watermark=row['watermark'],
            shift=row['shift'],
            label=row['label'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "samples" WHERE "touch" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "samples" ORDER BY "touch"')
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
        source = ' FROM "samples" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "touch" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
