import json
import tkinter as tk
import time

import pytest
from PIL import Image, ImageChops

from shorts import brain, references, render, studio, visual_captions as vc


def test_prompt_delivery_and_stage_directions(monkeypatch):
    monkeypatch.setattr(vc, "visual_cues", lambda *a: dict(emotion="alarm"))
    media = "A man puts on a second helmet."
    calls = []

    def reply(endpoint, body, timeout):
        assert endpoint == "generate"
        prompt = body["prompt"]
        assert "002 |" in prompt and media in prompt
        assert "extraordinary precaution" in prompt
        assert all(r["caption"] not in prompt for r in references.REFERENCES)
        import re

        tags = re.findall('"receipt": "([a-f0-9]+)"', prompt)
        calls.append(body)
        return {
            "prompt_eval_count": 650,
            "response": json.dumps(
                dict(
                    receipts=" ".join(tags) if len(calls) > 1 else "",
                    line1="Camera pans left" if len(calls) == 2 else "Test caption",
                )
            ),
        }

    monkeypatch.setattr(brain, "api", reply)
    assert vc.generate(media, "Deadpan", ["garden"]) == ["Test caption"]
    assert len(calls) == 3


def test_truncation_fails_safely(monkeypatch):
    monkeypatch.setattr(vc, "visual_cues", lambda *a: {})
    monkeypatch.setattr(brain, "api", lambda *a, **kw: dict(prompt_eval_count=3900))
    with pytest.raises(ValueError, match="Incomplete"):
        vc.generate("Celebrating", "Dry", ["example"])


def test_real_single_caption_export(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    lib = brain.Library(tmp_path)
    monkeypatch.setattr(studio, "Library", lambda: lib)
    monkeypatch.setattr(
        vc, "generate", lambda *a, **kw: [f"Single {i}" for i in range(5)]
    )
    try:
        win = studio.Studio(root)
        win.geometry("830x590")
        win.tabs.select(win.lab_page)
        win.media_description.set("Silent reaction")
        win.generate(single=True)
        limit = time.monotonic() + 8
        while win.tasks and time.monotonic() < limit:
            root.update()
            time.sleep(0.03)
        assert len(win.choices) == 5
        photo = tmp_path / "shot.png"
        Image.new("RGB", (300, 400), "blue").save(photo)
        win.fields["photo"].set(str(photo))
        win.fields["seconds"].set(2)
        win.use(win.choices[0])
        assert win.screen.image.width() == 234
        path = tmp_path / "clip.json"
        win.project().save(path)
        project = render.Project.load(path)
        assert project.setup == "Single 0" and not project.punchline
        first, last = render.frames(project)
        assert not ImageChops.difference(first, last).getbbox()
        assert render.export(project, tmp_path / "clip.mp4").stat().st_size > 1000
        assert not lib.records() and not lib.blocked()
    finally:
        root.destroy()
