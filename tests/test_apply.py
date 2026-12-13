from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_apply_outcome(self):
        self.before(3)
        result = run(self.path, 'apply', {'application': 'a', 'worker': '林', 'shift': 'AM', 'applied_at': 20})
        for column, expected in {'credited': 'y'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'applications', 'a'))

    def test_applications_filter(self):
        self.before(4)
        items = query(self.path, 'applications', criteria={'application': 'a'})
        self.assertEqual(1, items['total'])
        self.assertEqual('a', items['items'][0]['application'])

    def test_apply_idempotent_retry(self):
        self.before(3)
        body = {'application': 'a', 'worker': '林', 'shift': 'AM', 'applied_at': 20}
        result = run(self.path, 'apply', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'apply', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_apply_stale_write(self):
        self.before(4)
        self.denied('apply', {'application': 'a', 'worker': '林', 'shift': 'AM', 'applied_at': 20}, 'outdated', expected=0)

    def test_applications_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'applications', 'a')
        versions = query(self.path, 'applications', 'a', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_application(self):
        self.before(3)
        body = {'application': 'a', 'worker': '林', 'shift': 'AM', 'applied_at': 20}
        del body['application']
        self.denied('apply', body, 'missing')

    def test_touch_clock_after_3(self):
        self.before(3)
        self.denied('apply', {'application': 'a', 'worker': '林', 'shift': 'AM', 'applied_at': 12}, 'touch_clock')

    def test_application_exists_after_4(self):
        self.before(4)
        self.denied('apply', {'application': 'b', 'worker': '林', 'shift': 'AM', 'applied_at': 25}, 'application_exists')
