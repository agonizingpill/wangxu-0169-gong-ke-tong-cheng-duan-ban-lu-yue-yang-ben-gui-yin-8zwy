from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_post_outcome(self):
        self.before(0)
        result = run(self.path, 'post', {'shift': 'AM', 'trade': '布展', 'city': '湖城', 'begins': 60, 'ends': 160, 'grace': 20})
        for column, expected in {'ends': 160}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'shifts', 'AM'))

    def test_shifts_filter(self):
        self.before(1)
        items = query(self.path, 'shifts', criteria={'shift': 'AM'})
        self.assertEqual(1, items['total'])
        self.assertEqual('AM', items['items'][0]['shift'])

    def test_post_idempotent_retry(self):
        self.before(0)
        body = {'shift': 'AM', 'trade': '布展', 'city': '湖城', 'begins': 60, 'ends': 160, 'grace': 20}
        result = run(self.path, 'post', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'post', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_post_stale_write(self):
        self.before(1)
        self.denied('post', {'shift': 'AM', 'trade': '布展', 'city': '湖城', 'begins': 60, 'ends': 160, 'grace': 20}, 'outdated', expected=0)

    def test_shifts_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'shifts', 'AM')
        versions = query(self.path, 'shifts', 'AM', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_shift(self):
        self.before(0)
        body = {'shift': 'AM', 'trade': '布展', 'city': '湖城', 'begins': 60, 'ends': 160, 'grace': 20}
        del body['shift']
        self.denied('post', body, 'missing')

    def test_already_exposed_after_2(self):
        self.before(2)
        self.denied('post', {'shift': 'AM', 'trade': '布展', 'city': '湖城', 'begins': 65, 'ends': 160, 'grace': 20}, 'already_exposed')
