from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_clock_outcome(self):
        self.before(8)
        result = run(self.path, 'clock', {'application': 'a', 'clock_in': 65, 'clock_out': 155, 'received': 200})
        for column, expected in {'qualified': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'attendance', 'a'))

    def test_attendance_filter(self):
        self.before(9)
        items = query(self.path, 'attendance', criteria={'application': 'a'})
        self.assertEqual(1, items['total'])
        self.assertEqual('a', items['items'][0]['application'])

    def test_clock_idempotent_retry(self):
        self.before(8)
        body = {'application': 'a', 'clock_in': 65, 'clock_out': 155, 'received': 200}
        result = run(self.path, 'clock', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'clock', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_clock_stale_write(self):
        self.before(9)
        self.denied('clock', {'application': 'a', 'clock_in': 65, 'clock_out': 155, 'received': 200}, 'outdated', expected=0)

    def test_attendance_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'attendance', 'a')
        versions = query(self.path, 'attendance', 'a', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_application(self):
        self.before(8)
        body = {'application': 'a', 'clock_in': 65, 'clock_out': 155, 'received': 200}
        del body['application']
        self.denied('clock', body, 'missing')

    def test_clock_order_after_4(self):
        self.before(4)
        self.denied('clock', {'application': 'a', 'clock_in': 10, 'clock_out': 155, 'received': 200}, 'clock_order')

    def test_stale_clock_after_9(self):
        self.before(9)
        self.denied('clock', {'application': 'a', 'clock_in': 64, 'clock_out': 156, 'received': 199}, 'stale_clock')
