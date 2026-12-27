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


def test_full_trial_independent_and_complete(tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    lib = brain.Library(tmp_path / "library")
    folder = tmp_path / "new"
    calls = []

    def generate(*args, **kw):
        calls.append((args, kw))
        return [(d["setup"], d["punchline"]) for d in DRAFTS]

    monkeypatch.setattr(lab, "jokes", generate)
    reference_trial.evaluate(folder, lib, full=True)
    rows = list(lab.comparisons(folder))
    assert len(calls) == 20 and len(lab.review_entries(rows)) == 30
    topics = {r["topic"] for _, r in rows}
    assert len(topics) == 10
    assert topics.isdisjoint(
        lab.TOPICS
        + list(lab.QUALITY_TOPICS)
        + [r["topic"] for r in reference_trial.TOPICS]
    )
    assert sum(r["brain"] for _, r in rows) == 5
    for left, right in zip(calls[::2], calls[1::2]):
        assert left[0] == right[0] and left[1]["quality"] and left[1]["media_context"]
        assert bool(left[1].pop("reference_lessons")) != bool(
            right[1].pop("reference_lessons")
        )
        assert left[1] == right[1]
    path, row = rows[0]
    lab.record_vote(path, row, 0, "neither", lib, note="test note")
    saved = path.read_bytes()
    reference_trial.evaluate(folder, lib, full=True)
    assert path.read_bytes() == saved and len(calls) == 20 and not lib.blocked()
    assert row["review_notes"][0] == "test note"


def test_observed_cues_and_lesson_round_trip(tmp_path, monkeypatch):
    lib = brain.Library(tmp_path)
    notes = dict(
        description="Scene",
        dialogue="Quiet please",
        timing="pause",
        expression="smirk",
        context="library",
    )

    def reply(prompt, schema):
        assert "Quiet please" in prompt and "smirk" in prompt and "pause" in prompt
        return {k: k + " test" for k in schema["required"]}

    monkeypatch.setattr(brain, "ask", reply)
    notes.update(brain.study_lesson(notes))
    lib.update(notes, 3)
    (row,) = brain.Library(tmp_path).records("smirk")
    assert all(row[k] == v for k, v in notes.items())
    assert not lib.patterns()
    assert all(
        all(
            r[k]
            for k in (
                "timing",
                "expression",
                "context",
                "implied",
                "dialogue",
                "lesson",
                "avoid",
            )
        )
        for r in lib.reference_records()
    )


def test_concept_rejects_echo_and_respects_silence(monkeypatch):
    prompts = []

    def reply(prompt, schema):
        prompts.append(prompt)
        return dict(
            caption=(
                references.REFERENCES[0]["caption"]
                if len(prompts) == 1
                else "New caption"
            ),
            visual="Something changes",
            dialogue="Unwanted speech",
            timing="At 4s",
            interpretation="Private note",
            mechanism="Inversion",
        )

    monkeypatch.setattr(brain, "ask", reply)
    draft = brain.concept("queues", "Deadpan", 8, "Silent clock")
    assert (
        len(prompts) == 2
        and not draft["dialogue"]
        and draft["caption"] == "New caption"
    )
    assert set(draft) == set(brain.CONCEPT_FIELDS)
    assert all(r["caption"] not in prompts[0] for r in references.REFERENCES)


def test_windows_concept_and_blind_storyboards(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    library = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: library)
    try:
        win = studio.Studio(root)
        win.geometry("830x590")
        win.tabs.select(win.lab_page)
        win.concept_editor()
        win.update()
        fields = [
            w for w in win.concept_window.winfo_children() if isinstance(w, tk.Text)
        ]
        assert len(fields) == 6 and all(w.winfo_ismapped() for w in fields)
        target = tmp_path / "demo.concept.json"
        monkeypatch.setattr(
            studio.filedialog, "asksaveasfilename", lambda **kw: str(target)
        )
        monkeypatch.setattr(
            studio.filedialog, "askopenfilename", lambda **kw: str(target)
        )
        buttons = {
            w.cget("text"): w
            for f in win.concept_window.winfo_children()
            for w in f.winfo_children()
            if isinstance(w, tk.Button)
        }
        fields[0].insert("1.0", "Test caption")
        buttons["Save as"].invoke()
        fields[0].delete("1.0", "end")
        buttons["Open"].invoke()
        assert fields[0].get("1.0", "end-1c") == "Test caption"
        win.concept_window.destroy()
        folder = tmp_path / "trial"
        folder.mkdir()
        for n, item in enumerate(reference_trial.full_topics()):
            lab.save(
                folder / f"pair-{n}.json",
                dict(
                    item,
                    experiment=lab.REFERENCE_FULL,
                    sets=[[["A", "B"]] * 3] * 2,
                    votes=[None] * 3,
                ),
            )
        win.blind(folder)
        win.update()
        labels = [
            w.cget("text")
            for w in win.blind_window.winfo_children()
            if isinstance(w, tk.Label)
        ]
        assert reference_trial.SCENES[0][2] in labels
        assert any("Batch 1/10" in t for t in labels)
        assert not any("lesson" in t for t in labels)
    finally:
        root.destroy()


def test_selected_lesson_uses_only_abstract_fields(monkeypatch):
    prompts = []

    def reply(prompt, schema):
        prompts.append(prompt)
        return {key: key + " field" for key in schema["required"]}

    monkeypatch.setattr(brain, "ask", reply)
    selected = dict(
        lesson="Keep the implication unspoken",
        avoid="No exposition",
        caption="private source",
        description="private description",
    )
    brain.concept("boating", "Dark comedy", 8, selected=selected)
    assert selected["lesson"] in prompts[0] and selected["avoid"] in prompts[0]
    assert "private" not in prompts[0].split("Transfer only the mechanism")[-1]


def test_no_caption_spoiler_on_delayed_visual_reveal(monkeypatch):
    media = "Silent. A parcel arrives. Then a single red sock falls out."
    attempts = []

    def reply(prompt, schema):
        attempts.append(prompt)
        return dict(
            caption="Just a red sock" if len(attempts) == 1 else "Express delivery",
            dialogue="",
            timing="5s",
            visual=media,
            interpretation="Expectation changes",
            mechanism="Understatement",
        )

    monkeypatch.setattr(brain, "ask", reply)
    assert (
        brain.concept("parcels", "British sarcasm", 8, media)["caption"]
        == "Express delivery"
    )
    assert len(attempts) == 2 and "spoiled" in attempts[-1]
