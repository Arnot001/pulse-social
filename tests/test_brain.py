import sqlite3
import time
import tkinter as tk

import pytest
from PIL import Image

from shorts import brain, studio


def test_migration_and_manual_fallback(tmp_path, monkeypatch):
    with sqlite3.connect(tmp_path / "brain.db") as db:
        db.execute(
            "CREATE TABLE studies(description TEXT PRIMARY KEY, classification TEXT,structure TEXT, explanation TEXT,rating INTEGER)"
        )
        db.execute("INSERT INTO studies VALUES ('old','genre','pattern','why',5)")
    lib = brain.Library(tmp_path)
    assert brain.Library(tmp_path).patterns() == ["pattern"]
    monkeypatch.setattr(
        brain,
        "api",
        lambda endpoint, *a: {
            "models": [{"name": "qwen3:4b"}],
            "capabilities": ["completion"],
        },
    )
    with pytest.raises(ValueError, match="Use text"):
        brain.inspect_meme("photo.jpg")

    def reply(prompt, schema, **kwargs):
        assert kwargs["image"] is None and "skeleton" in prompt
        return {k: k for k in (*brain.ANALYSIS, "setup", "expectation", "reversal")}

    monkeypatch.setattr(brain, "ask", reply)
    result, model = brain.inspect_meme("photo.jpg", "skeleton", "On hold", True)
    assert result["description"] == "skeleton" and model == "Manual description"
    lib.update(result, 4)
    assert len(brain.Library(tmp_path).records()) == 2


def test_image_and_capabilities(tmp_path, monkeypatch):
    file = tmp_path / "test.png"
    Image.new("RGB", (90, 60), "navy").save(file)

    def api(endpoint, payload=None, timeout=1):
        if endpoint == "tags":
            return {"models": [{"name": "plain"}, {"name": "local"}]}
        if endpoint == "show":
            return {"capabilities": ["vision"] if payload["model"] == "local" else []}
        assert payload["model"] == "local" and payload["images"][0].startswith("iVBOR")
        return {
            "response": brain.json.dumps(
                {k: k for k in (*brain.ANALYSIS, "setup", "expectation", "reversal")}
            )
        }

    monkeypatch.setattr(brain, "api", api)
    data, model = brain.inspect_meme(file)
    assert model == "local" and data["caption"] == "caption"


def test_reference_ui(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    lib = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: lib)
    photo = tmp_path / "sample.png"
    Image.new("RGB", (400, 300), "orange").save(photo)
    monkeypatch.setattr(studio.filedialog, "askopenfilename", lambda **kw: str(photo))
    monkeypatch.setattr(
        studio,
        "inspect_meme",
        lambda *args: (
            {k: k for k in (*brain.ANALYSIS, "setup", "expectation", "reversal")},
            "model",
        ),
    )
    try:
        win = studio.Studio(root)
        win.tabs.select(win.brain_page)

        def finish():
            stop = time.monotonic() + 5
            while win.tasks and time.monotonic() < stop:
                root.update()
                time.sleep(0.01)
            assert not win.tasks

        win.import_reference()
        finish()
        assert win.picture.image.width() == 238
        win.study()
        finish()
        win.save_study()
        assert lib.records()[0]["caption"] == "caption"
        assert win.reference.winfo_manager() == "pack"
    finally:
        root.destroy()


def test_batch_and_search(tmp_path):
    source = tmp_path / "memes"
    source.mkdir()
    for name, color in [("a", "red"), ("b", "navy"), ("copy", "red")]:
        Image.new("RGB", (60, 60), color).save(source / (name + ".png"))
    (source / "bad.jpg").write_bytes(b"no")
    lib = brain.Library(tmp_path)
    assert lib.import_folder(source) == (2, 1, ["bad.jpg"])
    row = lib.records()[0]
    data = {key: "note " + key for key in brain.DETAILS if key != "metrics"}
    lib.update(dict(data, description="Sample", caption="Find Me"), 5, row["id"])
    assert lib.import_folder(source) == (0, 3, ["bad.jpg"])
    (saved,) = brain.Library(tmp_path).records("find ME")
    assert saved["rating"] == 5 and saved["metrics"] == ""
    assert all(saved[k] == v for k, v in data.items())
    assert len(lib.records("note feedback")) == 1
    lib.update({"description": "Edited"}, 4, row["id"])
    assert lib.records("Edited")[0]["caption"] == "Find Me"


def test_feedback_and_retrieval(tmp_path, monkeypatch):
    lib = brain.Library(tmp_path)
    lib.save("Cats at work", "Gallows", "Literal deadline", "why", 4)
    lib.save("The seaside", "Irony", "Misread a warning", "why", 5)
    assert lib.patterns("work", "Gallows")[0] == "Literal deadline"
    lib.rate("work", "Gallows", ("A", "secret ending"), 0, "Too predictable")
    lib.rate("work", "Gallows", ("B", "different ending"), 2, "Brilliant")
    guidance = lib.guidance("work", "Gallows")
    assert "last word" in guidance and "literal interpretation" in guidance
    assert brain.similar(
        "The council's lost the bloody file", "The doctor's lost the bloody file"
    )

    def echo(prompt, schema):
        assert "secret ending" not in prompt
        return [
            {"setup": str(i), "punchline": line}
            for i, line in enumerate(("secret ending", "B", "C"))
        ]

    monkeypatch.setattr(brain, "ask", echo)
    with pytest.raises(ValueError):
        brain.jokes(
            "work",
            "Gallows",
            8,
            lib.patterns(),
            guidance=guidance,
            blocked=lib.blocked(),
        )


