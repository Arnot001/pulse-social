import tkinter as tk
from pathlib import Path

import pytest
from shorts import school_two as course
from shorts import school_review
from shorts.lab import save


def material(tmp_path):
    old = tmp_path / "prior"
    run = tmp_path / "run"
    (old / "exam").mkdir(parents=True)
    run.mkdir()
    save(old / "exam/frozen-exam.json", [])
    card = dict(id="new", caption="hidden answer", complete_media=True)
    media = {k: "sudden change" for k in course.CUES}
    return run, old, card, media


def test_holdouts(tmp_path):
    run, old, card, media = material(tmp_path)
    for change in [dict(caption="leak"), dict(visual="hidden answer!")]:
        with pytest.raises(ValueError):
            course.freeze(run, old, [(card, dict(media, **change))])
    with pytest.raises(ValueError):
        course.freeze(run, old, [(card, media), (card, media)])
    save(
        old / "exam/frozen-exam.json",
        [
            dict(
                id="old",
                source_kind="user_recording",
                source_file="file.mp4",
                library_file_id="libfile_abc",
                approx_window_seconds=[0, 5],
            )
        ],
    )
    card.update(
        source_kind="user_recording",
        source_file="file.mp4",
        library_file_id="libfile_abc",
        approx_window_seconds=[4, 8],
    )
    with pytest.raises(ValueError):
        course.freeze(run, old, [(card, media)])
    card["approx_window_seconds"] = [5, 10]
    course.freeze(run, old, [(card, media)])
    assert "hidden answer" not in (run / "held.json").read_text()
    with pytest.raises(ValueError):
        course.freeze(run, old, [(card, dict(media, audio="changed"))])


@pytest.fixture
def exam(tmp_path, monkeypatch):
    run, old, card, media = material(tmp_path)
    requests = []

    def req(folder, arm, prompt, keys, seed, threads):
        assert "hidden answer" not in prompt
        requests.append((arm, prompt, seed))
        return dict(caption="Synthetic fixture " + str(len(requests)))

    monkeypatch.setattr(course.school, "request", req)
    monkeypatch.setattr(course, "original_memory", lambda *a: "Old rule")
    course.freeze(run, old, [(card, media)])
    course.examine(run, old)
    course.examine(run, old)
    assert len(requests) == 3 and len({r[2] for r in requests}) == 1
    assert "Old rule" in requests[1][1] and "Old rule" not in requests[2][1]
    assert "Mechanism:" in requests[2][1]
    return run


def test_blind_history_and_limits(exam):
    folder = exam / "exam/01"
    assert set(course.school.read(folder / "blind.json")) == {"media", "lines"}
    assert sorted(course.school.read(folder / "key.json")["arms"]) == list("ABC")
    assert not course.reviews(folder)
    for scores in [
        {},
        dict(course.RUBRIC, Originality=21),
        dict(course.RUBRIC, Conciseness=-1),
    ]:
        with pytest.raises(ValueError):
            course.submit_review(folder, dict(slot=0, scores=scores))
    assert sum(course.RUBRIC.values()) == 100
    vote = dict(slot=0, scores=course.RUBRIC)
    course.submit_review(folder, vote, "fixture note", False)
    course.submit_review(folder, vote, "amended", True)
    assert len(list((folder / "reviews").glob("*.json"))) == 2
    assert course.reviews(folder)[0]["note"] == "amended"
    assert "Highest" not in course.summary(exam)
    for slot in (1, 2):
        course.submit_review(
            folder, dict(slot=slot, scores={k: slot for k in course.RUBRIC})
        )
    assert "Highest" in course.summary(exam) and "Lowest" in course.summary(exam)


def test_progress_needs_humans(tmp_path):
    for i, mechanism in enumerate(course.RULES):
        folder = tmp_path / "workshops" / str(i)
        folder.mkdir(parents=True)
        save(folder / "brief.json", dict(mechanism=mechanism))
        save(folder / "submission.json", dict(practice={}))
        save(folder / "correction.json", dict(independent={}, flags=[]))
        assert not course.approved(tmp_path)
        with pytest.raises(ValueError):
            course.submit_review(folder, dict(decision="Approve"))
        course.submit_review(folder, dict(decision="Approve"), "fixture only")
    assert course.approved(tmp_path)
    course.submit_review(folder, dict(decision="Revise"), "fixture only")
    assert not course.approved(tmp_path)


def test_windows_dashboard(exam):
    root = tk.Tk()
    root.withdraw()
    try:
        win = school_review.Review(root, exam)
        win.update()
        assert len(win.items) == 3 and all(not x.get() for x in win.scores.values())
        for key, var in win.scores.items():
            var.set(str(course.RUBRIC[key]))
        win.note.insert("1.0", "temporary fixture")
        win.save()
        assert win.index == 1 and not win.note.get("1.0", "end-1c")
        win.move(-1)
        assert win.note.get("1.0", "end-1c") == "temporary fixture"
        win.open("results")
        win.update()
    finally:
        root.destroy()


def test_followup_and_short_prompt(exam, monkeypatch):
    with pytest.raises(ValueError, match="approval"):
        course.advance(exam, exam, "sample", "Misdirection")
    folder = exam / "exam/01"
    save(
        folder / "C-attempt-01.json",
        dict(
            status="complete",
            prompt="Original revised prompt",
            output={"caption": "Saved line"},
        ),
    )
    calls = []

    def request(folder, arm, prompt, keys, seed, threads):
        folder.mkdir(exist_ok=True, parents=True)
        assert "hidden answer" not in prompt
        calls.append((arm, seed))
        return {"caption": "Test alternative"}

    monkeypatch.setattr(course.school, "request", request)
    course.brevity(exam)
    course.compare_contexts(
        exam, [dict(visual="a", caption="a", why="note"), dict(visual="b", caption="b")]
    )
    assert len(calls) == 4 and len(set(seed for arm, seed in calls)) == 1
    assert not course.reviews(exam / "brevity/01")
    assert "Saved line" in course.school.read(exam / "brevity/01/blind.json")["lines"]


def test_negative_isolation_and_weakest_field(tmp_path, monkeypatch):
    calls = []

    def request(folder, stem, prompt, keys, seed, threads, **kwargs):
        calls.append(stem)
        if stem == "counterexample":
            assert "old failure" in prompt
        else:
            assert "old failure" not in prompt
        if stem == "independent":
            assert kwargs["choices"]["number"] == ("1", "2", "3")
            assert "source caption" not in prompt
        return {k: "1" if k == "number" else k for k in keys}

    monkeypatch.setattr(course.school, "request", request)
    study = dict(
        id="fixture", caption="source caption", **{k: "clip" for k in course.CUES}
    )
    assert course.study(
        tmp_path, study, "Misdirection", "weak", "old failure", "cause", 123
    )
    folder = tmp_path / "workshops/fixture"
    assert course.correct(folder, 124)
    assert calls == ["analysis", "counterexample", "independent"]
    assert not course.reviews(folder)
    assert not course.approved(tmp_path)
