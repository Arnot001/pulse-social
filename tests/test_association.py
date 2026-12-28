import json
import time
import tkinter as tk

import pytest

from shorts import association, brain, studio


def writer(monkeypatch, tmp_path, retry_line="Private teaching line"):
    calls = []
    notes = tmp_path / "private.json"
    notes.write_text(json.dumps({"examples": [{"caption": "Private teaching line"}]}))
    monkeypatch.setattr(association, "NOTES", notes)

    def fake(endpoint, body, timeout):
        assert endpoint == "chat" and body["model"] == "qwen3:4b"
        prompt = body["messages"][-1]["content"]
        assert "Private teaching line" not in prompt
        calls.append(prompt)
        values = ["Cat", "Duck", "Tree", "Bus", "Zoo"]
        if len(calls) <= 2:
            data = {key: "association " + key for key in body["format"]["required"]}
        else:
            if len(calls) == 3:
                values[0] = "rough text"
            elif len(calls) == 4:
                values[0] = retry_line
            data = dict(zip(association.KEYS, values))
        return dict(
            model=association.MODEL,
            message=dict(content=json.dumps(data)),
            prompt_eval_count=200,
        )

    monkeypatch.setattr(brain, "api", fake)
    return calls


def test_visual_only(monkeypatch, tmp_path):
    calls = writer(monkeypatch, tmp_path)
    audit = {}
    lines = association.generate("Silent nod", audit=audit)
    assert len(calls) == 5 and all("Silent nod" in p for p in calls)
    assert "association reaction" in calls[1]
    assert "association event1" in calls[2] and "rough text" in calls[3]
    assert audit["associations"]["link5"] == "association link5"
    assert lines == list(json.loads(audit["calls"][-1]["raw"]).values())
    with pytest.raises(ValueError):
        association.generate("  ")


def test_copied_notes_trigger_fresh_edit(monkeypatch, tmp_path):
    calls = writer(monkeypatch, tmp_path, "A caption (association link1)")
    lines = association.generate("Silent nod")
    assert len(calls) == 5
    assert "Silent nod" not in calls[-1]
    assert "association link1" not in calls[-1]
    assert "association event1" in calls[-1]
    assert lines[0] == "Cat"


def test_incomplete_edit(monkeypatch, tmp_path):
    writer(monkeypatch, tmp_path)
    original = brain.api

    def incomplete(*args, **kwargs):
        reply = original(*args, **kwargs)
        if "Copy edit" in args[1]["messages"][-1]["content"]:
            reply.update(done_reason="length")
        return reply

    monkeypatch.setattr(brain, "api", incomplete)
    with pytest.raises(ValueError, match="Incomplete"):
        association.generate("A glance")


def test_windows_visual_mode(monkeypatch, tmp_path):
    calls = writer(monkeypatch, tmp_path)
    library = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: library)
    root = tk.Tk()
    root.withdraw()
    try:
        win = studio.Studio(root)
        win.geometry("830x590")
        win.tabs.select(win.lab_page)
        win.fields["topic"].set("Unrelated previous topic")
        win.media_description.set("Silent nod")
        win.generate(independent=True)
        end = time.monotonic() + 8
        while win.tasks and time.monotonic() < end:
            root.update()
            time.sleep(0.02)
        assert len(win.choices) == 5 and all(not b for a, b in win.choices)
        assert all("Unrelated previous topic" not in p for p in calls)
        assert win.association_notes.winfo_viewable()
        seen = []
        monkeypatch.setattr(
            studio.messagebox,
            "showinfo",
            lambda title, text, **kwargs: seen.append(text),
        )
        win.association_notes.invoke()
        assert "association event5" in seen[0]
        assert not library.records() and not library.blocked()
    finally:
        root.destroy()
