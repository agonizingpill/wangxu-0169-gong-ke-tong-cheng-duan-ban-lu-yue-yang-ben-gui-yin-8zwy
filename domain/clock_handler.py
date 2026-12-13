"""班次签退追补。业务写入与关联状态变更共享一个事务。"""

from domain.attendance import AttendanceRecord as Model
from runtime.validation import require, shape, check

TABLE = 'attendance'
COMMAND = 'clock'
TITLE = '班次签退追补'
INPUTS = {
    'application': 'str',
    'clock_in': 'int',
    'clock_out': 'int',
    'received': 'int',
}
OUTPUTS = ['minutes', 'qualified']


def apply(_u, body):
    shape(body, INPUTS)
    application = check('application', body['application'], str)
    clock_in = check('clock_in', body['clock_in'], int)
    clock_out = check('clock_out', body['clock_out'], int)
    received = check('received', body['received'], int)
    one = _u.one
    save = _u.save
    old = _u.one(TABLE, application)
    a = one('applications', application)
    require(a, 'no_application')
    p = one('shifts', a['shift'])
    require(a['applied_at'] <= clock_in < clock_out <= received and clock_out > p['begins'] and (clock_in < p['ends']), 'clock_order')
    require(not old or received > old['received'], 'stale_clock')
    minutes = max(0, min(p['ends'], clock_out) - max(p['begins'], clock_in))
    qualified = minutes * 5 >= (p['ends'] - p['begins']) * 4
    y = one('samples', a['credited'])
    if y and y['label'] != 'pending':
        y['label'] = 'worked' if qualified else 'missed'
        y['watermark'] = max(y['watermark'], received)
        save('samples', y)
    return _u.save(TABLE, {
        'application': application,
        'clock_in': clock_in,
        'clock_out': clock_out,
        'received': received,
        'minutes': minutes,
        'qualified': qualified,
    })
