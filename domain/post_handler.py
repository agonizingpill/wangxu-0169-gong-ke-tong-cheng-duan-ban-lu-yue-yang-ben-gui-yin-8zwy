"""招募时段。业务写入与关联状态变更共享一个事务。"""

from domain.shifts import ShiftsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'shifts'
COMMAND = 'post'
TITLE = '招募时段'
INPUTS = {
    'shift': 'str',
    'trade': 'str',
    'city': 'str',
    'begins': 'int',
    'ends': 'int',
    'grace': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    shift = check('shift', body['shift'], str)
    trade = check('trade', body['trade'], str)
    city = check('city', body['city'], str)
    begins = check('begins', body['begins'], int)
    ends = check('ends', body['ends'], int)
    grace = check('grace', body['grace'], int)
    rows = _u.rows
    old = _u.one(TABLE, shift)
    require(0 < begins < ends and 0 <= grace <= 1440, 'bad_shift')
    require(ends - begins <= 720, 'not_short_shift')
    if old:
        require(not any((t['shift'] == shift for t in rows('touches'))), 'already_exposed')
    return _u.save(TABLE, {
        'shift': shift,
        'trade': trade,
        'city': city,
        'begins': begins,
        'ends': ends,
        'grace': grace,
    })
