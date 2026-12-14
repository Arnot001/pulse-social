import unittest
from collections import Counter
from datetime import date,datetime,timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from platforms.youtube.timing import Store,plan,parse_time,slot_for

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
