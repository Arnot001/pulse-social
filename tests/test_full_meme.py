from threading import Event
import json
import subprocess
import sys
from PIL import Image
import pytest
from shorts import director as dr, production as prod, timeline, soundtrack


def sample(channel=0):
    opts = prod.options(dr.CHANNELS[channel], "cat", 4, "photo", brain=False)
    data = {k: k for k in dr.YT}
    data.update(
        setup="The cat",
        punchline="Has resigned",
        asset="shot1",
        second="none",
        scene="cat",
        search="cat",
        voice="Here",
        music="absurd",
        effect="chime",
        motion="zoom",
        transition="fade",
        reveal=2,
        voice_start=0,
        top=17,
        bottom=73,
        mechanism="irony",
        interpretation="test",
    )
    return dict(
        status="Draft",
        disclosure=prod.DISCLOSURE,
        direction=data,
        options=opts,
        warnings=[],
    )


def fake(monkeypatch, values):
    def reply(method, body, timeout):
        assert body["model"] == dr.MODEL
        return dict(
            model=dr.MODEL,
            message=dict(content=next(values)),
            done_reason="stop",
            prompt_eval_count=512,
        )

    monkeypatch.setattr(dr.brain, "api", reply)


def test_director_keeps_raw_ministry_and_repairs_malformed(tmp_path, monkeypatch):
    p = sample(1)
    p["direction"]["setup"] = "A sandwich"
    fake(monkeypatch, iter(["{", json.dumps(p["direction"])]))
    result = dr.plan(p["options"], tmp_path, tmp_path, 1)
    assert result["direction"] == p["direction"] and result["warnings"]
    assert len(list((tmp_path / "history").glob("*.json"))) == 2


def test_quality_retries_keyword_omission(tmp_path, monkeypatch):
    p = sample()
    fake(
        monkeypatch,
        iter(
            json.dumps(dict(p["direction"], setup=s)) for s in ("A sandwich", "My cat")
        ),
    )
    assert (
        dr.plan(p["options"], tmp_path, tmp_path, 1)["direction"]["setup"] == "My cat"
    )


def test_missing_recoverable_and_no_network(tmp_path, monkeypatch):
    p = sample()
    p["direction"]["asset"] = "missing"
    p["media"] = {}
    p["options"]["audio"] = False
    monkeypatch.setattr(prod, "pexels", lambda *args: pytest.fail())
    assert prod.assemble(tmp_path, p, tmp_path)["status"] == "Missing visual"
    assert not (tmp_path / "preview.mp4").exists()


def test_batch_failure_does_not_stop_and_cancel(tmp_path, monkeypatch):
    stop = Event()
    values = iter([None, sample()])

    def plan(*args, **kwargs):
        p = next(values)
        if not p:
            raise ValueError("invalid")
        return p

    monkeypatch.setattr(dr, "plan", plan)
    monkeypatch.setattr(prod, "assemble", lambda *args: dict(status="Ready"))

    def progress(i, state, f):
        if state == "Ready":
            stop.set()

    result = prod.batch(tmp_path, sample()["options"], 5, stop, progress)
    assert [s for _, s in result] == ["Failed", "Ready"]
    assert (result[0][0] / "failure.json").exists()


def test_feedback_history_isolated_by_channel_and_edit(tmp_path):
    a, b = [dr.root(tmp_path, c) for c in dr.CHANNELS]
    p = dict(sample(1), status="Ready")
    prod.rate(b, p, {"Timing": 2}, "Reject", "fixture", True)
    prod.rate(b, p, {}, "Approve", "test", True)
    assert prod.review(b, p)["entertaining_failure"]
    assert not a.exists() and len(list((b / "reviews").glob("*.json"))) == 2
    p["direction"]["title"] = "New edit"
    assert not prod.review(b, p)
    with pytest.raises(ValueError):
        prod.rate(a, sample(), {}, "Approve", "", True)


def test_portability_timing_and_path_boundary(tmp_path):
    p = sample()
    p.update(tracks={}, scenes=[])
    prod.add_scene(tmp_path, p, dr.inventory(tmp_path)[0])
    prod.add_scene(tmp_path, p, dr.inventory(tmp_path)[1], 2)
    soundtrack.build(tmp_path, p, tmp_path)
    prod.sync_timing(p, 8, 5)
    assert p["tracks"]["effect"]["start"] == p["scenes"][1]["start"] == 5
    assert timeline.local(tmp_path, p["scenes"][0]["asset"]["path"]).is_file()
    with pytest.raises(ValueError):
        timeline.local(tmp_path, __file__)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Studio")
def test_two_real_scenes_overlay_and_silent_export(tmp_path):
    p = sample()
    p.update(tracks={}, scenes=[])
    p["options"]["audio"] = False
    prod.add_scene(tmp_path, p, dr.inventory(tmp_path)[0])
    prod.add_scene(tmp_path, p, dr.inventory(tmp_path)[-1], 2)
    p["scenes"][1]["motion"] = "freeze"
    file = tmp_path / "test.png"
    Image.new("RGBA", (120, 120), "magenta").save(file)
    p["overlay"] = prod.import_asset(
        tmp_path, dr.register(tmp_path, file, "overlay", "test", "own")
    )
    prod.finish(tmp_path, p)
    cmd = [
        timeline.get_ffmpeg_exe(),
        "-xerror",
        "-i",
        str(tmp_path / "preview.mp4"),
        "-vf",
        "scale=108:192",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    r = subprocess.run(cmd, check=True, capture_output=True)
    assert len(r.stdout) == 108 * 192 * 3 * 120 and b"Audio:" not in r.stderr

    def frame(n):
        return Image.frombytes(
            "RGB", (108, 192), r.stdout[n * 108 * 192 * 3 :][: 108 * 192 * 3]
        )

    assert frame(5).getpixel((50, 95)) != frame(96).getpixel((50, 95))
    assert frame(100).getpixel((11, 94))[2] > 200
    assert prod.load(tmp_path)["status"] == "Ready"


def test_only_use_own_channel_lesson(tmp_path):
    p = dict(sample(1), status="Ready")
    ch = dr.CHANNELS[1]
    folder = dr.root(tmp_path, ch) / "fixture"
    prod.rate(folder, p, {}, "Reject", "test", True)
    assert "entertaining" in dr.review_guidance(tmp_path, ch, p["options"]["style"])
    assert not dr.review_guidance(tmp_path, dr.CHANNELS[0], p["options"]["style"])
    prod.rate(folder, p, {}, "Reject", "test", False)
    assert (
        dr.review_guidance(tmp_path, ch, p["options"]["style"])
        == "Rejected technique: irony"
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Studio")
def test_full_ui_and_channel_switch(tmp_path, monkeypatch):
    import tkinter as tk
    from shorts import studio, full_ui

    monkeypatch.setattr(studio, "Library", lambda: dr.brain.Library(tmp_path))
    root = tk.Tk()
    root.withdraw()
    try:
        s = studio.Studio(root)
        s.update()
        assert s.tabs.select() == str(s.full_page)
        g = s.generator
        g.channel.set(dr.CHANNELS[1])
        g.brief.set("cat")
        calls = []
        monkeypatch.setattr(s, "run_task", lambda work, *a: calls.append(work))
        g.generate(5)
        g.cancel()
        assert calls[0]() == []
        s.tabs.select(s.editor)
        s.update()
        assert s.manual_bar.winfo_manager()
    finally:
        root.destroy()
