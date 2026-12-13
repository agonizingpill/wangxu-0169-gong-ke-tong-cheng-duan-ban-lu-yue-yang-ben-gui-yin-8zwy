"""岗位曝光预估。业务写入与关联状态变更共享一个事务。"""

from domain.touches import TouchesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'touches'
COMMAND = 'display'
TITLE = '岗位曝光预估'
INPUTS = {
    'touch': 'str',
    'worker': 'str',
    'shift': 'str',
    'minute': 'int',
}
OUTPUTS = ['cvr', 'support', 'model_stamp']


def apply(_u, body):
    shape(body, INPUTS)
    touch = check('touch', body['touch'], str)
    worker = check('worker', body['worker'], str)
    shift = check('shift', body['shift'], str)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, touch)
    p = one('shifts', shift)
    require(p and 0 <= minute < p['begins'], 'closed_shift')
    require(not old, 'duplicate_touch')
    for other in rows('touches'):
        if other['shift'] == shift and other['worker'] == worker:
            require(minute > other['minute'], 'touch_order')
    for a in rows('applications'):
        require((a['worker'], a['shift']) != (worker, shift), 'already_applied')
    cohort = []
    for y in rows('samples'):
        src = one('shifts', y['shift'])
        if src['trade'] != p['trade'] or src['city'] != p['city']:
            continue
        if y['watermark'] <= minute and y['label'] in ('worked', 'missed'):
            cohort.append(y)
    support = len(cohort)
    model_stamp = sum((y['rev'] for y in cohort))
    cvr = round((1 + sum((y['label'] == 'worked' for y in cohort))) / (4 + support), 6)
    return _u.save(TABLE, {
        'touch': touch,
        'worker': worker,
        'shift': shift,
        'minute': minute,
        'cvr': cvr,
        'support': support,
        'model_stamp': model_stamp,
    })
