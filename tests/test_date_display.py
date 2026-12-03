import csv
import io
import unittest

from app.annual import csv_bytes
from app.date_display import portuguese_date


class DateDisplayTests(unittest.TestCase):
    def test_calendar_display_and_timestamp_preserve_recorded_date(self):
        self.assertEqual(portuguese_date('2020-08-19'), '19/08/2020')
        self.assertEqual(portuguese_date('2024-02-29'), '29/02/2024')
        self.assertEqual(portuguese_date('2026-12-03T23:15:00+00:00', timestamp=True), '03/12/2026 23:15:00+00:00')
        for value in ('', 'forms', '2027-02-31'):
            self.assertEqual(portuguese_date(value), value)

    def test_csv_formats_date_columns_without_changing_records_or_text(self):
        record = {'birth_date':'1984-11-08','document_issued':'2020-08-19',
                  'paid_date':'2026-12-03','created_at':'2026-12-03T12:30:00+00:00',
                  'reference':'2026-12-03','notes':'=1+1'}
        raw = csv_bytes([record], list(record))
        row = next(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), delimiter=';'))
        self.assertEqual(row['birth_date'], '08/11/1984')
        self.assertEqual(row['document_issued'], '19/08/2020')
        self.assertEqual(row['paid_date'], '03/12/2026')
        self.assertEqual(row['created_at'], '03/12/2026 12:30:00+00:00')
        self.assertEqual(row['reference'], '2026-12-03')
        self.assertEqual(row['notes'], "'=1+1")
        self.assertEqual(record['birth_date'], '1984-11-08')
