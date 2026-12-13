from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_mature_outcome(self):
        self.before(5)
        result = run(self.path, 'mature', {'touch': 'x', 'watermark': 180})
        for column, expected in {'label': 'missed'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'samples', 'x'))

    def test_samples_filter(self):
        self.before(6)
        items = query(self.path, 'samples', criteria={'touch': 'x'})
        self.assertEqual(1, items['total'])
        self.assertEqual('x', items['items'][0]['touch'])

    def test_mature_idempotent_retry(self):
        self.before(5)
        body = {'touch': 'x', 'watermark': 180}
        result = run(self.path, 'mature', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'mature', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_mature_stale_write(self):
        self.before(6)
        self.denied('mature', {'touch': 'x', 'watermark': 180}, 'outdated', expected=0)

    def test_samples_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'samples', 'x')
        versions = query(self.path, 'samples', 'x', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_touch(self):
        self.before(5)
        body = {'touch': 'x', 'watermark': 180}
        del body['touch']
        self.denied('mature', body, 'missing')

    def test_watermark_regression_after_8(self):
        self.before(8)
        self.denied('mature', {'touch': 'y', 'watermark': 178}, 'watermark_regression')

    def test_watermark_regression_after_9(self):
        self.before(9)
        self.denied('mature', {'touch': 'y', 'watermark': 190}, 'watermark_regression')
