"""末触点绑定。业务写入与关联状态变更共享一个事务。"""

from domain.applications import ApplicationsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'applications'
COMMAND = 'apply'
TITLE = '末触点绑定'
INPUTS = {
    'application': 'str',
    'worker': 'str',
    'shift': 'str',
    'applied_at': 'int',
}
OUTPUTS = ['credited']


def apply(_u, body):
    shape(body, INPUTS)
    application = check('application', body['application'], str)
    worker = check('worker', body['worker'], str)
    shift = check('shift', body['shift'], str)
    applied_at = check('applied_at', body['applied_at'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, application)
    p = one('shifts', shift)
    require(p and applied_at < p['begins'], 'too_late')
    require(not old and (not any((a['worker'] == worker and a['shift'] == shift for a in rows('applications')))), 'application_exists')
    seen = [t for t in rows('touches') if t['worker'] == worker and t['shift'] == shift]
    require(seen and max((t['minute'] for t in seen)) <= applied_at, 'touch_clock')
    require(not any((one('samples', t['touch']) for t in seen)), 'cohort_sealed')
    credited = max(((t['minute'], t['touch']) for t in seen))[1]
    return _u.save(TABLE, {
        'application': application,
        'worker': worker,
        'shift': shift,
        'applied_at': applied_at,
        'credited': credited,
    })