def test_paired_lab_resume_and_votes(tmp_path, monkeypatch):
    from shorts import lab

    lib = brain.Library(tmp_path)
    lib.save("Reference", "Dark", "Reverse expectations", "why", 5)
    calls = []

    def generate(topic, style, seconds, patterns, seed, **kwargs):
        calls.append((topic, seed, bool(patterns)))
        return [(topic, str(i)) for i in range(3)]

    monkeypatch.setattr(lab, "jokes", generate)
    lab.evaluate(tmp_path, lib)
    pairs = list(lab.comparisons(tmp_path))
    assert len(pairs) == 30 and len(calls) == 60
    assert sum(row["brain"] for _, row in pairs) == 15
    for first, second in zip(calls[::2], calls[1::2]):
        assert first[:2] == second[:2] and first[2] != second[2]
    path, row = pairs[0]
    lab.save(path, dict(row, vote="tie"))
    lab.evaluate(tmp_path, lib)
    assert len(calls) == 60 and next(lab.comparisons(tmp_path))[1]["vote"] == "tie"


def test_neither_is_per_pair_and_preference_is_not_approval(tmp_path):
    from shorts import lab

    lib = brain.Library(tmp_path)
    path = tmp_path / "pair-01.json"
    row = dict(
        topic="work",
        style="dark",
        sets=[
            [(f"{side} setup", f"{side} ending {i}") for i in range(3)] for side in "AB"
        ],
    )
    lab.record_vote(path, row, 0, 1, lib)
    assert not lib.blocked() and not lib.guidance("work", "dark")
    lab.record_vote(path, row, 2, "neither", lib)
    assert sorted(lib.blocked()) == ["A ending 2", "B ending 2"]
    assert next(lab.comparisons(tmp_path))[1]["votes"] == [1, None, "neither"]
    assert "Abandon" in lib.guidance("work", "dark")
    assert brain.clean_line("Last bus. (2 words)") == "Last bus."
    assert brain.draft_problem("The boss called", "The boss called.")
    assert brain.draft_problem("A", "The joke is that he forgot")
    assert brain.draft_problem("B", "But I was just a bit damp.")
    lib.rate("work", "dark", ("foo", "bar"), 1, "Forced wordplay")
    assert "strained idioms" in lib.guidance("pets", "absurd")


def test_select_media_export(tmp_path, monkeypatch):
    from shorts.render import Project
    from shorts.assets import remember

    lib = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: lib)
    root = tk.Tk()
    root.withdraw()
    photo = tmp_path / "original.png"
    Image.new("RGB", (240, 320), "purple").save(photo)
    remember(tmp_path, "photo", photo, "Test image")
    choices = [("Setup " + str(i), "Twist " + str(i)) for i in range(3)]
    monkeypatch.setattr(studio, "jokes", lambda *args: choices)
    try:
        win = studio.Studio(root)
        win.geometry("830x590")
        win.tabs.select(win.lab_page)
        win.fields["topic"].set("office")
        win.fields["seconds"].set(2)
        win.fields["reveal"].set(1)

        def finish():
            end = time.monotonic() + 40
            while win.tasks and time.monotonic() < end:
                root.update()
                time.sleep(0.03)
            root.update()
            assert not win.tasks

        win.generate()
        finish()
        assert len(win.options.winfo_children()) == 3
        win.use(win.choices[1])
        assert win.tabs.select() == str(win.media_page)
        win.shelf.selection_set(0)
        win.reuse()
        assert win.screen.image.width() == 234
        win.path = tmp_path / "short.json"
        target = tmp_path / "short.mp4"
        monkeypatch.setattr(
            studio.filedialog, "asksaveasfilename", lambda **kwargs: str(target)
        )
        win.render()
        finish()
        assert target.stat().st_size > 1000
        assert Project.load(win.path).punchline == "Twist 1"
    finally:
        root.destroy()


def test_incomplete_reply_uses_next_seed(monkeypatch):
    calls = []

    def ask(prompt, schema, seed):
        calls.append(seed)
        if len(calls) == 1:
            raise RuntimeError("incomplete") from brain.json.JSONDecodeError(
                "bad", "", 0
            )
        return [{"setup": str(i), "punchline": f"reply {i}"} for i in range(3)]

    monkeypatch.setattr(brain, "ask", ask)
    assert len(brain.jokes("train", "dark", 8, seed=42)) == 3
    assert calls == [42, 43]


def test_blind_window_layout_and_single_instance(tmp_path, monkeypatch):
    from shorts import lab

    lib = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: lib)
    for n in range(4):
        lab.save(
            tmp_path / f"pair-{n}.json",
            dict(
                topic="Test",
                style="Test",
                experiment=lab.QUALITY_EXPERIMENT,
                brain=0,
                votes=[None] * 3,
                sets=[[["Setup", "Ending"]] * 3] * 2,
            ),
        )
    root = tk.Tk()
    root.withdraw()
    try:
        win = studio.Studio(root)
        win.geometry("830x590")
        win.tabs.select(win.lab_page)
        win.blind(tmp_path)
        window = win.blind_window
        window.geometry("700x420")
        win.update()
        win.blind(tmp_path)
        assert win.blind_window is window

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        items = list(widgets(window))
        assert any(
            isinstance(w, tk.Label) and "Batch 1/10" in w.cget("text") for w in items
        )
        buttons = [w for w in items if isinstance(w, (tk.Button, tk.Checkbutton))]
        assert len(buttons) == 6 and all(
            w.winfo_ismapped() and w.winfo_width() >= w.winfo_reqwidth()
            for w in buttons
        )
        assert any(isinstance(w, tk.Entry) and w.winfo_width() > 250 for w in items)
        assert all(v is None for *_, v in lab.review_entries(lab.comparisons(tmp_path)))
    finally:
        root.destroy()
