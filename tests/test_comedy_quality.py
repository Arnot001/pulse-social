"""Headless regression checks for the experimental comedy writer and blind lab."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shorts import brain, lab


DRAFTS = [
    {"setup": "How was the night shift?", "punchline": "The vending machine got promoted."},
    {"setup": "Is the new boss approachable?", "punchline": "Only during the fire drill."},
    {"setup": "What did you put on the complaint form?", "punchline": "My notice period."},
]


class ComedyQualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.library = brain.Library(self.root / "library")

    def test_legacy_prompt_is_unchanged_and_candidate_is_opt_in(self):
        prompts = []

        def reply(prompt, schema, **kwargs):
            prompts.append(prompt)
            return DRAFTS

        with patch.object(brain, "ask", reply):
            args = ("night shift", "Deadpan", 8)
            self.assertEqual(brain.jokes(*args), brain.jokes(*args, quality=True))
        self.assertIn("respectively", prompts[0])
        self.assertIn("whichever comic mechanism", prompts[1])
        self.assertNotIn("respectively", prompts[1])

    def test_quality_still_blocks_repeated_endings(self):
        with patch.object(brain, "ask", return_value=DRAFTS):
            with self.assertRaises(ValueError):
                brain.jokes("work", "Deadpan", 8, blocked=[DRAFTS[0]["punchline"]],
                            quality=True)

    def test_unclassified_feedback_does_not_claim_a_mechanism(self):
        self.library.rate("work", "Deadpan", ("Setup", "Ending"), None, "Too predictable")
        guidance = self.library.guidance("work", "Deadpan")
        self.assertIn("last word", guidance)
        self.assertNotIn("unclassified", guidance)
        self.assertNotIn("literal interpretation", guidance)

    def test_paired_fixed_config_balanced_and_resume(self):
        calls = []

        def generate(topic, style, seconds, patterns, **kwargs):
            calls.append((topic, style, seconds, patterns, kwargs))
            return [(d["setup"], d["punchline"]) for d in DRAFTS]

        folder = self.root / "comparison"
        self.library.rate("work", "Deadpan", ("first", "blocked"), 0, "Shite")
        with patch.object(lab, "jokes", generate):
            lab.evaluate_quality(folder, self.library)
            self.assertEqual(len(calls), 20)
            rows = list(lab.comparisons(folder))
            self.assertEqual(len(rows), 10)
            self.assertEqual(sum(row["brain"] for _, row in rows), 5)
            self.assertEqual(len(lab.review_entries(rows)), 30)
            for a, b in zip(calls[::2], calls[1::2]):
                self.assertEqual(a[:4], b[:4])
                self.assertEqual(a[3], ())
                self.assertNotEqual(a[-1]["quality"], b[-1]["quality"])
                self.assertEqual({k: v for k, v in a[-1].items() if k != "quality"},
                                 {k: v for k, v in b[-1].items() if k != "quality"})
                self.assertIn("blocked", a[-1]["blocked"])
            # A new rating after partial completion may not change the frozen input.
            path, _ = rows[-1]
            path.unlink()
            self.library.rate("work", "Deadpan", ("new", "not in snapshot"), 1, "Shite")
            lab.evaluate_quality(folder, self.library)
            self.assertEqual(calls[-2:], calls[18:20])
            count = len(calls)
            lab.evaluate_quality(folder, self.library)
            self.assertEqual(len(calls), count)

    def test_votes_and_publishable_marks_are_independent_and_held_out(self):
        path = self.root / "pair-01.json"
        row = dict(topic="work", style="Deadpan", experiment=lab.QUALITY_EXPERIMENT,
                   brain=1, sets=[
                       [(f"{side} setup", f"{side} punchline {i}") for i in range(3)]
                       for side in "AB"])
        lab.record_vote(path, row, 0, 1, self.library, note="less predictable")
        lab.record_vote(path, row, 1, 0, self.library, publishable=[0, 1])
        stats = lab.review_summary(list(lab.comparisons(self.root)))
        self.assertEqual((stats["candidate"], stats["baseline"], stats["reviewed"]), (1, 1, 2))
        self.assertEqual((stats["candidate_publishable"], stats["baseline_publishable"]), (1, 1))
        self.assertEqual(row["review_notes"][0], "less predictable")
        self.assertEqual(row["publishable"][0], [])
        self.assertEqual(self.library.blocked(), [])
        with self.assertRaises(ValueError):
            lab.record_vote(path, row, 2, "neither", self.library, publishable=[1])
        lab.record_vote(path, row, 2, "neither", self.library, note="both contrived")
        self.assertEqual(self.library.blocked(), [])
        saved = json.loads(path.read_text(encoding="utf8"))
        self.assertEqual(saved["review_notes"][2], "both contrived")
        self.assertEqual(lab.review_summary(list(lab.comparisons(self.root)))["neither"], 1)

    def test_stale_window_cannot_replace_saved_feedback(self):
        path = self.root / "pair-01.json"
        row = dict(experiment=lab.QUALITY_EXPERIMENT, votes=[None]*3)
        stale = row.copy()
        note = "  Test fixture\nwith punctuation!  "
        lab.record_vote(path, row, 0, "tie", None, note=note)
        original = path.read_bytes()
        for state, index in ((stale, 1), (row, 0)):
            with self.assertRaises(ValueError):
                lab.record_vote(path, state, index, 0, None)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(json.loads(original)["review_notes"][0], note)

    def test_phase2_neither_still_records_rejections(self):
        path = self.root / "pair-01.json"
        row = dict(topic="work", style="Deadpan", brain=1,
                   sets=[[("A", "one"), ("B", "two"), ("C", "three")],
                         [("D", "four"), ("E", "five"), ("F", "six")]])
        lab.record_vote(path, row, 0, "neither", self.library)
        self.assertEqual(sorted(self.library.blocked()), ["four", "one"])

    def test_do_not_mix_phase2_and_phase3_run_folders(self):
        (self.root / "pair-01.json").write_text("{}", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "new folder"):
            lab.evaluate_quality(self.root, self.library)

    def test_model_change_cannot_resume_frozen_experiment(self):
        folder = self.root / "test"
        with patch.object(lab, "jokes", return_value=[("a", "b")] * 3):
            lab.evaluate_quality(folder, self.library)
        with patch.dict(lab.os.environ, PULSE_OLLAMA_MODEL="alternative"):
            with self.assertRaisesRegex(ValueError, "model changed"):
                lab.evaluate_quality(folder, self.library)

    def test_paired_retry_reuses_same_seed_on_both_sides(self):
        folder = self.root / "test"
        calls = []

        def generate(topic, style, seconds, patterns, **kwargs):
            calls.append((topic, kwargs["seed"], kwargs["quality"]))
            if len(calls) == 2:
                raise ValueError("wording check")
            return [("a", "b")] * 3

        with patch.object(lab, "jokes", generate):
            lab.evaluate_quality(folder, self.library)
        self.assertEqual(calls[0][:2], calls[1][:2])
        self.assertEqual(calls[2][:2], calls[3][:2])
        self.assertEqual(calls[2][1], calls[0][1] + 1000)
        self.assertEqual(calls[0][2], calls[2][2])


if __name__ == "__main__":
    unittest.main()
