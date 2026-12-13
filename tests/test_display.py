from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_display_outcome(self):
        self.before(1)
        result = run(self.path, 'display', {'touch': 'x', 'worker': '林', 'shift': 'AM', 'minute': 10})
        for column, expected in {'cvr': 0.25}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'touches', 'x'))

    def test_touches_filter(self):
        self.before(2)
        items = query(self.path, 'touches', criteria={'touch': 'x'})
        self.assertEqual(1, items['total'])
        self.assertEqual('x', items['items'][0]['touch'])

    def test_display_idempotent_retry(self):
        self.before(1)
        body = {'touch': 'x', 'worker': '林', 'shift': 'AM', 'minute': 10}
        result = run(self.path, 'display', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'display', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_display_stale_write(self):
        self.before(2)
        self.denied('display', {'touch': 'x', 'worker': '林', 'shift': 'AM', 'minute': 10}, 'outdated', expected=0)

    def test_touches_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'touches', 'x')
        versions = query(self.path, 'touches', 'x', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_touch(self):
        self.before(1)
        body = {'touch': 'x', 'worker': '林', 'shift': 'AM', 'minute': 10}
        del body['touch']
        self.denied('display', body, 'missing')

    def test_closed_shift_after_1(self):
        self.before(1)
        self.denied('display', {'touch': 'u', 'worker': '王', 'shift': 'AM', 'minute': 60}, 'closed_shift')

    def test_touch_order_after_3(self):
        self.before(3)
        self.denied('display', {'touch': 'h', 'worker': '林', 'shift': 'AM', 'minute': 10}, 'touch_order')

    def test_already_applied_after_4(self):
        self.before(4)
        self.denied('display', {'touch': 'z', 'worker': '林', 'shift': 'AM', 'minute': 25}, 'already_applied')
