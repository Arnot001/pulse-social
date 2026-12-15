import unittest
from collections import Counter
from datetime import date,datetime,timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from platforms.youtube.timing import Store,plan,parse_time,slot_for,pilot_week,upload_patterns
from platforms.youtube.monitor import Video

class TimingTests(unittest.TestCase):
    def test_balanced_plan(self):
        rows=plan(date(2026,12,15),28)
        self.assertEqual(len(rows),56)
        self.assertEqual(set(Counter(s for _,s in rows).values()),{8})
        self.assertEqual(len(set(rows)),56)
    def test_dst(self):
        self.assertEqual(slot_for(parse_time('2026-07-10T17:00+00:00')),'18:00')
        self.assertEqual(slot_for(parse_time('2026-12-10T18:00+00:00')),'18:00')
        self.assertIsNone(slot_for(parse_time('2026-12-10T15:00+00:00')))
    def test_offset_required(self):
        with self.assertRaises(ValueError): parse_time('2026-12-10T18:00')
    def test_seven_day_pilot_two_fixed_uk_slots(self):
        rows = pilot_week(date(2026, 12, 16))
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows[0], (date(2026, 12, 16), '12:00'))
        self.assertEqual(rows[-1], (date(2026, 12, 22), '18:00'))
        self.assertEqual({slot for _, slot in rows}, {'12:00', '18:00'})

    def test_upload_patterns_uk_dst_exact_minute_and_deduplication(self):
        def video(identifier, published):
            return Video(identifier, 'Test', published, '1', '0', '0')
        records = [
            ('Meme One', '@one', video('v1', '2026-12-03T12:00:00Z'), False),
            ('Meme One', '@one', video('v1', '2026-12-03T12:00:00Z'), True),
            ('Meme One', '@one', video('v2', '2026-07-03T11:00:00Z'), False),
            ('Meme One', '@one', video('v3', '2026-07-04T11:30:00Z'), False),
            ('Meme One', '@one', video('v4', 'no date'), False),
            ('Meme Two', '@two', video('v5', '2026-12-03T18:03:00Z'), False),
        ]
        patterns = upload_patterns(records)
        one = next(r for r in patterns if r['channel'] == 'Meme One')
        self.assertEqual(one['uploads'], 3)
        self.assertEqual((one['on_hour'], one['on_half_hour']), (2, 1))
        self.assertEqual((one['top_uk'], one['top_uk_count']), ('12:00', 2))
        self.assertEqual(one['top_utc_count'], 1)  # UK BST/GMT differs
        two = next(r for r in patterns if r['channel'] == 'Meme Two')
        self.assertEqual((two['on_hour'], two['on_half_hour']), (0, 0))
        self.assertEqual(two['top_uk'], '18:03')

    def test_ledger(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'timing.db'; s=Store(path)
            s.add('test','2025-12-10T18:00+00:00',9)
            row=s.rows()[0][0]
            with self.assertRaises(ValueError): s.record(row,'2025-12-12T18:00+00:00',10)
            s.record(row,'2025-12-11T18:00+00:00',100)
            s.close(); s=Store(path)
            self.assertIn(('18:00',1,100),s.summary())
            s.delete(row); self.assertFalse(s.rows()); s.close()
