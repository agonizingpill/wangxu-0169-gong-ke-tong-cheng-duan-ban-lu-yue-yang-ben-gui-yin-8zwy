"""成熟样本封账。业务写入与关联状态变更共享一个事务。"""

from domain.samples import SamplesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'samples'
COMMAND = 'mature'
TITLE = '成熟样本封账'
INPUTS = {
    'touch': 'str',
    'watermark': 'int',
}
OUTPUTS = ['shift', 'label']


def apply(_u, body):
    shape(body, INPUTS)
    touch = check('touch', body['touch'], str)
    watermark = check('watermark', body['watermark'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, touch)
    t = one('touches', touch)
    require(t and watermark >= t['minute'], 'no_exposure')
    require(not old or watermark > old['watermark'], 'watermark_regression')
    shift = t['shift']
    p = one('shifts', shift)
    label = 'pending'
    if watermark >= p['ends'] + p['grace']:
        label = 'missed'
        for a in rows('applications'):
            if a['credited'] == touch:
                c = one('attendance', a['application'])
                if c and c['received'] <= watermark and c['qualified']:
                    label = 'worked'
    return _u.save(TABLE, {
        'touch': touch,
        'watermark': watermark,
        'shift': shift,
        'label': label,
    })
