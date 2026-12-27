"""Phase 4 checks: references are education, never votes or publication approvals."""
import json
import sqlite3
import tkinter as tk

from PIL import Image
from shorts import brain, lab, references, reference_trial, studio

DRAFTS = [
    dict(setup="They promised a quick answer", punchline="The hold music got promoted"),
    dict(setup="Our team has a new policy", punchline="The forms need their own forms"),
    dict(setup="Management promised flexible hours", punchline="They bend around unpaid overtime"),
]

def test_eight_searchable_educational_references_do_not_touch_feedback(tmp_path):
    lib = brain.Library(tmp_path)
    lib.rate("work", "Deadpan", ("old setup", "old ending"), None, "Shite")
    with sqlite3.connect(lib.db) as db:
        before = db.execute("select * from joke_feedback").fetchall()
    all_refs = lib.reference_records()
    assert len(all_refs) == 8 and len({r["id"] for r in all_refs}) == 8
    assert all(r["rating"] is None and r["kind"] == "educational_reference" for r in all_refs)
    assert lib.reference_records("literal interpretation")
    assert not lib.reference_records("nonexistent")
    assert not lib.records() and not lib.patterns()
    with sqlite3.connect(lib.db) as db:
        assert db.execute("select * from joke_feedback").fetchall() == before

def test_retrieval_prefers_observed_media_and_sends_only_abstract_lessons(monkeypatch):
    results = references.retrieve("work", "Deadpan", "repeated motion exaggerated habit")
    assert 1 <= len(results) <= 2 and results[0]["id"] == "001-003"
    assert references.retrieve("xylophone", "unrelated", "unrelated") == []
    captured = []
    monkeypatch.setattr(brain, "ask", lambda prompt, schema, **kw: captured.append(prompt) or DRAFTS)
    context = "A repeated motion, no dialogue"
    assert len(brain.jokes("work", "Deadpan", 8, quality=True, media_context=context,
                           reference_lessons=references.lessons(results))) == 3
    assert context in captured[0]
    for r in results:
        assert r["lesson"] in captured[0]
        assert r["caption"] not in captured[0]
        assert r["visual"] not in captured[0]
        assert r["payoff"] not in captured[0]

def test_phase4_paired_trial_is_frozen_and_votes_held_out(tmp_path, monkeypatch):
    lib = brain.Library(tmp_path / "db")
    folder = tmp_path / "trial"
    calls = []
    def fake(*args, **kwargs):
        calls.append((args, kwargs))
        return [(d["setup"],d["punchline"]) for d in DRAFTS]
    monkeypatch.setattr(lab, "jokes", fake)
    monkeypatch.setenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    reference_trial.evaluate(folder, lib)
    rows = list(lab.comparisons(folder))
    assert len(rows) == 2 and len(lab.review_entries(rows)) == 6
    assert len(calls) == 4 and {r["brain"] for _,r in rows} == {0,1}
    for (a, b), (_, row) in zip(zip(calls[::2],calls[1::2]), rows):
        assert a[0] == b[0] and a[1]["quality"] is b[1]["quality"] is True
        assert {k:v for k,v in a[1].items() if k!="reference_lessons"} == {k:v for k,v in b[1].items() if k!="reference_lessons"}
        assert bool(a[1]["reference_lessons"]) != bool(b[1]["reference_lessons"])
        with Image.open(folder / row["media_file"]) as im:
            assert im.n_frames > 2
    path, row = rows[0]
    stale = row.copy()
    lab.record_vote(path, row, 0, "neither", lib, note="Both weak")
    assert lib.blocked() == []
    import pytest
    with pytest.raises(ValueError):
        lab.record_vote(path, stale, 1, 0, lib)
    reference_trial.evaluate(folder, lib)
    assert len(calls) == 4
    assert json.loads(path.read_text(encoding="utf8"))["review_notes"][0] == "Both weak"

def test_reference_dialog_is_read_only_and_blind_shows_source(tmp_path, monkeypatch):
    lib = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: lib)
    monkeypatch.setenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.setattr(lab, "jokes", lambda *a, **kw: [(d["setup"], d["punchline"]) for d in DRAFTS])
    reference_trial.evaluate(tmp_path / "trial", lib)
    root=tk.Tk()
    root.withdraw()
    try:
        win=studio.Studio(root)
        win.show_educational_references()
        win.update()
        viewer = next(w for w in win.educational_window.winfo_children() if isinstance(w,tk.Text))
        assert viewer.cget("state") == "disabled"
        assert "Waiting to prank dad" in viewer.get("1.0","end")
        assert not win.reference_assist.get()
        win.blind(tmp_path / "trial")
        win.update()
        assert any(isinstance(w,tk.Button) and w.cget("text")=="View source clip" for w in win.blind_window.winfo_children())
        assert all(v is None for *_,v in lab.review_entries(lab.comparisons(tmp_path / "trial")))
    finally:
        root.destroy()
